"""Five-layer validation orchestrator.

Layers (MFX-DJ-SCHEMA-001 section 27):
  1 structural     JSON Schema Draft 2020-12 against the family schema (+ envelope)
  2 semantic       cross-field rules (timestamps, timing, ids, sets) in semantic.py
  3 integrity      SHA-256 verification (only when a content root is supplied)
  4 authorization  decision checks (APPROVED, unexpired, unrevoked, scoped)
  5 compatibility  schema version, migration need, unknown fields

Layers 2-5 can run standalone. Reference resolution (layer 2 cross-references and
the bundle-level checks) runs only in bundle mode and reports NOT_CHECKED otherwise.
A record's overall outcome is the most severe applicable layer outcome. NOT_CHECKED is
never reported as VALID.
"""
import datetime as _dt
import traceback

from . import crossref, integrity, authorization, compatibility, reconstruction
from .outcomes import (VALID, VALID_WITH_WARNINGS, INVALID, INCOMPATIBLE, REQUIRES_MIGRATION,
                       BLOCKED, NOT_CHECKED, NOT_APPLICABLE, aggregate)
from .semantic import finding, semantic_findings
from .crossref import BundleIndex

LAYERS = ("structural", "semantic", "integrity", "authorization", "compatibility", "cross_reference")


def _levels_to_status(findings):
    if any(f["level"] == "ERROR" for f in findings):
        return INVALID
    if any(f["level"] == "WARNING" for f in findings):
        return VALID_WITH_WARNINGS
    return VALID


class Validator:
    def __init__(self, registry, migrations=None, content_root=None):
        self.registry = registry
        self.migrations = migrations
        self.content_root = content_root

    # ---- single-record layers -------------------------------------------------
    def _structural(self, rec):
        rt = rec.get("record_type")
        uri = self.registry.family_by_record_type.get(rt)
        if uri is None:
            return INVALID, [finding("ERROR", "UNKNOWN_RECORD_TYPE", "/record_type", f"record type {rt!r} is not registered")]
        errs = sorted(self.registry.validator(uri).iter_errors(rec), key=lambda e: list(e.absolute_path))
        out = []
        for e in errs:
            path = "/" + "/".join(str(p) for p in e.absolute_path)
            out.append(finding("ERROR", "SCHEMA_VIOLATION", path, e.message[:300]))
        return (INVALID if out else VALID), out

    def _run(self, name, fn):
        try:
            return fn()
        except Exception as exc:  # validator fault, not a record fault: never report as VALID
            return NOT_CHECKED, [finding("ERROR", "ENGINE_ERROR", "/", f"{name} layer failed internally: {exc.__class__.__name__}")]

    def validate_record(self, rec, bundle=None, now=None, bundle_mode=False):
        """Validate one record. bundle is a BundleIndex (required for cross-reference)."""
        now = now or _dt.datetime.now(_dt.timezone.utc)
        rt = rec.get("record_type")
        layers = {}

        s_status, s_f = self._run("structural", lambda: self._structural(rec))
        layers["structural"] = {"status": s_status, "findings": s_f}

        def sem():
            f = semantic_findings(rec, rt, now=now)
            return _levels_to_status(f), f
        m_status, m_f = self._run("semantic", sem)
        layers["semantic"] = {"status": m_status, "findings": m_f}

        def integ():
            if "content_hash" not in rec and "storage_reference" not in rec:
                return NOT_APPLICABLE, []
            st, f, details = integrity.check(rec, bundle, self.content_root)
            return st, f
        i_status, i_f = self._run("integrity", integ)
        layers["integrity"] = {"status": i_status, "findings": i_f}

        def auth():
            idx = bundle or BundleIndex([rec])
            st, f, _ = authorization.check(rec, idx, now)
            if st == NOT_APPLICABLE:
                return NOT_APPLICABLE, f
            return st, f
        a_status, a_f = self._run("authorization", auth)
        layers["authorization"] = {"status": a_status, "findings": a_f}

        def compat():
            st, f, _unknown = compatibility.check_record(rec, self.registry, self.migrations)
            return st, f
        c_status, c_f = self._run("compatibility", compat)
        layers["compatibility"] = {"status": c_status, "findings": c_f}

        if bundle is None:
            layers["cross_reference"] = {"status": NOT_CHECKED,
                                         "findings": [finding("WARNING", "NOT_CHECKED_STANDALONE", "/",
                                                              "relationships were not checked; validate in a bundle")]}
        else:
            def xref():
                f = crossref.check_record(rec, bundle)
                if rec.get("record_type") and not f:
                    return VALID, []
                return _levels_to_status(f), f
            x_status, x_f = self._run("cross_reference", xref)
            layers["cross_reference"] = {"status": x_status, "findings": x_f}

        # Aggregation. Structural INVALID dominates; the rest combine by severity.
        overall = aggregate([layers[k]["status"] for k in LAYERS])
        if layers["structural"]["status"] == INVALID:
            overall = INVALID
        # A layer reporting NOT_CHECKED is reported as such; overall cannot be VALID while any applicable layer is NOT_CHECKED.
        return {"record_id": rec.get("id"), "record_type": rt, "overall": overall, "layers": layers}

    def local_outcome(self, rec, now=None):
        """Outcome over the record-local layers only (structural, semantic, integrity, authorization,
        compatibility). The cross-reference layer is excluded, so the result says nothing about
        relationships. Used for standalone migration acceptance; the caller must re-validate in a
        bundle before treating relationships as checked."""
        full = self.validate_record(rec, bundle=None, now=now)
        local = [full["layers"][k]["status"] for k in LAYERS if k != "cross_reference"]
        return aggregate(local)

    # ---- bundle ----------------------------------------------------------------
    def validate_bundle(self, records, authorizations=None, now=None):
        """Validate a set of records together. authorizations: list of decision records or None (not supplied)."""
        idx = BundleIndex(records, authorizations)
        results = []
        for r in records:
            results.append(self.validate_record(r, bundle=idx, now=now, bundle_mode=True))
        dup = crossref.check_bundle_duplicates(idx)
        overall_list = [x["overall"] for x in results]
        all_findings = []
        for x in results:
            for name in LAYERS:
                all_findings.extend(x["layers"][name]["findings"])
        integrity_states = []
        for r in records:
            if "content_hash" in r or "storage_reference" in r:
                st, _, _ = integrity.compute_state(r, idx, self.content_root)
                integrity_states.append(st)
        xref_findings = [f for x in results for f in x["layers"]["cross_reference"]["findings"]]
        dep_codes = {"BROKEN_REFERENCE", "REFERENCE_TYPE_MISMATCH"}
        integ_codes = {"HASH_MISMATCH", "CONTENT_MISSING", "CONTENT_UNREADABLE", "PATH_ESCAPE",
                       "DECLARED_INTEGRITY_CONTRADICTED"}
        record_results = []
        for x in results:
            errs = [f for name in LAYERS for f in x["layers"][name]["findings"] if f["level"] == "ERROR"]
            reference_only = bool(errs) and all(f["code"] in dep_codes for f in errs)
            integrity_only = bool(errs) and all(f["code"] in integ_codes for f in errs)
            record_results.append({"overall": x["overall"], "reference_only": reference_only,
                                   "integrity_only": integrity_only})
        recon = reconstruction.assess(records, xref_findings, integrity_states, record_results,
                                      bundle_level_errors=len(dup))
        bundle_overall = aggregate(overall_list + ([INVALID] if dup else []))
        return {"bundle_overall": bundle_overall, "records": results, "duplicate_findings": dup,
                "reconstruction": recon}
