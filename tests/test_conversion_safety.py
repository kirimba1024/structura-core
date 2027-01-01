import os
from pathlib import Path

import pytest
from amulet_nbt import ByteArrayTag, CompoundTag, IntTag, ListTag, LongArrayTag, ShortTag, StringTag

from structura_core import ConversionWarning, Structure, convert_structure, load_structure, parse_state
from structura_core.convert import main
from structura_core.nbt_io import load_root, write_root

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.mark.parametrize("element_type", range(13))
def test_empty_list_types_survive_binary_and_are_checked_for_text(tmp_path, make_structure, element_type):
    root = make_structure()._root
    for name in ("blocks", "entities"):
        root[name] = ListTag([], element_type)
    root["extra"] = ListTag([CompoundTag({"Items": ListTag([], element_type)})])
    path = convert_structure(Structure.from_root(root), tmp_path / "source.nbt", strict=True)
    copied = load_root(convert_structure(path, tmp_path / "copy.nbt", strict=True))
    assert copied["blocks"].list_data_type == copied["entities"].list_data_type == element_type
    assert copied["extra"][0]["Items"].list_data_type == element_type
    output = tmp_path / "destination.snbt"
    if element_type:
        output.write_bytes(b"old")
        with pytest.raises(ValueError, match="empty NBT lists"):
            convert_structure(path, output, strict=True)
        assert output.read_bytes() == b"old"
        with pytest.warns(ConversionWarning, match="empty NBT lists"):
            convert_structure(path, output)
    else:
        convert_structure(path, output, strict=True)
    assert load_root(output)["blocks"].list_data_type == 0


@pytest.mark.parametrize("chosen", [0, 1])
def test_palette_zero_and_one_select_only_that_variant(tmp_path, make_structure, chosen, capsys):
    root = make_structure([((0, 0, 0), 0)])._root
    del root["palette"]
    states = ["minecraft:stone", "minecraft:glass"]
    root["palettes"] = ListTag([ListTag([parse_state(state)]) for state in states])
    root["custom"] = ShortTag(4)
    source = tmp_path / "source.nbt"
    write_root(root, source)
    output = tmp_path / "selection.nbt"
    convert_structure(source, output, strict=True)
    assert load_root(output) == root
    with pytest.raises(ValueError, match=f"exporting palette {chosen}"):
        convert_structure(source, output, palette_index=chosen, strict=True)
    assert load_root(output) == root
    main([str(source), str(output), "--palette", str(chosen)])
    assert f"exporting palette {chosen}" in capsys.readouterr().err
    result = load_root(output)
    assert "palettes" not in result and result["custom"].tag_id == 2
    assert load_structure(output).name_at((0, 0, 0)) == states[chosen]
    assert load_root(source) == root


@pytest.mark.parametrize("file", ["signed-regions.litematic", "amulet-v3.schem", "amulet-bedrock.mcstructure"])
def test_invalid_selectors_fail_before_a_native_copy(file, tmp_path):
    output = tmp_path / file
    for operation in (load_structure, lambda path, **kwargs: convert_structure(path, output, **kwargs)):
        with pytest.raises(ValueError, match="palette_index"):
            operation(FIXTURES / file, palette_index=0)
    assert not output.exists()


def test_container_determined_from_data_and_ambiguous_headers_rejected(tmp_path, make_structure):
    source = tmp_path / "container.snbt"
    root = load_root(FIXTURES / "signed-regions.litematic")
    write_root(root, source)
    assert load_structure(source, region="negative").size == (5, 3, 7)
    with pytest.raises(ValueError, match="palette_index"):
        load_structure(source, palette_index=0)
    root.update(make_structure()._root)
    write_root(root, source)
    with pytest.raises(ValueError, match="ambiguous"):
        load_structure(source)


