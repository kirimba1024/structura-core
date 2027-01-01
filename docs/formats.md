# Format recipes

[Format table](https://github.com/kirimba1024/structura-core#formats)
· [Conversion guide](guide.md)

## Conversion matrix and round-trip coverage

Rows are inputs and columns are outputs. `J` converts Java structure data,
`B` translates editions with `[bedrock]`, `L` imports Alpha, `A` writes
representable blocks as Alpha and `C` copies a native document with no selection.

| Input | `.nbt` | `.snbt` | `.litematic` | `.schem` | `.mcstructure` | `.schematic` |
|---|---|---|---|---|---|---|
| `.nbt` | C | J | J | J | B | A |
| `.snbt` | J | C | J | J | B | A |
| `.litematic` | J | J | C | J | B | A |
| `.schem` | J | J | J | C | B | A |
| `.mcstructure` | B | B | B | B | C | B+A |
| `.schematic` | L | L | L | L | L+B | C |

`tests/test_conversion_invariants.py` checks all 16 Java pairs over three return
cycles. Its snapshot compares dimensions, DataVersion, origin, occupied cells,
state properties, block NBT including exact tag/array types, and entities including
duplicates. Palette indices and record order may change without changing that data.
The fixture includes explicit air, structure void, waterlogged stairs, a chest
inventory, Unicode text and fractional entity positions. Sparse-cell normalization
is checked separately because Litematic fills holes with structure void and Sponge
fills them with air; Sponge loss is rejected by strict mode.

`tests/test_format_matrix.py` adds the nine pairs involving Bedrock, also over three
return cycles, and all five legacy import destinations. These cases use a deliberately
representable set of blocks and a fixed Java 1.21.0 schema for Bedrock; they do not
assert that arbitrary NBT, entities or every Minecraft block translates losslessly.
The six Alpha output routes check the actual block arrays in X, Z, Y order.
`test_conversion_safety.py` also covers refusal cases, including mismatched doors,
unsupported blocks and damaged native containers.

## Upgrade Java blocks

A format change keeps the original Java version by default. To upgrade a
Java structure, Sponge schematic or Litematica build to Java 1.21.1, use
`--target-data-version 3955`. For example, an old `minecraft:grass_path`
becomes `minecraft:dirt_path`. A cauldron with two levels of water becomes
`minecraft:water_cauldron[level=2]`.

```bash
structura-convert old.nbt updated.nbt --target-data-version 3955 --strict
```

```python
from structura_core import load_structure

updated = load_structure("old.nbt", target_data_version=3955, strict=True)
assert updated.data_version == 3955
```

Pass `updated` directly to a renderer, or use
`convert_structure("old.nbt", "updated.nbt", target_data_version=3955, strict=True)`
to write a file. The source must have a known version from DataVersion 1519
through 3955. For a Sponge v1 file, supply the actual missing
`source_data_version` separately. Between recorded versions the reader uses
the most recent earlier schema. Unknown source blocks, invalid properties,
unsupported targets and downgrades fail before writing.

The upgrade translates block names and properties. It keeps ordinary entity
and block entity NBT unchanged. These payloads and known irreversible block
mappings cause a warning, or a refusal in strict mode. Review older entity
data in a test world. Updating the version of a Sponge or Litematica file
rebuilds the document with the usual cross-format loss checks. A file already
at 3955 needs no upgrade. Bedrock translation uses `target_version` separately.

## Alpha schematics

```bash
structura-convert pair.schem pair.schematic --strict
structura-convert pair.schematic backup.schematic --strict
```

Alpha export uses the Java 1.21.1 reverse lookup included with Core. It needs
explicit cells throughout the box, dimensions from 1 to 32,767 and blocks that
have a numeric ID and metadata combination. Use matching halves for doors and
tall plants. Leaf distances must match the logs and leaves in the selection.
Modern entities, block entities and unsupported states cause an error even
with warnings allowed. Alpha has no Java `DataVersion` field.

Native Alpha copies validate dimensions and arrays, retaining `AddBlocks`,
numeric IDs, entities and unrecognized fields. For conversion, the base reader
uses both halves of doors and plants, rebuilds leaf distances and resolves
`AddBlocks` using `SchematicaMapping` or `BlockIDs` when present. An unmapped
extended ID, unknown registry entry in use or incomplete pair stops translation.

Files with entities or block entities require `[legacy]`. This route uses
Amulet and refuses registry remaps that the adapter would misread. Version
translation can change block properties or object data. Every Alpha import
reports a metadata warning, so `--strict` permits only native copies of Alpha
input. Keep the original file if you need an exact copy.

## What a round trip checks

Native-copy tests compare typed document trees, including unknown fields, in
`test_conversion_api.py` and `test_additional_formats.py`. The latter also checks
NBT ↔ SNBT with alternative palettes and metadata, Bedrock layers and an independent
Amulet reader. Other tests cover signed Litematic regions and Sponge v1–v3 fixtures.

Cross-format cycles compare only mutually representable structure data. They do
not preserve document-specific metadata, region layout, scheduled ticks, biomes,
alternative palettes or offsets where the destination cannot carry them. Conversion
warnings expose documented losses; strict mode rejects them before replacing output.
This is regression coverage of the format contract, not proof for every possible
file, game version, modded block or in-game interpretation.

## SNBT: readable structure data

```bash
structura-convert house.nbt house.snbt --strict
structura-convert house.snbt restored.nbt --strict
```

SNBT is UTF-8 text. A Java structure keeps its palettes, entities and unknown
fields. An empty list is written as `[]` and read with element type 0. Other
empty-list types produce a warning and strict conversion refuses them.
The binary `.nbt` path retains all 13 element tags. Duplicate text keys and
ambiguous container headers are rejected.
`load_structure("house.snbt", max_nbt_bytes=8_000_000)` bounds text before
parsing. Binary NBT is more compact for distribution.

## Sponge v1: keep the source version explicit

```bash
structura-convert old.schem native-copy.schem --strict
structura-convert old.schem normalized.nbt --source-data-version 1343 --strict
```

1343 means the source is Java 1.12.2; declaring it does not translate states.
It cannot contradict a DataVersion already present. Native copies need no
version declaration. The reader supports local palettes, VarInts and
TileEntities; global numeric registries are unsupported.

## Bedrock: native documents and optional block translation

```python
from structura_core import Mcstructure

document = Mcstructure("bedrock.mcstructure")
print(document.size, document.origin)
document.save("native-copy.mcstructure")
```

Base-package copies retain both block layers, entities, block-position data,
origin, unknown fields and UTF-8 strings. Input must be format v1 with the
default palette and two correctly sized index arrays. Native copies do not
upgrade versions; the [standard input guards](guide.md#allocation-guards) apply.

```bash
pip install 'structura-core[bedrock]'
structura-convert house.nbt house.mcstructure --target-version 1.21.0
structura-convert house.mcstructure house.nbt --target-version 1.21.0
```

Python: `load_structure(path, target_version=(1, 21, 0), strict=True)` or
`convert_structure(source, output, target_version=(1, 21, 0), strict=True)`.

| Translation rule | Contract |
|---|---|
| Target | Defaults to 1.21.0; must exactly match a destination schema in installed PyMCTranslate. Java output receives its DataVersion. |
| Source | Java uses the latest known schema no newer than its DataVersion; future versions are rejected. Bedrock uses each palette entry's version. Pre-1.13 numeric blocks are unsupported. |
| Blocks | Known vanilla states and waterlogging; missing cells remain absent, authored air remains air. Normalized coordinates are local; `source_origin` retains origin. |
| Reported losses | Ordinary entities are omitted. Block NBT has a fidelity warning. Changed round-trip states, dropped secondary layers and missing neighbour context are reported. |
| Rejected cases | Unknown blocks/properties, unsupported block-to-entity conversion and neighbour-dependent operations across mixed Bedrock schemas. |

`ConversionWarning` reports approximations; strict mode rejects them before
publishing output. Arbitrary Java/Bedrock conversion is not lossless. Fixtures
are independently generated by Amulet Core, but have not been checked in-game.
The adapter reuses Amulet/PyMCTranslate; no game resources or translation tables
are bundled.
