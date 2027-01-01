"""Build the bidirectional Alpha index from the verified Java 1.21.1 tables in Structura."""

import argparse
import json
from itertools import product
from pathlib import Path


def generate(sources):
    catalog = json.loads((sources / "BlockStates.json").read_text())["blocks"]
    states = json.loads((sources / "LegacyStates.json").read_text())
    index = {}
    pairs = {64, 71, 193, 194, 195, 196, 197, 175}

    def unpack(key):
        identifier = states[str(key)]
        name, _, props = identifier.partition("[")
        return name, dict(pair.split("=") for pair in props.rstrip("]").split(",") if pair)

    def add(name, props, key):
        defaults = catalog[name]["defaults"]
        if props.keys() != defaults.keys():
            raise ValueError(name)
        variants = index.setdefault(name, {"defaults": defaults, "states": {}})["states"]
        variant = ",".join(f"{k}={v}" for k, v in sorted(props.items()) if defaults[k] != v)
        variants.setdefault(variant, []).append(key)

    for key in map(int, states):
        if key >> 4 not in pairs:
            add(*unpack(key), key)
    for number in pairs:
        for lower, upper in product(range(8), range(8, 16)):
            name, props = unpack(number * 16 + lower)
            _, other = unpack(number * 16 + upper)
            if number != 175:
                props.update(hinge=other["hinge"], powered=other["powered"])
            add(name, props, [number * 16 + lower, number * 16 + upper])
    for block in index.values():
        for values in block["states"].values():
            values.sort()
    registry = json.loads((sources / "LegacyContext.json").read_text())["names"]
    return {"registry": {name: key >> 4 for name, key in registry.items()}, "blocks": index}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("swift_project", type=Path)
    sources = parser.parse_args().swift_project / "Modules/Engine/Formats/Sources"
    target = Path(__file__).resolve().parents[1] / "src/structura_core/alpha_palette.json"
    target.write_text(json.dumps(generate(sources), sort_keys=True, separators=(",", ":")) + "\n")