def test_overlapping_regions_can_be_copied_but_malformed_regions_cannot(tmp_path):
    root = load_root(FIXTURES / "signed-regions.litematic")
    regions = root["Regions"]
    regions["overlap"] = regions["negative"]
    source, output = tmp_path / "source.litematic", tmp_path / "out.litematic"
    write_root(root, source)
    convert_structure(source, output, strict=True)
    assert load_root(output) == root
    before = output.read_bytes()
    regions["positive"]["BlockStates"] = LongArrayTag([])
    write_root(root, source)
    with pytest.raises(ValueError, match="BlockStates"):
        convert_structure(source, output)
    assert output.read_bytes() == before


def test_native_sponge_copy_checks_contents_and_budget(tmp_path):
    source, output = tmp_path / "source.schem", tmp_path / "out.schem"
    root = load_root(FIXTURES / "amulet-v2.schem")
    write_root(root, source)
    with pytest.raises(ValueError, match="max_blocks"):
        convert_structure(source, output, max_blocks=1)
    root["BlockData"] = ByteArrayTag([])
    write_root(root, source)
    with pytest.raises(ValueError, match="truncated"):
        convert_structure(source, output)
    assert not output.exists()


def test_java_budget_counts_authored_cells_and_same_file_is_protected(tmp_path, make_structure):
    src = make_structure([((0, 0, 0), 0), ((1, 0, 0), 0)], size=(100000, 100000, 4))
    source = convert_structure(src, tmp_path / "source.nbt", max_blocks=2)
    before = source.read_bytes()
    assert len(load_structure(source, max_blocks=2).present) == 2
    with pytest.raises(ValueError, match="max_blocks"):
        load_structure(source, max_blocks=1)
    alias = tmp_path / "other.nbt"
    os.link(source, alias)
    for destination in (source, alias):
        with pytest.raises(ValueError, match="separate destination"):
            convert_structure(source, destination, palette_index=0)
    assert source.read_bytes() == alias.read_bytes() == before


def test_alpha_copy_preserves_unknown_ids_extended_bytes_and_fields(tmp_path, make_structure):
    src = make_structure([((0, 0, 0), 0)], size=(1, 1, 1))
    source = convert_structure(src, tmp_path / "source.schematic", strict=True)
    root = load_root(source)
    root.update({"AddBlocks": ByteArrayTag([3]), "Other": CompoundTag({"Number": IntTag(42)})})
    write_root(root, source)
    output = tmp_path / "copy.schematic"
    convert_structure(source, output, strict=True)
    assert load_root(output) == root
    root["Data"] = ByteArrayTag([-1])
    write_root(root, source)
    with pytest.raises(ValueError, match="metadata"):
        convert_structure(source, output)
    assert int(load_root(output)["Data"][0]) == 0


@pytest.mark.parametrize("lower,upper,expected", [
    ("oak_door[facing=north,half=lower,hinge=right]", "oak_door[half=upper,hinge=right]", (64, 3, 64, 9)),
    ("sunflower", "sunflower[half=upper]", (175, 0, 175, 8)),
    ("oak_log", "oak_leaves[distance=1]", (17, 0, 18, 0)),
])
def test_alpha_contextual_blocks(tmp_path, make_structure, lower, upper, expected):
    source = make_structure([((0, 0, 0), 0), ((0, 1, 0), 1)], size=(1, 2, 1),
                            palette=("minecraft:" + lower, "minecraft:" + upper))
    root = load_root(convert_structure(source, tmp_path / "out.schematic", strict=True))
    ids = [int(value) & 255 for value in root["Blocks"]]
    assert (ids[0], int(root["Data"][0]), ids[1], int(root["Data"][1])) == expected
    with pytest.warns(ConversionWarning, match="Legacy schematic"):
        restored = load_structure(tmp_path / "out.schematic")
    for pos, index in source.present.items():
        entry = restored.palette_raw[restored.present[pos]]
        assert entry["Name"] == source.palette_raw[index]["Name"]
        for key, value in source.palette_raw[index].get("Properties", {}).items():
            assert entry["Properties"][key] == value
    second = convert_structure(restored, tmp_path / "second.schematic", strict=True)
    assert load_root(second) == root


