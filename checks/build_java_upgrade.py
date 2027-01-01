"""Factor Structura's Java version tables into shared schemas and state mappings."""

import argparse
import gzip
import json
from collections import defaultdict
from pathlib import Path


def _read(path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        return json.load(stream)


def generate(sources):
    library = _read(sources / "JavaHistorical.json.gz")
    exact = _read(sources / "JavaBlockSchemas.json.gz")
    current = json.loads((sources / "BlockStates.json").read_text())
    versions = {int(k): library["tables"][v] for k, v in library["versions"].items()}
    versions[3953] = dict(blocks=current["blocks"], translations={})
    changes = sorted(versions.keys() | {i for k in exact for i in (int(k), int(k) + 1)})
    blocks = defaultdict(list)
    schemas, rules = {}, {}

    def intern(items, value):
        key = json.dumps(value, sort_keys=True, separators=(",", ":"))
        return items.setdefault(key, len(items))

    for version in changes:
        table = versions[max(k for k in versions if k <= version)]
        definitions = exact.get(str(version), table)["blocks"]
        translations = defaultdict(dict)
        for key, entry in table["translations"].items():
            name, _, source = key.partition("[")
            target = entry["state"]
            if target.partition("[")[0] == name:
                target = target[len(name):]
            translations[name][source.rstrip("]")] = [target, entry["warnings"]]
        for name in sorted(blocks.keys() | definitions.keys()):
            if name in definitions:
                definition = definitions[name]
                schema = {k: definition[k] for k in ("defaults", "properties")}
                ids = [intern(schemas, schema), intern(rules, translations[name])]
            else:
                ids = [None, None]
            timeline = blocks[name]
            if not timeline or timeline[-1][1:] != ids:
                timeline.append([version, *ids])

    return {
        "target": current["dataVersion"], "blocks": blocks,
        "schemas": list(map(json.loads, schemas)), "rules": list(map(json.loads, rules)),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("swift_project", type=Path)
    sources = parser.parse_args().swift_project / "Modules/Engine/Formats/Sources"
    target = Path(__file__).resolve().parents[1] / "src/structura_core/java_upgrade.json"
    target.write_text(json.dumps(generate(sources), sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
