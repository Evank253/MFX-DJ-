"""Registry loading: discovered (not hardcoded) lookups, duplicate detection, fail-closed retrieval."""
import json
import pathlib
import shutil

import pytest
from referencing.exceptions import NoSuchResource  # noqa: F401  (documents the exception family)

from mfx.registry import SchemaRegistry, RegistryError


def test_envelope_discovered_not_hardcoded(registry):
    assert registry.envelope_uri.endswith("/common/record-envelope/0.1.0")


def test_known_properties_come_from_documents(registry):
    names = registry.known_properties_for_record_type("PROJECT")
    assert "project_name" in names and "record_type" in names and "id" in names
    assert "bpm" not in names


def test_unknown_record_type_has_no_properties(registry):
    assert registry.known_properties_for_record_type("NOT_A_TYPE") is None


def test_remote_retrieval_is_refused(registry):
    with pytest.raises(LookupError):
        registry._retrieve("https://example.invalid/evil/0.1.0")


def test_duplicate_ids_rejected(tmp_path, root):
    for sub in ("common", "schemas", "contracts", "migrations"):
        shutil.copytree(root / sub, tmp_path / sub)
    src = next((tmp_path / "common").glob("*.json"))
    shutil.copy(src, tmp_path / "common" / "copy-of-first.json")
    with pytest.raises(RegistryError):
        SchemaRegistry(tmp_path)


def test_registry_index_matches_documents(registry, root):
    import hashlib
    index = json.loads((root / "registry" / "registry.json").read_text(encoding="utf-8"))
    assert index["counts"] == {"documents": 44, "families": 18, "record_types": 24, "contracts": 18}
    listed = {e["$id"]: e for e in index["documents"]}
    assert set(listed) == set(registry.docs)
    for e in index["documents"]:
        assert hashlib.sha256((root / e["path"]).read_bytes()).hexdigest() == e["sha256"], e["path"]