@pytest.mark.parametrize("state,reason", [
    ("copper_block", "cannot represent"), ("oak_stairs[waterlogged=true]", "cannot represent"),
    ("oak_leaves[distance=1]", "leaf distances"), ("oak_door", "matching"),
])
def test_alpha_rejects_unrepresentable_states(tmp_path, make_structure, state, reason):
    src = make_structure([((0, 0, 0), 0)], size=(1, 1, 1), palette=("minecraft:" + state,))
    output = tmp_path / "old.schematic"
    output.write_bytes(b"old")
    with pytest.raises(ValueError, match=reason):
        convert_structure(src, output)
    assert output.read_bytes() == b"old"


def test_alpha_rejects_sparse_or_entity_data(tmp_path, make_structure):
    src = make_structure([((0, 0, 0), 0)], size=(2, 1, 1))
    output = tmp_path / "out.schematic"
    with pytest.raises(ValueError, match="dense"):
        convert_structure(src, output)
    src.present[1, 0, 0] = 1
    src.block_nbt[0, 0, 0] = CompoundTag({"id": StringTag("minecraft:chest")})
    with pytest.raises(ValueError, match="entities"):
        convert_structure(src, output)
    assert not output.exists()


def test_extended_alpha_ids_use_the_registry_and_nibble_order(tmp_path, make_structure):
    source = make_structure([((x, 0, 0), 0) for x in range(3)], size=(3, 1, 1))
    path = convert_structure(source, tmp_path / "three.schematic")
    root = load_root(path)
    root["AddBlocks"] = ByteArrayTag([0x12, 0x30])
    root["SchematicaMapping"] = CompoundTag({"minecraft:dirt": ShortTag(257)})
    root["BlockIDs"] = CompoundTag({"513": StringTag("minecraft:gold_block"), "769": StringTag("minecraft:bedrock")})
    write_root(root, path, name="Schematic")
    with pytest.warns(ConversionWarning):
        restored = load_structure(path)
    assert [restored.name_at((x, 0, 0)) for x in range(3)] == [
        "minecraft:dirt", "minecraft:gold_block", "minecraft:bedrock",
    ]
    root["BlockIDs"]["257"] = StringTag("minecraft:stone")
    write_root(root, path)
    with pytest.raises(ValueError, match="conflicting"):
        load_structure(path)


@pytest.mark.parametrize("extra,reason", [
    ({"AddBlocks": ByteArrayTag([1])}, "ID 257"),
    ({"BlockIDs": CompoundTag({"1": StringTag("mod:custom")})}, "mod:custom"),
    ({"Blocks": ByteArrayTag([-2])}, "ID 254"),
    ({"Blocks": ByteArrayTag([64])}, "matching"),
])
def test_unresolved_alpha_ids_never_become_other_blocks(tmp_path, make_structure, extra, reason):
    src = make_structure([((0, 0, 0), 0)], size=(1, 1, 1))
    path = convert_structure(src, tmp_path / "one.schematic")
    root = load_root(path)
    root.update(extra)
    write_root(root, path, name="Schematic")
    copied = convert_structure(path, tmp_path / "copy.schematic", strict=True)
    assert load_root(copied) == root
    output = tmp_path / "prior.nbt"
    output.write_bytes(b"prior")
    with pytest.warns(ConversionWarning), pytest.raises(ValueError, match=reason):
        convert_structure(path, output)
    assert output.read_bytes() == b"prior"


def test_alpha_leaf_distances_follow_only_adjacent_cells(tmp_path, make_structure):
    src = make_structure([((x, 0, 0), 0) for x in range(8)], size=(8, 1, 1))
    path = convert_structure(src, tmp_path / "leaves.schematic")
    root = load_root(path)
    root["Blocks"] = ByteArrayTag([17] + [18] * 7)
    write_root(root, path)
    with pytest.warns(ConversionWarning):
        result = load_structure(path)
    assert [int(str(result.palette_raw[result.present[x, 0, 0]]["Properties"]["distance"]))
            for x in range(1, 8)] == list(range(1, 8))
