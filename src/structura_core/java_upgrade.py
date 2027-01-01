"""Opt-in Java block upgrades using Structura's versioned block schemas."""

import json
import warnings
from copy import copy
from functools import lru_cache
from importlib.resources import files

from amulet_nbt import CompoundTag, IntTag, ListTag

from .blockstates import parse_state
from .conversion_losses import ConversionWarning
from .validation import int32
from .version import DATA_VERSION


@lru_cache(maxsize=1)
def _tables():
    tables = json.loads(files(__package__).joinpath("java_upgrade.json").read_text(encoding="utf-8"))
    if tables["target"] != DATA_VERSION:
        raise ValueError("Java upgrade tables do not match the package target")
    return tables


def check_target(target):
    if int32(target, "target_data_version") != DATA_VERSION:
        raise ValueError(f"Java upgrades support only target_data_version={DATA_VERSION}")


def _translate(entry, version, notices):
    name = str(entry["Name"])
    tables = _tables()
    for since, schema_id, rule_id in reversed(tables["blocks"].get(name, ())):
        if since <= version:
            break
    else:
        schema_id = None
    if schema_id is None:
        raise ValueError(f"unknown block {name} in source DataVersion {version}")
    schema = tables["schemas"][schema_id]
    properties = dict(schema["defaults"])
    for key, value in entry.get("Properties", {}).items():
        if str(value) not in schema["properties"].get(key, ()):
            raise ValueError(f"invalid {name}[{key}={value}] in source DataVersion {version}")
        properties[key] = str(value)
    source = ",".join(f"{k}={v}" for k, v in sorted(properties.items()))
    rule = tables["rules"][rule_id].get(source)
    if rule is None:
        target = f"[{source}]" if source else ""
    else:
        target, messages = rule
        notices.update(messages)
    translated = parse_state(name + target if not target or target.startswith("[") else target)
    translated.update({k: v for k, v in entry.items() if k not in ("Name", "Properties")})
    return translated


def upgrade(src, *, strict, all_palettes=True):
    if src.data_version == DATA_VERSION:
        return src
    if not 1519 <= src.data_version < DATA_VERSION:
        raise ValueError(f"Java upgrades require a source DataVersion from 1519 to {DATA_VERSION}")
    notices = set()
    if src.entities or src.block_nbt:
        notices.add("entity and block entity NBT retains its original schema")
    result = copy(src)
    result.palettes_raw = [
        [_translate(entry, src.data_version, notices) for entry in palette]
        if all_palettes or i == src.palette_index else palette
        for i, palette in enumerate(src.palettes_raw)
    ]
    if notices:
        message = "Java upgrade: " + ", ".join(sorted(notices))
        if strict:
            raise ValueError(message)
        warnings.warn(message, ConversionWarning, stacklevel=3)
    result.data_version = DATA_VERSION
    root = result._root = CompoundTag(dict(src._root))
    root["DataVersion"] = IntTag(DATA_VERSION)
    if "palettes" in root and "palette" in root:
        raise ValueError("cannot upgrade a document with both palette and palettes")
    if result.palette_raw:
        if "palettes" in root:
            root["palettes"] = ListTag([ListTag(palette) for palette in result.palettes_raw])
        else:
            root["palette"] = ListTag(result.palette_raw)
    result.validate()
    return result
