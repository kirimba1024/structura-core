"""Convert Minecraft structures between Java NBT, SNBT, Litematic, Sponge, Alpha and Bedrock."""

import argparse
import math
from dataclasses import asdict
import json
import sys
import warnings
from os import PathLike
from pathlib import Path
from typing import Optional, Tuple, Union

from amulet_nbt import CompoundTag

from .alpha import AlphaSchematic, _export_alpha
from .bedrock import Mcstructure, export_mcstructure
from .cli import run
from .conversion_losses import ConversionWarning, conversion_losses, document_losses, palette_loss, typed_empty_list
from .export_schematic import export_schematic
from .formats import STRUCTURE_SUFFIXES, inspect_structure, normalize, open_document
from .java_upgrade import check_target, upgrade
from .limits import DEFAULT_MAX_BLOCKS, DEFAULT_MAX_NBT_BYTES, check_volume
from .litematic import Litematic, export_litematic
from .nbt_io import write_root
from .schematic import Schematic
from .structure import Structure
from .structure_writer import structure_root


def convert_structure(source: Union[str, PathLike[str], Structure], output: Union[str, PathLike[str]], *,
                      region: Optional[str] = None, palette_index: Optional[int] = None, strict: bool = False,
                      max_blocks: int = DEFAULT_MAX_BLOCKS,
                      max_nbt_bytes: int = DEFAULT_MAX_NBT_BYTES,
                      source_data_version: Optional[int] = None,
                      target_version: Optional[Tuple[int, int, int]] = None,
                      target_data_version: Optional[int] = None) -> Path:
    """Convert formats, retaining Java versions unless target_data_version=3955 is requested.

    Set strict=True to reject reported losses before writing.
    """
    output = Path(output).expanduser().resolve()
    target = output.suffix.lower()
    if target not in STRUCTURE_SUFFIXES:
        raise ValueError(f"output must end in one of {', '.join(STRUCTURE_SUFFIXES)}")
    if target_data_version is not None and target in {".mcstructure", ".schematic"}:
        raise ValueError("target_data_version requires a Java NBT, SNBT, Litematic or Sponge destination")
    if isinstance(source, Structure):
        if target_data_version is not None:
            check_target(target_data_version)
        if region is not None or palette_index is not None or source_data_version is not None:
            raise ValueError("region, palette_index and source_data_version apply only to file inputs")
        source.validate()
        check_volume(len(source.present), max_blocks)
        document = source
    else:
        path = Path(source).expanduser()
        if path.resolve() == output or (output.exists() and path.samefile(output)):
            raise ValueError("conversion needs a separate destination")
        document = open_document(path, region=region, palette_index=palette_index, max_blocks=max_blocks,
                                 max_nbt_bytes=max_nbt_bytes, source_data_version=source_data_version,
                                 target_data_version=target_data_version)
    if target_version is not None:
        if isinstance(document, Mcstructure) and target == ".mcstructure":
            raise ValueError("native Bedrock copies do not translate game versions")
        if not isinstance(document, Mcstructure) and target != ".mcstructure":
            raise ValueError("target_version applies only to cross-edition Bedrock conversions")
    if isinstance(document, Mcstructure) and target == ".mcstructure":
        return document.save(output, max_blocks=max_blocks)
    keep_version = target_data_version is None or document.data_version == target_data_version
    if isinstance(document, Litematic) and target == ".litematic" and region is None and keep_version:
        return document.save(output, max_blocks=max_blocks)
    if isinstance(document, Schematic) and target == ".schem" and keep_version:
        return document.save(output, max_blocks=max_blocks)
    if isinstance(document, AlphaSchematic) and target == ".schematic":
        return document.save(output)
    src = normalize(document, region=region, max_blocks=max_blocks, source_data_version=source_data_version,
                    target_version=target_version, strict=strict)
    java_output = target in {".nbt", ".snbt"}
    if target_data_version is not None:
        src = upgrade(src, strict=strict, all_palettes=java_output and palette_index is None)
    if java_output:
        losses = conversion_losses(document, src, ".nbt", region)
        native_java = isinstance(document, Structure) and not isinstance(source, Structure)
        root = src._root if native_java else structure_root(src, src.size)
        if palette_index is not None and "palettes" in root:
            if len(src.palettes_raw) > 1:
                losses.append(palette_loss(src))
            root = CompoundTag(dict(root))
            root["palette"] = root.pop("palettes")[src.palette_index]
        if target == ".snbt" and typed_empty_list(root):
            losses.append("element types of empty NBT lists in SNBT")
    else:
        check_volume(math.prod(src.size), max_blocks)
        losses = (document_losses(document, region) if target == ".mcstructure"
                  else conversion_losses(document, src, target, region))
    if losses:
        message = "Conversion omits: " + "; ".join(losses)
        if strict:
            raise ValueError(message)
        warnings.warn(message, ConversionWarning, stacklevel=2)
    if target == ".mcstructure":
        export_mcstructure(src, output, target_version=target_version if target_version is not None else (1, 21, 0),
                           strict=strict, max_blocks=max_blocks)
    elif java_output:
        write_root(root, output)
    elif target == ".schematic":
        _export_alpha(src, output)
    elif target == ".litematic":
        export_litematic(src, output, max_blocks=max_blocks)
    else:
        export_schematic(src, output)
    return output


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("src", type=Path)
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--info", action="store_true", help="show dimensions, regions and palette count as JSON")
    parser.add_argument("--region", help="one named Litematic region")
    parser.add_argument("--palette", type=int, help="export only this Java palette (zero-based)")
    parser.add_argument("--max-blocks", type=int, default=DEFAULT_MAX_BLOCKS)
    parser.add_argument("--max-nbt-bytes", type=int, default=DEFAULT_MAX_NBT_BYTES)
    parser.add_argument("--source-data-version", type=int, help="explicit Minecraft DataVersion for Sponge v1")
    parser.add_argument("--target-data-version", type=int, help="upgrade Java block states to 3955 (Java 1.21.1)")
    parser.add_argument("--target-version", help="exact Java/Bedrock translation schema, e.g. 1.21.0; only for Bedrock conversion")
    parser.add_argument("--strict", action="store_true", help="reject data loss before writing")
    args = parser.parse_args(argv)
    if args.info:
        if (args.strict or any(value is not None for value in (args.output, args.region, args.palette,
                args.source_data_version, args.target_version, args.target_data_version))):
            parser.error("--info accepts an input path and optional size limits only")
        info = run(lambda: inspect_structure(args.src, max_blocks=args.max_blocks, max_nbt_bytes=args.max_nbt_bytes))
        print(json.dumps(asdict(info), ensure_ascii=False, indent=2))
        return
    if args.output is None:
        parser.error("provide an output path or use --info to inspect the input")
    try:
        target_version = tuple(int(value) for value in args.target_version.split(".")) if args.target_version else None
        if target_version is not None and (len(target_version) != 3 or any(value < 0 for value in target_version)):
            raise ValueError("--target-version must contain three nonnegative integers, for example 1.21.0")
    except ValueError as error:
        parser.error(str(error))

    def execute():
        with warnings.catch_warnings(record=True) as notices:
            warnings.simplefilter("always", ConversionWarning)
            convert_structure(args.src, args.output, region=args.region, palette_index=args.palette,
                              strict=args.strict, max_blocks=args.max_blocks, max_nbt_bytes=args.max_nbt_bytes,
                              source_data_version=args.source_data_version, target_version=target_version,
                              target_data_version=args.target_data_version)
        for notice in notices:
            print(f"warning: {notice.message}", file=sys.stderr)
    run(execute)
    print(args.output)


if __name__ == "__main__":
    main()
