"""The traceability map must cover all 54 MFX-SCH-TST criteria and cite only tests that exist."""
import json
import re

STATUSES = {"COVERED", "COVERED_BY_FIXTURE", "PARTIAL", "NOT_IMPLEMENTED"}


def _map(root):
    return json.loads((root / "tests" / "traceability.json").read_text(encoding="utf-8"))


def test_all_54_criteria_present(root):
    ids = [c["test_id"] for c in _map(root)["criteria"]]
    assert ids == [f"MFX-SCH-TST-{i:03d}" for i in range(1, 55)]


def test_statuses_are_from_vocabulary(root):
    for c in _map(root)["criteria"]:
        assert c["status"] in STATUSES, c["test_id"]


def test_not_implemented_or_partial_have_notes(root):
    for c in _map(root)["criteria"]:
        if c["status"] in ("PARTIAL", "NOT_IMPLEMENTED"):
            assert c["notes"], c["test_id"]


def test_cited_tests_exist(root):
    for c in _map(root)["criteria"]:
        for ev in c["evidence"]:
            file_part, _, name = ev.partition("::")
            name = re.sub(r"\[.*$", "", name)
            src = (root / file_part).read_text(encoding="utf-8")
            assert f"def {name}(" in src, f"{c['test_id']} cites missing test {ev}"


def test_cited_fixtures_exist(root):
    for c in _map(root)["criteria"]:
        for ev in c["evidence"]:
            m = re.search(r"\[((valid|invalid|cross-reference|authorization|preservation|reconstruction|compatibility)/[^\]]+)\]", ev)
            if m:
                assert (root / "fixtures" / (m.group(1) + ".json")).is_file(), ev
