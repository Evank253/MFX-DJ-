"""Runs every fixture bundle through the validator and checks it against its expected block.

The expected blocks are written from the specification before execution (tools/fixtures/build_negative.py).
"""
import pathlib

import pytest

from run_expectations import ROOT as PKG_ROOT, run_one  # noqa: E402

FOLDERS = ["valid", "invalid", "cross-reference", "authorization", "preservation", "reconstruction", "compatibility"]
FIXTURES = sorted(p for f in FOLDERS for p in (PKG_ROOT / "fixtures" / f).glob("*.json"))


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_fixture_matches_expectation(registry, path):
    result = run_one(path, registry)
    assert result["problems"] == [], result


def test_fixture_population_meets_minimum():
    counts = {f: len(list((PKG_ROOT / "fixtures" / f).glob("*.json"))) for f in FOLDERS}
    assert counts["valid"] >= 1
    assert counts["invalid"] >= 10
    assert counts["cross-reference"] >= 8
    assert counts["authorization"] >= 8
    assert counts["preservation"] >= 4
    assert counts["reconstruction"] >= 2
    assert counts["compatibility"] >= 4


def test_valid_reference_bundle_covers_all_record_types(registry):
    import json
    b = json.loads((PKG_ROOT / "fixtures/valid/dj-reference-bundle.json").read_text())
    types = {r["record_type"] for r in b["records"]}
    assert types == set(registry.family_by_record_type)


def test_negative_fixture_content_is_not_mutated_by_harness(registry):
    # The content root used by integrity tests must be unchanged after scenarios run.
    import hashlib
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (PKG_ROOT / "fixtures" / "content").rglob("*") if p.is_file()}
    for p in sorted((PKG_ROOT / "fixtures" / "preservation").glob("*.json")):
        run_one(p, registry)
    after = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (PKG_ROOT / "fixtures" / "content").rglob("*") if p.is_file()}
    assert before == after
