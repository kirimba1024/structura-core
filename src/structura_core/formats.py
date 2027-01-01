"""Structure containers, file selectors and normalized input."""

import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple

from amulet_nbt import CompoundTag, ListTag

from .alpha import AlphaSchematic
from .bedrock import Mcstructure
from .conversion_losses import ConversionWarning
from .java_upgrade import check_target, upgrade
from .limits import DEFAULT_MAX_BLOCKS, DEFAULT_MAX_NBT_BYTES, check_volume
from .litematic import Litematic
from .nbt_io import PathInput, load_root
from .schematic import Schematic
from .structure import Structure
from .version import JAVA_VERSION

STRUCTURE_SUFFIXES = (".nbt", ".snbt", ".litematic", ".schem", ".mcstructure", ".schematic")


def _container(root):
    def sponge(tag):
        return (isinstance(tag, CompoundTag) and {"Width", "Height", "Length", "Version"} <= tag.keys()
                and ("Materials" not in tag or "Palette" in tag or "BlockData" in tag
                     or isinstance(tag.get("Blocks"), CompoundTag)))

    fields = root.keys()
    matches = [
        kind for kind, present in (
            (Structure, "size" in fields and bool(fields & {"palette", "palettes", "blocks"})),
            (Litematic, {"Version", "MinecraftDataVersion", "Regions"} <= fields),
            (Schematic, sponge(root)),
            (Schematic, sponge(root.get("Schematic"))),
            (AlphaSchematic, {"Width", "Height", "Length", "Materials", "Blocks", "Data"} <= fields),
            (Mcstructure, {"format_version", "size", "structure_world_origin", "structure"} <= fields),
        ) if present
    ]
    if len(matches) != 1:
        raise ValueError("ambiguous structure container" if matches else "unrecognized structure header")
    return matches[0]


def open_document(path, *, region, palette_index, max_blocks, max_nbt_bytes, source_data_version,
                  target_data_version=None):
    path = Path(path).expanduser()
    suffix = path.suffix.lower()
    if suffix not in STRUCTURE_SUFFIXES:
        raise ValueError(f"unsupported input {path.suffix!r}, expected {', '.join(STRUCTURE_SUFFIXES)}")
    check_volume(0, max_blocks)
    root = load_root(path, max_nbt_bytes=max_nbt_bytes, little_endian=suffix == ".mcstructure")
    kind = _container(root)
    if target_data_version is not None:
        check_target(target_data_version)
        if kind in (Mcstructure, AlphaSchematic):
            raise ValueError("target_data_version requires a Java structure, Sponge or Litematic input")
    if region is not None and kind is not Litematic:
        raise ValueError("region applies only to Litematic input")
    if palette_index is not None and kind is not Structure:
        raise ValueError("palette_index applies only to Java Structure NBT or SNBT")
    if source_data_version is not None and kind is not Schematic:
        raise ValueError("source_data_version applies only to Sponge input")
    if kind is Structure:
        if isinstance(root.get("blocks"), ListTag):
            check_volume(len(root["blocks"]), max_blocks)
        return Structure._from_loaded(root, path, 0 if palette_index is None else palette_index)
    if kind is Mcstructure:
        return Mcstructure._from_loaded(root, path, max_blocks)
    if kind is AlphaSchematic:
        return AlphaSchematic(root, path, max_blocks)
    if kind is Litematic:
        return Litematic._from_loaded(root, path)
    document = Schematic._from_loaded(root, path)
    document._source_version(source_data_version)
    return document


@dataclass(frozen=True)
class StructureInfo:
    """File details and available choices for load_structure and convert_structure."""

    format: str
    size: Tuple[int, int, int]
    data_version: Optional[int] = None
    region_names: Tuple[str, ...] = ()
    palette_count: Optional[int] = None


def inspect_structure(path: PathInput, *, max_blocks: int = DEFAULT_MAX_BLOCKS,
                      max_nbt_bytes: int = DEFAULT_MAX_NBT_BYTES) -> StructureInfo:
    """List dimensions and selectors without merging regions or translating editions."""
    doc = open_document(path, region=None, palette_index=None, max_blocks=max_blocks,
                        max_nbt_bytes=max_nbt_bytes, source_data_version=None)
    if isinstance(doc, Structure):
        kind = "snbt" if doc.path.suffix.lower() == ".snbt" else "nbt"
        return StructureInfo(kind, doc.size, doc.data_version, palette_count=len(doc.palettes_raw))
    if isinstance(doc, Litematic):
        return StructureInfo("litematic", doc.size, doc.data_version, region_names=doc.region_names)
    if isinstance(doc, Schematic):
        return StructureInfo("schem", doc.size, doc.data_version)
    return StructureInfo("mcstructure" if isinstance(doc, Mcstructure) else "schematic", doc.size)


def normalize(document, *, region, max_blocks, source_data_version, target_version, strict):
    if isinstance(document, Structure):
        return document
    if isinstance(document, Litematic):
        return document.to_structure(region=region, max_blocks=max_blocks)
    if isinstance(document, Schematic):
        return document.to_structure(max_blocks=max_blocks, data_version=source_data_version)
    if isinstance(document, Mcstructure):
        return document.to_structure(target_version=target_version if target_version is not None else (1, 21, 0),
                                     strict=strict, max_blocks=max_blocks)
    version = ".".join(map(str, JAVA_VERSION))
    message = f"Legacy schematic is normalized to Java {version}, legacy format metadata is not retained"
    if strict:
        raise ValueError(message)
    warnings.warn(message, ConversionWarning, stacklevel=3)
    return document.to_structure(max_blocks)


def load_structure(path: PathInput, *, region: Optional[str] = None, palette_index: Optional[int] = None,
                   max_blocks: int = DEFAULT_MAX_BLOCKS, max_nbt_bytes: int = DEFAULT_MAX_NBT_BYTES,
                   source_data_version: Optional[int] = None,
                   target_version: Optional[Tuple[int, int, int]] = None,
                   target_data_version: Optional[int] = None, strict: bool = False) -> Structure:
    """Read a selected view, optionally upgrading Java blocks with target_data_version=3955."""
    document = open_document(path, region=region, palette_index=palette_index, max_blocks=max_blocks,
                             max_nbt_bytes=max_nbt_bytes, source_data_version=source_data_version,
                             target_data_version=target_data_version)
    if target_version is not None and not isinstance(document, Mcstructure):
        raise ValueError("target_version applies only to Bedrock input")
    src = normalize(document, region=region, max_blocks=max_blocks, source_data_version=source_data_version,
                    target_version=target_version, strict=strict)
    return upgrade(src, strict=strict) if target_data_version is not None else src
