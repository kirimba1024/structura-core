import json
from pathlib import Path

import pytest

from structura_core import ConversionWarning, convert_structure, inspect_structure, load_structure, state_key
from structura_core.convert import main


EXAMPLES = Path(__file__).parents[1] / "docs" / "examples"


def test_readme_downloads_convert_as_shown(tmp_path):
    with pytest.warns(ConversionWarning, match="region"):
        bee = convert_structure(EXAMPLES / "bee.litematic", tmp_path / "bee.schem")
    assert load_structure(bee).size == (17, 20, 13)
    penguin = convert_structure(EXAMPLES / "penguin.schem", tmp_path / "penguin.nbt", strict=True)
    assert inspect_structure(penguin).size == (17, 18, 13)
    assert load_structure(penguin).name_at((8, 2, 6)) == 'minecraft:snow_block'


@pytest.mark.parametrize("palette,block", [(0, "cherry_leaves"), (1, "orange_wool"), (2, "snow_block")])
def test_garden_palettes_match_readme(tmp_path, palette, block):
    original = EXAMPLES / "garden.nbt"
    with pytest.warns(ConversionWarning, match="2 alternative"):
        path = convert_structure(original, tmp_path / "season.nbt", palette_index=palette)
    result = load_structure(path)
    assert len(result.palettes_raw) == 1
    assert "minecraft:" + block in result.palette
    expected = load_structure(original, palette_index=palette)
    assert list(map(state_key, result.palette_raw)) == list(map(state_key, expected.palette_raw))
    assert result.present == expected.present


def test_inspect_garden_without_writing(tmp_path, capsys):
    path = EXAMPLES / "garden.nbt"
    info = inspect_structure(path)
    assert info.format == "nbt" and info.palette_count == 3 and info.data_version == 3955
    main([str(path), "--info"])
    assert json.loads(capsys.readouterr().out)["palette_count"] == 3
    with pytest.raises(ValueError, match="choose 0 to 2"):
        load_structure(path, palette_index=3)
    with pytest.raises(ValueError, match="max_nbt_bytes"):
        inspect_structure(path, max_nbt_bytes=1)
    output = tmp_path / "result.snbt"
    for extra in ([str(output), "--info"], ["--info", "--palette", "0"], []):
        with pytest.raises(SystemExit):
            main([str(path), *extra])
    assert not output.exists()


def test_inspect_lists_overlapping_regions_before_selection(tmp_path):
    from structura_core.nbt_io import load_root, write_root

    root = load_root(Path(__file__).parent / "fixtures" / "signed-regions.litematic")
    root["Regions"]["duplicate"] = root["Regions"]["negative"]
    path = tmp_path / "overlap.litematic"
    write_root(root, path)
    info = inspect_structure(path)
    assert info.format == "litematic" and info.size == (8, 3, 7)
    assert info.palette_count is None
    assert set(info.region_names) == {"positive", "negative", "duplicate"}
    assert load_structure(path, region="negative").size == (5, 3, 7)
    with pytest.raises(ValueError, match="overlapping"):
        load_structure(path)


def test_inspect_all_containers_without_translation(tmp_path):
    fixtures = Path(__file__).parent / "fixtures"
    for name, kind in [("amulet-bedrock.mcstructure", "mcstructure"), ("amulet-v3.schem", "schem")]:
        info = inspect_structure(fixtures / name)
        assert info.format == kind and info.palette_count is None
    path = tmp_path / "one.snbt"
    path.write_text('{DataVersion:3955,size:[1,1,1],palette:[{Name:"minecraft:stone"}],blocks:[{pos:[0,0,0],state:0}]}')
    assert inspect_structure(path).format == "snbt"
    legacy = convert_structure(path, tmp_path / "one.schematic")
    info = inspect_structure(legacy)
    assert info.format == "schematic" and info.data_version is None and info.size == (1, 1, 1)
