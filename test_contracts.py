"""Interface contract checks: metadata completeness, and valid/invalid examples."""
import json
import pathlib

import pytest
from jsonschema import Draft202012Validator, FormatChecker

REQUIRED_META = ["x-mfx-contract-id", "x-mfx-contract-version", "x-mfx-steward", "x-mfx-description",
                 "x-mfx-required-properties", "x-mfx-optional-properties", "x-mfx-error-behavior",
                 "x-mfx-compatibility", "x-mfx-examples"]


def _contracts(root):
    return sorted((root / "contracts").glob("*.json"))


def test_eighteen_contracts(root):
    ids = sorted(json.loads(p.read_text())["x-mfx-contract-id"] for p in _contracts(root))
    assert ids == [f"MFX-CONTRACT-{i:03d}" for i in range(1, 19)]


@pytest.mark.parametrize("path", sorted((pathlib.Path(__file__).resolve().parents[1] / "contracts").glob("*.json")),
                         ids=lambda p: p.stem)
def test_contract_metadata_complete(path):
    doc = json.loads(path.read_text(encoding="utf-8"))
    for key in REQUIRED_META:
        assert key in doc, f"{path.name} lacks {key}"
    assert doc["x-mfx-contract-version"] == "0.1.0"
    assert doc["x-mfx-steward"], path.name
    assert doc["x-mfx-error-behavior"], path.name
    assert doc["x-mfx-compatibility"], path.name
    assert doc["x-mfx-steward"].startswith("MFX-") or doc["x-mfx-steward"].startswith("UNRESOLVED")


@pytest.mark.parametrize("path", sorted((pathlib.Path(__file__).resolve().parents[1] / "contracts").glob("*.json")),
                         ids=lambda p: p.stem)
def test_contract_examples_exist_and_are_classified(root, registry, path):
    doc = json.loads(path.read_text(encoding="utf-8"))
    ex = doc["x-mfx-examples"]
    valid_path, invalid_path = root / ex["valid"], root / ex["invalid"]
    assert valid_path.is_file(), ex["valid"]
    assert invalid_path.is_file(), ex["invalid"]
    assert "valid" in ex["valid"] and "invalid" in ex["invalid"]


@pytest.mark.parametrize("path", sorted((pathlib.Path(__file__).resolve().parents[1] / "contracts").glob("*.json")),
                         ids=lambda p: p.stem)
def test_valid_example_conforms(root, registry, path):
    doc = json.loads(path.read_text(encoding="utf-8"))
    instance = json.loads((root / doc["x-mfx-examples"]["valid"]).read_text(encoding="utf-8"))
    v = Draft202012Validator(doc, registry=registry.referencing, format_checker=FormatChecker())
    errors = [e.message for e in v.iter_errors(instance)]
    assert errors == []


@pytest.mark.parametrize("path", sorted((pathlib.Path(__file__).resolve().parents[1] / "contracts").glob("*.json")),
                         ids=lambda p: p.stem)
def test_invalid_example_is_rejected(root, registry, path):
    doc = json.loads(path.read_text(encoding="utf-8"))
    instance = json.loads((root / doc["x-mfx-examples"]["invalid"]).read_text(encoding="utf-8"))
    v = Draft202012Validator(doc, registry=registry.referencing, format_checker=FormatChecker())
    assert list(v.iter_errors(instance)), "invalid example was accepted"
