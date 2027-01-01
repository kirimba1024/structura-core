# Conversion guide

[Quick start and formats](https://github.com/kirimba1024/structura-core#readme)
· [SNBT, Sponge v1 and Bedrock recipes](formats.md)

## Try it without a download

Run this in an empty directory. It creates a two-block Java structure, converts
it to Sponge and reads it back.

```python
from pathlib import Path
from structura_core import convert_structure, load_structure

source = Path("pair.snbt")
source.write_text(
    '{DataVersion:3955,size:[2,1,1],'
    'palette:[{Name:"minecraft:stone"},{Name:"minecraft:gold_block"}],'
    'blocks:[{pos:[0,0,0],state:0},{pos:[1,0,0],state:1}]}',
    encoding="utf-8",
)
output = convert_structure(source, "pair.schem", strict=True)
assert load_structure(output).name_at((1, 0, 0)) == "minecraft:gold_block"
```

## Check a file first

`structura-convert house.litematic --info` prints JSON without creating a file.
Use the same information in Python to offer a region or palette picker.

```python
from structura_core import inspect_structure, load_structure

info = inspect_structure("house.litematic")
print(info.format, info.size, info.region_names)
house = load_structure("house.litematic", region=info.region_names[0])
```

Dimensions are in X, Y, Z order. Litematica reports the combined bounds even
when regions overlap. Java NBT and SNBT expose `palette_count`, with indices
starting at zero. Other files report `None` for that field. A missing Java
`data_version` also reads as `None`. Inspection reads NBT and checks the
container. It skips translation and does not validate every region's blocks.

## Choose what to keep

| Task | CLI option | Python keyword |
|---|---|---|
| Pick one Litematica region, required when regions overlap | `--region Main` | `region="Main"` |
| Pick one Java palette, counted from zero | `--palette 0` | `palette_index=0` |
| Supply the missing game version in Sponge v1 | `--source-data-version 1343` | `source_data_version=1343` |
| Upgrade Java blocks to 1.21.1 | `--target-data-version 3955` | `target_data_version=3955` |
| Reject reported losses | `--strict` | `strict=True` |

A same-format copy without a selector retains the full document. Selecting a
palette explicitly exports just that variant. Java conversion keeps the source
`DataVersion` by default. [Block upgrades](https://github.com/kirimba1024/structura-core/blob/main/docs/formats.md#upgrade-java-blocks)
are opt-in and leave entity NBT in its original schema.

Python reports `ConversionWarning` for known losses. Typical examples include
omitted cells becoming air in Sponge and typed empty lists becoming `[]` in
SNBT. Strict mode raises `ValueError`. Use a separate destination. A successful
conversion replaces an existing output file.

## Native conversion

Use [Java block upgrades](formats.md#upgrade-java-blocks) to translate
older block names and properties explicitly. `source_data_version` supplies
missing input metadata. `target_data_version=3955` requests a Java upgrade.
The separate `target_version` tuple selects a Bedrock translation schema.


```python
from structura_core import Litematic, Structure, convert_structure, export_litematic, load_structure

document = Litematic("house.litematic")
print(document.region_names)
structure = load_structure("house.litematic", region="Main")
export_litematic(structure, "single-region.litematic")
convert_structure("house.schem", "native-copy.schem", strict=True)
structure = Structure.from_bytes(nbt_bytes)
structure = Structure.from_root(nbt_compound)
```

`from_root` copies caller-owned NBT; both in-memory constructors share file
validation. Structure inputs use the active palette. CLI notices go to stderr; stdout
is the output path.

| Operation | Contract |
|---|---|
| Structure NBT save | Retains palettes, root metadata, block-record fields, block entities and entities. Repeated saves produce reproducible gzip bytes, not necessarily original bytes. |
| Native Litematic/Sponge/Bedrock/Alpha copy | Retains native layout, version and unknown fields without normalization. |
| Cross-format conversion | Reports observed omissions with `ConversionWarning`; strict mode rejects them before writing. Missing cells, offsets and metadata follow each destination's rules. |

Use distinct input and output paths. Failed serialization preserves the
previous destination. Strict mode checks documented losses. Validate important
builds in your target version of the game.

The suffix selects binary NBT, UTF-8 SNBT or little-endian Bedrock NBT.
The header identifies the container. `region` applies to Litematica and
`palette_index` to Java structures. Even `palette_index=0` is an explicit
selection when converting a file. Omit it for a full native copy. Selecting
one of several palettes reports the omitted variants. When you pass a
`Structure`, Java output keeps all its palettes and other formats use the
active palette.

## Litematic

New Litematic output is v5 for DataVersion ≤3700, otherwise v7. Litemapy is
only a fixture generator, not a dependency.

- `Litematic.save()` retains all regions, metadata, pending ticks and unknown fields.
- `to_structure()` combines disjoint regions in one bounding box, retaining block states, block entities and entity payloads/positions. Overlaps fail; select `region="Main"` explicitly.
- Negative region sizes do not mirror blocks. Local positions become nonnegative; `source_origin` maps them back to schematic coordinates.
- `export_litematic()` writes one region at `(0,0,0)` using the selected palette. Missing cells become `minecraft:structure_void`; authored air remains air. Entity IDs are required.

Normalization loses region names/layout, origin, previews, ticks and arbitrary
native metadata. Alternative Structure palettes and additional block-record
fields cannot be exported to Litematic. Keep the document when these matter.

## Sponge Schematic

```python
from structura_core import Schematic

document = Schematic("house.schem")
print(document.size, document.offset)
structure = document.to_structure()
document.save("copy.schem")
```

`from_root()` owns a copy. Native copies retain version layout, offset, biomes,
metadata and unknown NBT.
V1 without a DataVersion needs an explicit [source version](formats.md#sponge-v1-keep-the-source-version-explicit)
for normalization, but not copying.

`to_structure()` retains block properties, block-entity NBT, entity payloads and
fractional positions. Coordinates stay local; `source_origin` holds the paste
offset. Conversion to Structure/Litematic loses biomes, offset, document
metadata and unknown v3 entity-container fields.

Sparse palette indices and unsigned dimensions are supported. Malformed
VarInts, invalid indices, duplicate block entities and excessive volumes fail.
V3 without Blocks retains entities without inventing air cells. A local
palette is required when blocks exist; global numeric registries are unsupported.
Independent Amulet Core fixtures verify v2/v3 layouts, offsets and multibyte indices.

Sponge export uses the selected palette, fills missing cells with air, requires
entity IDs, and retains source DataVersion. It includes entities and block NBT.
The standalone command is `structura-export-schematic house.nbt house.schem`.

## Allocation guards

Native file readers and `Structure.from_bytes` limit input/decompressed NBT to
256 MiB each, before parsing; the input limit also covers UTF-8 SNBT and native
copies. Override `max_nbt_bytes` / `--max-nbt-bytes` for trusted larger inputs.
`load_structure` and `convert_structure` default to 2,000,000 cells
(`max_blocks` / `--max-blocks`). Sparse Java input counts block records.
Litematica counts selected regions, validating each independently on native
copy. Sponge, Bedrock and Alpha count the full box. These guards do not bound all parser
allocations or total process memory. Invalid/truncated data raises `ValueError`.

## Legacy conversion and existing helpers

Start with `structura-convert old.schematic house.schem`. The base install
can read a block layout without entities or block entities. Core checks
numeric IDs and the file's legacy registry against the Java 1.21.1 table.
See [Alpha schematics](formats.md#alpha-schematics) for remapping limits.

Use the optional Amulet adapter for legacy objects and for the dedicated
`structura-convert-legacy` command.

```bash
pip install 'structura-core[legacy]'
structura-convert-legacy old.schematic preserved.nbt --all-entities
```

Conversion preserves selection bounds, authored air, bedrock and connections.
`preserve_all_entities=True` / `--all-entities` also retains every source entity;
otherwise only paintings and item frames are retained. Custom namespaces,
translated block-entity IDs and fractional entity positions are preserved.
`--preserve-layout` remains accepted for compatibility.

For the reverse direction, `convert_structure("pair.nbt", "pair.schematic")`
checks [Alpha export limits](formats.md#alpha-schematics) before writing.
`structura-export-schematic` remains the dedicated Sponge `.schem` command.

Legacy defaults come from `structura_core.version`: Java 1.21.1. Callers can
pass another Amulet target. The optional Bedrock adapter defaults to 1.21.0;
its [translation contract](formats.md#bedrock-native-documents-and-optional-block-translation)
is separate. Native I/O needs neither translation extra.

`Structure(path, palette_index=0)` selects a view without dropping palette
variants on save. `save_structure(structure, "copy.nbt", structure.size)` keeps
existing generation helpers available:

- `additions` fill missing cells, preserving authored air; `replacements` overwrite a cell and remove its old block NBT.
- Integer additions select corresponding variants in each palette; string block states apply to every palette.
- Shifts update entity positions and known hanging-entity coordinates, preserving unrelated NBT.
- Coordinates/palette indices must be integers in the NBT range; every saved block is bounds-checked.

## Module responsibilities

`structure.py` validates Structure data, `structure_writer.py` serializes it,
and `nbt.py` re-exports their established entry points. `litematic.py`, `schematic.py`
and `bedrock.py` adapt native documents; `bedrock_translation.py` isolates the
optional translator; `formats.py` selects readers and `convert.py` supplies the
CLI. Native readers retain IDs/properties without a second Minecraft registry.
For development, install this package with `pip install -e '.[legacy,bedrock]'`.
