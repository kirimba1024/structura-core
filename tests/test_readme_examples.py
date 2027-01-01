from pathlib import Path

import pytest

from structura_core import ConversionWarning, convert_structure, load_structure, state_key


EXAMPLES = Path(__file__).parents[1] / "docs" / "examples"


def test_readme_downloads_convert_as_shown(tmp_path):
    with pytest.warns(ConversionWarning, match="region"):
        bee = convert_structure(EXAMPLES / "bee.litematic", tmp_path / "bee.schem")
    assert load_structure(bee).size == (17, 20, 13)
    penguin = convert_structure(EXAMPLES / "penguin.schem", tmp_path / "penguin.nbt", strict=True)
    assert load_structure(penguin).size == (17, 18, 13)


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
