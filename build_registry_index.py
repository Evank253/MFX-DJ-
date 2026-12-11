"""Writes registry/registry.json: an index of every schema document in the package (path, $id, kind,
owner, record types, contract steward, SHA-256). Generated from the documents; not hand-maintained."""
import hashlib, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mfx.registry import SchemaRegistry  # noqa: E402

def main():
    reg = SchemaRegistry(ROOT)
    entries = []
    for rel, uri in sorted(reg.paths.items()):
        doc = reg.docs[uri]
        p = ROOT / rel
        e = {"path": rel, "$id": uri, "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
             "kind": rel.split("/")[0]}
        if "x-mfx-schema-id" in doc:
            e.update({"schema_id": doc["x-mfx-schema-id"], "schema_version": doc["x-mfx-schema-version"],
                      "owner": doc["x-mfx-owner"], "owner_status": doc["x-mfx-owner-status"],
                      "record_types": doc["x-mfx-record-types"]})
        if "x-mfx-contract-id" in doc:
            e.update({"contract_id": doc["x-mfx-contract-id"], "contract_version": doc["x-mfx-contract-version"],
                      "steward": doc["x-mfx-steward"]})
        entries.append(e)
    index = {
        "registry_id": "MFX-DJ-SCHEMA-002-registry",
        "package_version": "0.1.0",
        "schema_version": "0.1.0",
        "namespace": "https://schemas.mfx-dj.local/",
        "dialect": "https://json-schema.org/draft/2020-12/schema",
        "counts": {"documents": len(entries), "families": len(reg.family_by_schema_id),
                   "record_types": len(reg.family_by_record_type), "contracts": len(reg.contract_by_id)},
        "envelope_id": reg.envelope_uri,
        "documents": entries,
    }
    out = ROOT / "registry" / "registry.json"
    out.write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
    print("registry.json written:", index["counts"])

if __name__ == "__main__":
    main()
