"""Validate Alpha documents and translate their numeric block states."""

import json
import math
from functools import lru_cache
from importlib.resources import files

import numpy as np
from amulet_nbt import ByteArrayTag, CompoundTag, IntTag, ListTag, ShortTag, StringTag

from .block_array import BlockArray
from .blockstates import state_key
from .limits import check_volume
from .nbt_io import write_root
from .structure import Structure
from .validation import compound, compound_list, int32, vector
from .version import DATA_VERSION


class AlphaSchematic:
    def __init__(self, root, path, max_blocks):
        self.root = root
        self.path = path
        if root.get("Materials") != StringTag("Alpha"):
            raise ValueError("expected Alpha schematic materials")
        dimensions = [root.get(field) for field in ("Width", "Height", "Length")]
        if any(not isinstance(value, ShortTag) or not int(value) for value in dimensions):
            raise ValueError("Alpha dimensions must be nonzero shorts")
        size = tuple(int(value) & 65535 for value in dimensions)
        self.size = size
        count = math.prod(size)
        check_volume(count, max_blocks)
        for field in ("Blocks", "Data"):
            if not isinstance(root.get(field), ByteArrayTag) or len(root[field]) != count:
                raise ValueError(f"invalid Alpha {field} array, expected {count} bytes")
        _extended(root, count)
        _registry(root)
        if np.any(np.asarray(root["Data"]).view(np.uint8) > 15):
            raise ValueError("invalid Alpha block metadata")
        seen = set()
        for tile in compound_list(root.get("TileEntities", ListTag()), "TileEntities"):
            pos = tuple(int32(tile.get(axis), "block entity coordinate") for axis in "xyz")
            if pos in seen or any(not 0 <= coord < limit for coord, limit in zip(pos, size)):
                raise ValueError(f"duplicate or out-of-bounds Alpha block entity at {pos}")
            seen.add(pos)
        for entity in compound_list(root.get("Entities", ListTag()), "Entities"):
            vector(entity.get("Pos"), "Alpha entity Pos", integer=False)

    def to_structure(self, max_blocks):
        if self.root.get("TileEntities") or self.root.get("Entities"):
            from .convert_legacy import read_legacy

            root, _ = read_legacy(str(self.path), max_blocks=max_blocks, legacy_root=self.root)
            return Structure._from_loaded(root, self.path, 0)
        sx, sy, sz = self.size
        ids = _canonical_ids(self.root)
        data = np.asarray(self.root["Data"])
        keys = ((ids << 4) | data).reshape(sy, sz, sx)
        context = _context(keys)
        unique, inverse = np.unique((keys << 4) | context, return_inverse=True)
        palette = [_decode(*divmod(int(value), 16)) for value in unique]
        root = CompoundTag({
            "DataVersion": IntTag(DATA_VERSION), "size": ListTag([IntTag(v) for v in self.size]),
            "palette": ListTag(palette), "blocks": ListTag([], 0), "entities": ListTag([], 0),
        })
        result = Structure._from_loaded(root, self.path, 0)
        result.present = BlockArray(inverse.reshape(sy, sz, sx).transpose(2, 0, 1).astype(np.int32))
        result.validate()
        return result

    def save(self, output):
        write_root(self.root, output, name="Schematic")
        return output


@lru_cache(maxsize=1)
def _palette():
    return json.loads(files(__package__).joinpath("alpha_palette.json").read_text(encoding="utf-8"))


def _registry(root):
    names = {}

    def register(key, name):
        if not 0 <= key < 4096 or not name or names.setdefault(key, name) != name:
            raise ValueError(f"invalid or conflicting Alpha registry entry for ID {key}")

    if "SchematicaMapping" in root:
        for name, key in compound(root["SchematicaMapping"], "SchematicaMapping").items():
            register(int32(key, "SchematicaMapping ID"), name)
    if "BlockIDs" in root:
        for key, name in compound(root["BlockIDs"], "BlockIDs").items():
            if not key.isdecimal() or not isinstance(name, StringTag):
                raise ValueError("invalid Alpha BlockIDs entry")
            register(int(key), str(name))
    return names


