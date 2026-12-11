"""Offline schema registry.

Loads every schema document from the package tree (common/, schemas/, contracts/,
migrations/). References are resolved only against these local documents; no network
retrieval is performed (fail closed, real-time isolation). All lookups are derived
from the loaded documents: nothing is hardcoded.
"""
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

SUBDIRS = ("common", "schemas", "contracts", "migrations")
ENVELOPE_SLUG = "record-envelope"


class RegistryError(Exception):
    pass


class SchemaRegistry:
    def __init__(self, root):
        self.root = Path(root)
        self.docs = {}              # $id -> document
        self.paths = {}             # relative path -> $id
        self.family_by_schema_id = {}   # MFX-SCH-xxx -> $id
        self.family_by_record_type = {} # record_type -> $id
        self.contract_by_id = {}        # MFX-CONTRACT-xxx -> $id
        self._load()
        resources = [(uri, Resource.from_contents(doc, default_specification=DRAFT202012))
                     for uri, doc in self.docs.items()]
        self.referencing = Registry(retrieve=self._retrieve).with_resources(resources)
        self._validators = {}
        self.envelope_uri = self._find_envelope_uri()

    def _load(self):
        for sub in SUBDIRS:
            base = self.root / sub
            if not base.is_dir():
                continue
            for p in sorted(base.glob("*.json")):
                doc = json.loads(p.read_text(encoding="utf-8"))
                uri = doc.get("$id")
                if not uri:
                    raise RegistryError(f"{p} has no $id")
                if uri in self.docs:
                    raise RegistryError(f"duplicate $id {uri}")
                self.docs[uri] = doc
                self.paths[p.relative_to(self.root).as_posix()] = uri
                if sub == "schemas":
                    self.family_by_schema_id[doc["x-mfx-schema-id"]] = uri
                    for rt in doc.get("x-mfx-record-types", []):
                        if rt in self.family_by_record_type:
                            raise RegistryError(f"record type {rt} claimed by two families")
                        self.family_by_record_type[rt] = uri
                if sub == "contracts":
                    self.contract_by_id[doc["x-mfx-contract-id"]] = uri

    def _find_envelope_uri(self):
        hits = [u for u in self.docs if u.endswith(f"/common/{ENVELOPE_SLUG}/0.1.0")]
        if len(hits) != 1:
            raise RegistryError("record envelope document not found exactly once")
        return hits[0]

    def _retrieve(self, uri):
        if uri in self.docs:
            return Resource.from_contents(self.docs[uri], default_specification=DRAFT202012)
        raise LookupError(f"reference not available in offline local registry: {uri}")

    def validator(self, uri):
        if uri not in self._validators:
            self._validators[uri] = Draft202012Validator(
                self.docs[uri], registry=self.referencing, format_checker=FormatChecker())
        return self._validators[uri]

    def family_for_record(self, record):
        rt = record.get("record_type") if isinstance(record, dict) else None
        return self.family_by_record_type.get(rt)

    # Compatibility-layer helpers --------------------------------------------------
    def known_properties_for_record_type(self, record_type):
        """Top-level property names a record of this type may legally carry.

        Union of: the envelope properties, the family document's own properties, and the
        properties declared by any allOf branch whose `if` constrains record_type to this type.
        Returns None when the record type is not registered.
        """
        uri = self.family_by_record_type.get(record_type)
        if uri is None:
            return None
        names = set(self.docs[self.envelope_uri].get("properties", {}))
        fam = self.docs[uri]
        names.update(fam.get("properties", {}))
        for branch in fam.get("allOf", []):
            cond = branch.get("if", {})
            rt_const = (cond.get("properties", {}).get("record_type", {}) or {}).get("const")
            if rt_const == record_type:
                then = branch.get("then", {})
                ref = then.get("$ref", "")
                if ref.startswith("#/$defs/"):
                    then = fam["$defs"][ref.rsplit("/", 1)[-1]]
                names.update(then.get("properties", {}))
        return names

    def known_record_types(self):
        return set(self.family_by_record_type)
