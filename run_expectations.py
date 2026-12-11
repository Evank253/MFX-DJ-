"""Runs every fixture bundle through the validator and compares with its expected block.

Scenario handling: 'tamper' and 'remove' are applied to a temporary copy of the content root.
The committed fixtures/content tree is never modified.
"""
import json, pathlib, shutil, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from mfx.registry import SchemaRegistry  # noqa: E402
from mfx.validator import Validator  # noqa: E402


def apply_scenario(scenario, tmp):
    if not scenario:
        return
    for rel, how in scenario.get("tamper", {}).items():
        p = tmp / rel
        data = bytearray(p.read_bytes())
        if how == "flip-last-byte":
            data[-1] ^= 0xFF
        p.write_bytes(bytes(data))
    for rel in scenario.get("remove", []):
        (tmp / rel).unlink()


def run_one(path, registry):
    b = json.loads(path.read_text(encoding="utf-8"))
    exp = b.get("expected", {})
    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td) / "content"
        shutil.copytree(ROOT / "fixtures" / "content", tmp)
        apply_scenario(b.get("scenario"), tmp)
        v = Validator(registry, content_root=tmp)
        auths = b.get("authorizations")
        out = v.validate_bundle(b["records"], authorizations=auths)
    codes = {f["code"] for x in out["records"] for ln in x["layers"].values() for f in ln["findings"]}
    codes |= {f["code"] for f in out["duplicate_findings"]}
    problems = []
    if exp.get("bundle_overall") and out["bundle_overall"] != exp["bundle_overall"]:
        problems.append(f"bundle_overall {out['bundle_overall']} != expected {exp['bundle_overall']}")
    for c in exp.get("must_include", []):
        if c not in codes:
            problems.append(f"missing finding {c}")
    if exp.get("reconstruction") and out["reconstruction"]["outcome"] != exp["reconstruction"]:
        problems.append(f"reconstruction {out['reconstruction']['outcome']} != expected {exp['reconstruction']}")
    if exp.get("record_id"):
        rec = next(x for x in out["records"] if x["record_id"] == exp["record_id"])
        if rec["overall"] == "VALID":
            problems.append("target record reported VALID")
    return {"fixture": str(path.relative_to(ROOT)), "bundle_overall": out["bundle_overall"],
            "reconstruction": out["reconstruction"]["outcome"], "codes": sorted(codes),
            "expected": exp, "problems": problems, "passed": not problems}


def main():
    reg = SchemaRegistry(ROOT)
    results = []
    for folder in ("valid", "invalid", "cross-reference", "authorization", "preservation",
                   "reconstruction", "compatibility"):
        for p in sorted((ROOT / "fixtures" / folder).glob("*.json")):
            results.append(run_one(p, reg))
    n_ok = sum(r["passed"] for r in results)
    print(f"{n_ok}/{len(results)} fixtures matched expectations")
    for r in results:
        flag = "PASS" if r["passed"] else "MISMATCH"
        print(f"{flag:9} {r['fixture']}: bundle={r['bundle_overall']} recon={r['reconstruction']}", "; ".join(r["problems"]))
    return results


if __name__ == "__main__":
    main()
