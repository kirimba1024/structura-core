import pytest
from amulet_nbt import CompoundTag, IntTag, ListTag, ShortTag, StringTag

from structura_core import ConversionWarning, Structure, convert_structure, load_structure, parse_state, state_key
from structura_core.convert import main
from structura_core.nbt_io import load_root, write_root


def old_house(make_structure):
    src = make_structure([((i, 0, 0), i) for i in range(3)], size=(3, 1, 1),
                         palette=("minecraft:grass_path", "minecraft:cauldron[level=2]", "minecraft:oak_stairs"))
    src.data_version = 1519
    src._root["entities"] = ListTag([], 0)
    return src


@pytest.mark.parametrize("input_ext", ["nbt", "snbt", "schem", "litematic"])
@pytest.mark.parametrize("output_ext", ["nbt", "snbt", "schem", "litematic"])
def test_explicit_upgrade_reaches_all_java_routes(make_structure, tmp_path, input_ext, output_ext):
    original = old_house(make_structure)
    path = convert_structure(original, tmp_path / f"source.{input_ext}", strict=True)
    before = path.read_bytes()
    assert load_structure(path).data_version == 1519
    output = tmp_path / f"new.{output_ext}"
    if input_ext == "litematic":
        with pytest.warns(ConversionWarning, match="region"):
            convert_structure(path, output, target_data_version=3955)
    else:
        convert_structure(path, output, target_data_version=3955, strict=True)
    for src in (load_structure(output), load_structure(path, target_data_version=3955, strict=True)):
        assert src.data_version == 3955
        assert [state_key(src.palette_raw[src.present[x, 0, 0]]) for x in range(3)] == [
            "minecraft:dirt_path", "minecraft:water_cauldron[level=2]",
            "minecraft:oak_stairs[facing=north,half=bottom,shape=straight,waterlogged=false]",
        ]
    assert path.read_bytes() == before


def test_upgrade_keeps_alternatives_and_custom_nbt(make_structure, tmp_path):
    root = old_house(make_structure)._root
    root["DataVersion"] = IntTag(1519)
    palette = root.pop("palette")
    palette[0]["Extra"] = ListTag([], 8)
    second = ListTag([parse_state("minecraft:grass"), palette[1], palette[2]])
    root["palettes"] = ListTag([palette, second])
    root["blocks"][0]["Mod"] = ShortTag(17)
    root["custom"] = StringTag("house")
    path = tmp_path / "input.nbt"
    write_root(root, path)
    output = tmp_path / "upgraded.nbt"
    main([str(path), str(output), "--target-data-version", "3955", "--strict"])
    restored = load_root(output)
    assert restored["custom"] == root["custom"] and restored["blocks"][0]["Mod"].tag_id == 2
    assert restored["palettes"][0][0]["Extra"].list_data_type == 8
    assert load_structure(output).name_at((0, 0, 0)) == "minecraft:dirt_path"
    assert load_structure(output, palette_index=1).name_at((0, 0, 0)) == "minecraft:short_grass"
    root["palettes"][0][1] = parse_state("mod:other")
    write_root(root, path)
    with pytest.warns(ConversionWarning, match="palette 1"):
        convert_structure(path, output, palette_index=1, target_data_version=3955)
    assert load_structure(output).name_at((0, 0, 0)) == "minecraft:short_grass"


@pytest.mark.parametrize("version", [3700, 3837, 3953])
def test_upgrade_respects_waterlogged_properties_of_verified_versions(make_structure, tmp_path, version):
    states = ("minecraft:oak_stairs[facing=east,half=bottom,shape=straight,waterlogged=true]",
              "minecraft:oak_leaves[distance=7,persistent=false,waterlogged=true]")
    src = make_structure([((i, 0, 0), i) for i in range(2)], size=(2, 1, 1), palette=states)
    src.data_version = version
    output = convert_structure(src, tmp_path / "current.nbt", target_data_version=3955, strict=True)
    result = Structure(output)
    assert [state_key(state) for state in result.palette_raw] == list(states)
    assert result.data_version == 3955 and src.data_version == version


@pytest.mark.parametrize("version,state,reason", [
    (1518, "stone", "1519"), (3956, "stone", "3955"),
    (3700, "heavy_core", "unknown block"), (3700, "trial_spawner[ominous=true]", "invalid"),
    (1952, "stone[waterlogged=true]", "invalid"),
])
def test_invalid_source_never_relabels_or_replaces(make_structure, tmp_path, version, state, reason):
    src = make_structure([((0, 0, 0), 0)], palette=("minecraft:" + state,))
    src.data_version = version
    output = tmp_path / "keep.nbt"
    output.write_bytes(b"previous")
    with pytest.raises(ValueError, match=reason):
        convert_structure(src, output, target_data_version=3955)
    assert output.read_bytes() == b"previous" and src.data_version == version


def test_upgrade_refuses_losses_in_strict_mode_and_preserves_nbt_otherwise(make_structure, tmp_path):
    src = make_structure([((0, 0, 0), 0)], palette=("minecraft:torchflower_crop[age=2]",))
    src.data_version = 3337
    src.block_nbt[0, 0, 0] = CompoundTag({"custom": ListTag([], 12)})
    output = tmp_path / "new.nbt"
    with pytest.raises(ValueError, match="round trip.*entity"):
        convert_structure(src, output, target_data_version=3955, strict=True)
    assert not output.exists()
    with pytest.warns(ConversionWarning, match="round trip.*entity"):
        convert_structure(src, output, target_data_version=3955)
    result = load_structure(output)
    assert state_key(result.palette_raw[0]) == "minecraft:torchflower_crop[age=0]"
    assert result.block_nbt[0, 0, 0]["custom"].list_data_type == 12
    assert src.data_version == 3337 and state_key(src.palette_raw[0]) == "minecraft:torchflower_crop[age=2]"


def test_target_is_explicit_and_separate_from_cross_edition_translation(make_structure, tmp_path):
    src = old_house(make_structure)
    path = convert_structure(src, tmp_path / "in.nbt")
    for target in (True, 3700, 3955.0):
        with pytest.raises(ValueError, match="target_data_version"):
            load_structure(path, target_data_version=target)
    with pytest.raises(ValueError, match="target_data_version"):
        convert_structure(src, tmp_path / "new.mcstructure", target_data_version=3955)
    with pytest.raises(ValueError, match="target_version"):
        convert_structure(path, tmp_path / "new.nbt", target_version=(1, 21, 1), target_data_version=3955)
    assert src.data_version == 1519 and src.name_at((0, 0, 0)) == "minecraft:grass_path"