def _extended(root, count):
    packed = root.get("AddBlocks")
    if packed is not None and (not isinstance(packed, ByteArrayTag) or len(packed) not in (0, (count + 1) // 2)):
        raise ValueError("invalid Alpha AddBlocks")
    return packed


def _canonical_ids(root):
    ids = np.asarray(root["Blocks"]).view(np.uint8).astype(np.uint16)
    packed = _extended(root, len(ids))
    if packed is not None and len(packed):
        high = np.asarray(packed).view(np.uint8).astype(np.uint16)
        high_first = any(field in root for field in ("SchematicaMapping", "BlockIDs", "Biomes", "Icon"))
        for offset in (0, 1):
            shift = 4 * (1 - offset if high_first else offset)
            part = ids[offset::2]
            part |= ((high[:len(part)] >> shift) & 15) << 8
    names = _registry(root)
    if names or np.any(ids > 255):
        remap = np.arange(4096, dtype=np.uint16)
        for value in np.unique(ids):
            number = int(value)
            if number in names:
                name = names[number]
                if name not in _palette()["registry"]:
                    raise ValueError(f"unknown Alpha block {name} (ID {number}), keep the native .schematic")
                remap[number] = _palette()["registry"][name]
            elif number > 255:
                raise ValueError(f"unmapped Alpha block ID {number}, keep the native .schematic")
        ids = remap[ids]
    for number in (253, 254):
        if np.any(ids == number):
            raise ValueError(f"unknown Alpha block ID {number}, keep the native .schematic")
    return ids


def check_legacy_ids(root):
    if root.get("Materials") == StringTag("Alpha"):
        ids = _canonical_ids(root)
        if np.any(ids != np.asarray(root["Blocks"]).view(np.uint8)):
            raise ValueError("Amulet cannot safely translate remapped Alpha IDs, keep the native .schematic")


@lru_cache(maxsize=1)
def _decodings():
    states, pairs = {}, set()
    for name, block in _palette()["blocks"].items():
        for variant, keys in block["states"].items():
            props = dict(block["defaults"])
            if variant:
                props.update(item.split("=", 1) for item in variant.split(","))
            for key in keys:
                if isinstance(key, list):
                    lower, upper = key
                    pairs.add(lower >> 4)
                    states[lower, upper & 15] = name, props
                    states[upper, lower & 15] = name, dict(props, half="upper")
                else:
                    states[key, 0] = name, props
    return states, pairs


def _context(keys):
    ids = keys >> 4
    context = np.zeros_like(keys)
    paired = np.isin(ids, tuple(_decodings()[1]))
    if paired.any():
        lower = paired & ((keys & 8) == 0)
        upper = paired & ~lower
        if (lower[-1].any() or upper[0].any() or np.any(lower[:-1] != upper[1:])
                or np.any(lower[:-1] & (ids[:-1] != ids[1:]))):
            raise ValueError("Alpha door or tall plant needs matching lower and upper halves")
        context[:-1][lower[:-1]] = keys[1:][upper[1:]] & 15
        context[1:][upper[1:]] = keys[:-1][lower[:-1]] & 15
    leaves = (ids == 18) | (ids == 161)
    if leaves.any():
        context[leaves] = _leaf_distances(ids, leaves)[leaves]
    return context


def _decode(key, context):
    leaf = key >> 4 in (18, 161)
    entry = _decodings()[0].get((key, 0 if leaf else context))
    if entry is None:
        raise ValueError(f"cannot translate Alpha block {key >> 4}:{key & 15} without more context")
    name, props = entry
    state = CompoundTag({"Name": StringTag(name)})
    if props:
        values = CompoundTag({k: StringTag(v) for k, v in props.items()})
        if leaf:
            values["distance"] = StringTag(str(context))
        state["Properties"] = values
    return state


def _encode(entry):
    name = str(entry["Name"])
    block = _palette()["blocks"].get(name)
    if block is None:
        raise ValueError(f"Alpha schematic cannot represent {name}")
    properties = dict(block["defaults"])
    properties.update({k: str(v) for k, v in entry.get("Properties", {}).items()})
    distance = None
    if name.endswith("_leaves"):
        distance = properties["distance"]
        properties["distance"] = "7"
        if distance not in ("1", "2", "3", "4", "5", "6", "7"):
            raise ValueError(f"invalid leaf distance in {state_key(entry)}")
    half = properties.get("half")
    if half in ("lower", "upper"):
        properties["half"] = "lower"
    variant = ",".join(f"{k}={v}" for k, v in sorted(properties.items()) if block["defaults"].get(k) != v)
    keys = block["states"].get(variant)
    if not keys:
        raise ValueError(f"Alpha schematic cannot represent {state_key(entry)} exactly")
    if isinstance(keys[0], list):
        return keys[0][int(half == "upper")], (half, name, properties), 0
    return keys[0], None, int(distance or 0)


def _leaf_distances(ids, leaves):
    distance = np.full(ids.shape, 7, dtype=np.uint8)
    distance[(ids == 17) | (ids == 162)] = 0
    for level in range(1, 7):
        frontier = distance == level - 1
        if not frontier.any():
            break
        adjacent = np.zeros_like(frontier)
        for axis in range(3):
            view = adjacent.swapaxes(0, axis)
            source = frontier.swapaxes(0, axis)
            view[1:] |= source[:-1]
            view[:-1] |= source[1:]
        distance[leaves & adjacent & (distance == 7)] = level
    return distance


def _export_alpha(src, output):
    if src.entities or src.block_nbt:
        raise ValueError("Alpha cannot preserve modern block entities or entities, use .nbt or .schem")
    if max(src.size) > 32767 or len(src.present) != math.prod(src.size):
        raise ValueError("Alpha requires a dense structure with dimensions below 32768")
    sx, sy, sz = src.size
    codes = np.empty((sy, sz, sx), dtype=np.uint16)
    encoded = {}
    distances = None
    for (x, y, z), index in src.present.items():
        if index not in encoded:
            encoded[index] = _encode(src.palette_raw[index])
        code, pair, distance = encoded[index]
        codes[y, z, x] = code
        if pair:
            half, name, props = pair
            mate = src.present.get((x, y + (1 if half == "lower" else -1), z))
            if mate is not None and mate not in encoded:
                encoded[mate] = _encode(src.palette_raw[mate])
            other = "upper" if half == "lower" else "lower"
            if mate is None or encoded[mate][1] != (other, name, props):
                raise ValueError(f"Alpha needs a matching {other} half of {name} at {(x, y, z)}")
        if distance:
            if distances is None:
                distances = np.zeros_like(codes, dtype=np.uint8)
            distances[y, z, x] = distance
    ids = (codes >> 4).astype(np.uint8)
    if distances is not None:
        leaves = distances != 0
        if np.any(leaves & (distances != _leaf_distances(ids, leaves))):
            raise ValueError("Alpha cannot reconstruct leaf distances from the selected logs and leaves")
    root = CompoundTag({
        "Materials": StringTag("Alpha"), "Width": ShortTag(sx), "Height": ShortTag(sy),
        "Length": ShortTag(sz), "Blocks": ByteArrayTag(ids.ravel().view(np.int8)),
        "Data": ByteArrayTag((codes.ravel() & 15).astype(np.int8)),
        "TileEntities": ListTag([], 10), "Entities": ListTag([], 10),
    })
    write_root(root, output, name="Schematic")
