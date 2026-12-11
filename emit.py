"""Emit authored documents into the package tree. Authoring aid; the emitted JSON is the deliverable."""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import schemas_common, schemas_families, schemas_contracts

ROOT = pathlib.Path(__file__).resolve().parents[2]

def dump(rel, doc):
    p = ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return rel

def main():
    written = []
    for rel, doc in schemas_common.common_documents().items():
        written.append(dump(rel, doc))
    for fn in schemas_families.ALL_FAMILIES:
        doc = fn()
        slug = doc["$id"].rsplit("/", 2)[-2]
        written.append(dump(f"schemas/{slug}.schema.json", doc))
    for rel, doc in schemas_contracts.build_contracts().items():
        written.append(dump(rel, doc))
    written.append(dump("migrations/migration-record.schema.json", schemas_contracts.migration_record_schema()))
    print(len(written), "documents written")
    for w in written: print(w)

if __name__ == "__main__":
    main()
