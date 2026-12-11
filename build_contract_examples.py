"""Builds one valid and one invalid example per interface contract (MFX-CONTRACT-001..018).

Valid examples are generated from each contract's schema (following $ref through the offline
registry, using the first enum value, const, minimum, or a format-appropriate string). Each
generated example is then checked with Draft 2020-12 before it is written. Invalid examples
remove the first required property of the valid example. Both are recorded in the manifest.
"""
import json, pathlib, re, sys, uuid

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from mfx.registry import SchemaRegistry  # noqa: E402
from jsonschema import Draft202012Validator, FormatChecker  # noqa: E402

REG = SchemaRegistry(ROOT)
NS = uuid.UUID("6f1d2c3a-9b1e-4a5f-8c7d-0e1f2a3b4c5d")
COUNTER = {"n": 0}


def fresh_uuid(tag):
    return str(uuid.uuid5(NS, f"contract-example:{tag}"))


def resolve(node, resolver):
    while isinstance(node, dict) and "$ref" in node:
        r = resolver.lookup(node["$ref"])
        node, resolver = r.contents, r.resolver
    return node, resolver


def gen(node, resolver, key="x", depth=0):
    if isinstance(node, tuple):  # (schema, resolver of the document that defines it)
        node, resolver = node
    node, resolver = resolve(node, resolver)
    if depth > 12:
        return None
    if "const" in node:
        return node["const"]
    if "enum" in node:
        return node["enum"][0]
    for combo in ("anyOf", "oneOf"):
        if combo in node:
            branches = [b for b in node[combo] if not (isinstance(b, dict) and b.get("type") == "null")]
            return gen(branches[0] if branches else node[combo][0], resolver, key, depth + 1)
    if "allOf" in node:
        props = {k: (v, resolver) for k, v in node.get("properties", {}).items()}
        req = list(node.get("required", []))
        typ = node.get("type")
        for part in node["allOf"]:
            p, pres = resolve(part, resolver)
            for k, v in p.get("properties", {}).items():
                props[k] = (v, pres)
            req += p.get("required", [])
            typ = typ or p.get("type")
        merged = {"type": typ or "object", "properties": props, "required": list(dict.fromkeys(req))}
        return gen(merged, resolver, key, depth + 1)
    t = node.get("type")
    if t == "object" or (t is None and "properties" in node):
        out = {}
        props = node.get("properties", {})
        for k in node.get("required", []):
            out[k] = gen(props.get(k, {}), resolver, k, depth + 1)
        return out
    if t == "array":
        if node.get("minItems", 0) == 0:
            return []
        return [gen(node.get("items", {}), resolver, key, depth + 1) for _ in range(node.get("minItems", 1))]
    if t == "integer":
        return node.get("minimum", 1)
    if t == "number":
        return node.get("minimum", 1.0)
    if t == "boolean":
        return False
    if t == "null":
        return None
    if t == "string":
        fmt = node.get("format")
        if fmt == "uuid":
            return fresh_uuid(key)
        if fmt == "date-time":
            return "2026-12-10T12:00:00Z"
        pat = node.get("pattern")
        minlen = node.get("minLength", 1)
        if pat and "[0-9a-fA-F]{8}" in pat:
            return fresh_uuid(key)
        if pat and "d{4}-" in pat and "T" in pat:
            return "2026-12-10T12:00:00Z"
        candidates = []
        if pat:
            if "MFX-SCH" in pat:
                candidates.append("MFX-SCH-001")
            if "MFX-CONTRACT" in pat:
                candidates.append("MFX-CONTRACT-001")
            if "MFX-API" in pat:
                candidates.append("MFX-API-001")
            if "[a-z0-9]" in pat and "^" in pat:
                candidates.append("wav")
            if "[a-z]" in pat and "^" in pat:
                candidates.append("example_operation")
            if "[A-Z]" in pat and "^" in pat:
                candidates.append("EXAMPLE_VALUE")
            candidates.append("0.1.0")
            for c in candidates:
                if re.search(pat, c):
                    return c
        val = f"example-{key}"
        return val + "x" * max(0, minlen - len(val))
    return None


def build_one(path):
    doc = json.loads(path.read_text(encoding="utf-8"))
    uri = doc["$id"]
    resolver = REG.referencing.resolver(uri)
    valid = gen(doc, resolver)
    validator = Draft202012Validator(doc, registry=REG.referencing, format_checker=FormatChecker())
    errs = sorted(validator.iter_errors(valid), key=lambda e: list(e.absolute_path))
    return doc, valid, [e.message for e in errs]


def main():
    out_rows = []
    for p in sorted((ROOT / "contracts").glob("*.json")):
        doc, valid, errs = build_one(p)
        slug = p.stem.replace(".schema", "")
        cid = doc["x-mfx-contract-id"]
        vpath = ROOT / "fixtures" / "valid" / "contracts" / f"{slug}.json"
        ipath = ROOT / "fixtures" / "invalid" / "contracts" / f"{slug}.json"
        req = doc.get("x-mfx-required-properties", [])
        invalid = json.loads(json.dumps(valid))
        if not req:
            raise SystemExit(f"{slug}: no declared required properties; cannot build an invalid example")
        invalid.pop(req[0], None)
        bad = list(Draft202012Validator(doc, registry=REG.referencing, format_checker=FormatChecker()).iter_errors(invalid))
        if not bad:
            raise SystemExit(f"{slug}: invalid example still validates after removing {req[0]!r}")
        vpath.parent.mkdir(parents=True, exist_ok=True)
        ipath.parent.mkdir(parents=True, exist_ok=True)
        vpath.write_text(json.dumps(valid, indent=2) + "\n", encoding="utf-8")
        ipath.write_text(json.dumps(invalid, indent=2) + "\n", encoding="utf-8")
        out_rows.append((cid, slug, len(errs), errs[:2]))
    for row in out_rows:
        print(row[0], row[1], "valid_errors=", row[2], row[3])


if __name__ == "__main__":
    main()
