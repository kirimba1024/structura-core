# structura-core

Convert Minecraft builds between six file formats. Use one command or a few lines of Python.

| [Download the bee · `bee.litematic`](https://raw.githubusercontent.com/kirimba1024/structura-core/main/docs/examples/bee.litematic) | [Download the penguin · `penguin.schem`](https://raw.githubusercontent.com/kirimba1024/structura-core/main/docs/examples/penguin.schem) |
|:---:|:---:|
| ![A bee above a meadow of daisies](https://raw.githubusercontent.com/kirimba1024/structura-core/main/docs/examples/bee.png) | ![A penguin with a red scarf on a tiny iceberg](https://raw.githubusercontent.com/kirimba1024/structura-core/main/docs/examples/penguin.png) |

## Convert a build

Download either build above. The file ending picks the output format.

```bash
python -m pip install structura-core
structura-convert bee.litematic bee.schem
```

The bee keeps its blocks. Sponge drops the Litematica region name, so Core prints a warning.
Add `--strict` to stop before writing if anything would be lost.

## Use Python

```python
from structura_core import convert_structure, inspect_structure, load_structure

print(inspect_structure("penguin.schem").size)  # (17, 18, 13)
path = convert_structure("penguin.schem", "penguin.nbt", strict=True)
penguin = load_structure(path)
print(penguin.name_at((8, 2, 6)))  # minecraft:snow_block
```

Use a separate output path. A successful conversion replaces an existing file.

## One garden, three seasons

[Download `garden.nbt`](https://raw.githubusercontent.com/kirimba1024/structura-core/main/docs/examples/garden.nbt). Each palette changes the blocks in the same build.

| Spring · `0` | Autumn · `1` | Winter · `2` |
|:---:|:---:|:---:|
| ![Cherry blossom over a garden bridge](https://raw.githubusercontent.com/kirimba1024/structura-core/main/docs/examples/spring.png) | ![Orange and gold trees by the stream](https://raw.githubusercontent.com/kirimba1024/structura-core/main/docs/examples/autumn.png) | ![Snow on the trees and ice below the bridge](https://raw.githubusercontent.com/kirimba1024/structura-core/main/docs/examples/winter.png) |

```bash
structura-convert garden.nbt winter.nbt --palette 2
```

This saves winter alone. Leave out `--palette` to keep all three in a Java NBT copy.
Use `structura-convert garden.nbt --info` or `inspect_structure("garden.nbt").palette_count` to check your options.
Make pictures like these with [structura-render](https://github.com/kirimba1024/structura-render).

## Supported files

- Java `.nbt` and `.snbt`, Litematica `.litematic` and Sponge `.schem` work out of the box.
- Legacy `.schematic` supports older blocks. Install `structura-core[legacy]` to import entities.
- Bedrock `.mcstructure` needs `structura-core[bedrock]` to switch editions. Some blocks and entities can change or be lost.

[Guide](https://github.com/kirimba1024/structura-core/blob/main/docs/guide.md) · [Formats and limits](https://github.com/kirimba1024/structura-core/blob/main/docs/formats.md) · [World backups](https://github.com/kirimba1024/structura-core/blob/main/docs/world-writing.md) · [Changelog](https://github.com/kirimba1024/structura-core/blob/main/CHANGELOG.md)
