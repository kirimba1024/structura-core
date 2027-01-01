# Changelog

## 0.6.7

- Check dimensions, version, region names and palette count with `inspect_structure` or `structura-convert --info`.
- Add opt-in Java block upgrades to 1.21.1 with `target_data_version=3955` on load and conversion.
  Ordinary conversions keep their existing version. Report unchanged entity schemas and lossy block mappings.
- Read Alpha block layouts without Amulet. Resolve extended IDs through legacy registries.
  Stop on unmapped IDs before they can be mistaken for the block in the low byte.
- Write Alpha schematics for dense, representable builds. Verify doors, tall plants and leaf distances.
  Copy native Alpha documents with their numeric IDs, extended bytes and unknown fields.
- Select Java palettes explicitly, including zero, and reject selectors for the wrong container.
  With no selector, native Java conversion keeps all variants and the original tag tree.
- Check Java record counts, native Sponge payloads and every Litematica region before copying.
  Protect the source and reject ambiguous headers, duplicate SNBT keys and same-file conversions.
- Keep empty list types through nested NBT copies. Warn or fail in strict mode when SNBT loses a type.
- Read SNBT in linear cursor order; preserve tag types and metadata.
- Use gzip level 6 and avoid copying block fields that are replaced during writing.
- Normalize Sponge/Litematic cells into numeric mappings without changing sparse or authored-air semantics.
- Cache context-free Bedrock target translations while preserving loss counts and contextual fallback.
- Keep optional Amulet out of base-only chunk checks and report expected CLI failures without tracebacks.
- Fix Windows backup failures when syncing pages of large world files.
- Preserve replacement permissions and allow verified backup restore after moving a world directory.
- Share hashed 64 KiB backup pages for files of at least 1 MiB; retain all revisions and legacy manifests.
- Do not transfer pillar axis properties to mushroom stems.

## 0.6.6

- Read sparse world boxes through an injected chunk reader; preserve exact air variants and block data.
- Validate direct chunk-cell reads and atomic numerical section updates.

## 0.6.5

- Expose section addresses without decoding or enumerating individual blocks.

## 0.6.4

- Add exact immutable 16³ block sections, bounded local region reads and shared
  copy-on-write indexes using the pinned `immutables` dependency.
- Preserve the block mapping, absence, palettes and numerical validation contracts.
- Expose native Sponge bytes without dropping the outer v3 container, allowing
  editor checkpoints to retain unknown fields.

## 0.6.2

- Add compact block arrays and shared block/entity grid transforms for editing.
- Add bounded Java world changes, conflict detection, backups and verified restore,
  preserving block entities, world entities and unknown chunk data.
- Support full saved vertical columns with an explicit cell budget, independent
  of camera height, including legacy palette sections and missing-chunk tracking.
- Supply the world and transform APIs required by Structura Edit 0.1.0a2.
- Include the locking dependency needed for standalone backup restore; keep
  Amulet optional. Use portable manifest/player paths and writable file handles
  for backup synchronization on Windows.

## 0.6.1

- Move geometry, metrics, morphology and placement preparation to structura-geo.
  Analysis imports now use `structura_geo`; its package supplies the analysis CLIs.
- Remove SciPy from core dependencies. Legacy conversion preserves geometry by
  default; `prepare_for_placement=True` reports the new geo entry point.
- Pair this release with structura-geo 0.1.0, which requires core >=0.6.1,<0.7.
  Existing data/conversion APIs retain the current render/edit dependency range.
  Analysis imports and placement defaults require the explicit [migration](docs/migration-0.6.1.md).
- Preserve formatted legacy sign components, existing translated text and literal
  braces. Invalid JSON in an existing message no longer crashes conversion.
- Split structure validation/writing, block states and world reading into modules
  with explicit dependencies; validate world selections and local entity positions.
- Run the complete applicable test suite for the base wheel without translation
  extras, geo or SciPy.

## 0.6.0

- Add bounded SNBT I/O through the existing conversion API.
- Read and copy Sponge v1 natively; normalization requires an explicit source DataVersion.
- Preserve native Bedrock mcstructure documents and add optional, diagnosed Java/Bedrock block translation.

## 0.5.0

- Add typed `convert_structure(source, output, ...)`, used by the native CLI.
  Keep native document copies lossless and retain existing conversion functions.
- Report source-specific conversion losses with `ConversionWarning`; optional
  `strict=True` / `--strict` rejects them before writing.
- Bound input and decompressed NBT to 256 MiB by default, with an explicit
  `max_nbt_bytes` override. Normalize malformed/truncated reads to `ValueError`.
- Ship public type information and check a consumer against the installed wheel.
  Add package documentation, issue and changelog links.

## 0.4.0

- Read Sponge Schematic v2/v3 directly without Amulet Core. Preserve native
  document fields on save; normalize local blocks/entities with explicit
  limits for cross-format conversion, offsets and biomes.
- Add `Schematic` and `.schem` input to `load_structure` / `structura-convert`.
  Validate VarInts, unsigned dimensions, sparse palette indices and entities.
- Share cell limits across native formats and include independent Amulet
  block fixtures for both Sponge versions in the source distribution.

## 0.3.0

- Read Litematic v5–v7 natively, including signed region sizes, palettes crossing
  packed-word boundaries, tile entities and fractional entity positions.
- Add `Litematic`, `load_structure`, `export_litematic` and `structura-convert`.
  Native Litematic copies retain metadata/ticks; cross-format conversion has
  explicit documented limits. Overlaps require a named region choice.
- Add `Structure.from_root` and `Structure.from_bytes` using existing validation.
  Caller-owned compounds are copied. Existing Structure APIs remain available.
- Keep the Minecraft data version unchanged; validate sizes, palette indices,
  entity IDs and configurable allocation limits before export.
- Use reproducible, atomic Litematic writes and include an independently
  generated Litemapy interoperability fixture in the source distribution.

## 0.2.3

- Preserve alternative palettes, unknown root/block fields and entity payloads
  when saving Structure NBT. Additions retain authored air; replacements remain
  the explicit way to overwrite a cell and its block NBT.
- Reject fractional coordinates, malformed records and signed-integer overflow;
  keep existing output files intact when validation or publication fails.
- Export Sponge v2 with a named `Schematic` root, standard block entity fields,
  entities, correct VarInt ordering and unsigned-short dimensions. Export no
  longer requires the `legacy` extra. Omitted cells become air, and the selected
  Structure palette is used.
- Add `prepare_for_placement=False` / `--preserve-layout` and `--all-entities`
  for conversion that retains bounds, air, authored materials and connections.
  The historical placement cleanup remains the converter's default.
- Preserve custom entity namespaces, restore Amulet logging after conversion,
  and include translated block entity IDs so converted files can be exported.
- Test installed wheels before publishing and check the release tag/version.

Sponge export does not translate entity/block versions. Its payloads retain the
source `DataVersion`. Missing entity IDs fail explicitly; files produced by an
older converter without block entity IDs can be regenerated with this version.
