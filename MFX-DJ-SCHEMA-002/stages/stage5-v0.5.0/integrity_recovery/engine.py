from __future__ import annotations
import hashlib, json, os, shutil, tempfile, time, uuid
from pathlib import Path
from typing import Any

EDITABLE_ROLES = {
    "original_audio", "stems", "midi", "beat_pad", "vocal", "effects_automation",
    "arrangement", "ai_production", "plugin_dependencies", "project_history"
}
TERMINAL = {"COMPLETE", "PARTIAL", "BLOCKED", "FAILED", "QUARANTINED"}

def _canonical(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def _atomic_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(_canonical(data)); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, path)
        try:
            dfd = os.open(path.parent, os.O_DIRECTORY); os.fsync(dfd); os.close(dfd)
        except (AttributeError, OSError):
            pass
    except Exception:
        try: os.unlink(tmp)
        except OSError: pass
        raise

def _load_manifest(root: Path, manifest_name: str = "project-manifest.json") -> dict:
    p = root / manifest_name
    if not p.is_file(): raise FileNotFoundError(f"Project manifest missing: {manifest_name}")
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("artifacts"), list):
        raise ValueError("Manifest must be an object containing an artifacts array")
    return data

def verify_project(root: str | Path, manifest_name: str = "project-manifest.json") -> dict:
    """Read-only project audit. Does not alter source assets or records."""
    root = Path(root).resolve()
    report = {"report_type":"MFX-DJ-PROJECT-INTEGRITY", "status":"COMPLETE", "project_id":None,
              "checked_at_utc":time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
              "artifact_results":[], "dependency_errors":[], "duplicate_content_groups":[],
              "missing_editable_roles":[], "summary":{}}
    try: manifest = _load_manifest(root, manifest_name)
    except FileNotFoundError as e:
        report.update(status="BLOCKED", error=str(e)); return report
    except Exception as e:
        report.update(status="QUARANTINED", error=f"Invalid manifest: {e}"); return report
    report["project_id"] = manifest.get("project_id")
    artifacts = manifest["artifacts"]
    ids = [a.get("artifact_id") for a in artifacts if isinstance(a, dict)]
    duplicate_ids = sorted({x for x in ids if ids.count(x) > 1})
    if duplicate_ids:
        report["dependency_errors"].append({"type":"DUPLICATE_ARTIFACT_ID", "artifact_ids":duplicate_ids})
    known = set(ids)
    content_hashes: dict[str,list[str]] = {}
    present_roles = set()
    for a in artifacts:
        if not isinstance(a, dict):
            report["artifact_results"].append({"status":"QUARANTINED", "error":"Artifact entry is not an object"}); continue
        aid, rel = a.get("artifact_id"), a.get("path")
        result = {"artifact_id":aid, "path":rel, "status":"NOT_CHECKED"}
        if not isinstance(rel, str) or not rel or Path(rel).is_absolute() or ".." in Path(rel).parts:
            result.update(status="QUARANTINED", error="Unsafe or invalid artifact path")
        else:
            p = (root / rel).resolve()
            if root not in p.parents:
                result.update(status="QUARANTINED", error="Artifact path escapes project root")
            elif not p.is_file():
                result.update(status="MISSING", error="Artifact file is missing")
            else:
                try:
                    actual_size, actual_hash = p.stat().st_size, sha256_file(p)
                    result["actual_size_bytes"] = actual_size
                    result["actual_sha256"] = actual_hash
                    if a.get("size_bytes") is not None and a["size_bytes"] != actual_size:
                        result.update(status="MISMATCH", error="Declared size does not match")
                    elif a.get("sha256") and a["sha256"].lower() != actual_hash:
                        result.update(status="MISMATCH", error="SHA-256 does not match")
                    elif not a.get("sha256"):
                        result.update(status="NOT_CHECKED", warning="No expected SHA-256 supplied")
                    else:
                        result["status"] = "VERIFIED"
                        content_hashes.setdefault(actual_hash, []).append(str(aid))
                        if a.get("editable_role") in EDITABLE_ROLES: present_roles.add(a["editable_role"])
                except OSError as e:
                    result.update(status="UNREADABLE", error=str(e))
        report["artifact_results"].append(result)
        for dep in a.get("depends_on", []) if isinstance(a.get("depends_on", []), list) else []:
            if dep not in known:
                report["dependency_errors"].append({"type":"UNRESOLVED_DEPENDENCY", "artifact_id":aid, "depends_on":dep})
    report["duplicate_content_groups"] = [{"sha256":h,"artifact_ids":v} for h,v in content_hashes.items() if len(v)>1]
    required_roles = set(manifest.get("required_editable_roles", sorted(EDITABLE_ROLES)))
    report["missing_editable_roles"] = sorted(required_roles - present_roles)
    states = [x["status"] for x in report["artifact_results"]]
    bad = {"MISSING","MISMATCH","UNREADABLE","QUARANTINED"}
    if "QUARANTINED" in states or any(x.get("type")=="DUPLICATE_ARTIFACT_ID" for x in report["dependency_errors"]):
        report["status"] = "QUARANTINED"
    elif any(s in bad for s in states): report["status"] = "PARTIAL"
    elif report["dependency_errors"] or report["missing_editable_roles"] or any(s=="NOT_CHECKED" for s in states): report["status"] = "PARTIAL"
    elif not artifacts: report["status"] = "BLOCKED"
    report["summary"] = {"artifact_count":len(artifacts), "verified":states.count("VERIFIED"),
                         "missing":states.count("MISSING"), "mismatched":states.count("MISMATCH"),
                         "unreadable":states.count("UNREADABLE"), "quarantined":states.count("QUARANTINED"),
                         "duplicate_content_groups":len(report["duplicate_content_groups"]),
                         "dependency_errors":len(report["dependency_errors"]),
                         "missing_editable_roles":len(report["missing_editable_roles"])}
    return report

def create_checkpoint(project_root: str | Path, checkpoint_root: str | Path, checkpoint_id: str | None = None) -> dict:
    src, dest_root = Path(project_root).resolve(), Path(checkpoint_root).resolve()
    checkpoint_id = checkpoint_id or f"ckpt-{int(time.time())}-{uuid.uuid4().hex[:8]}"
    dest = dest_root / checkpoint_id
    if dest.exists(): return {"status":"BLOCKED", "reason":"Checkpoint destination already exists", "checkpoint_id":checkpoint_id}
    audit = verify_project(src)
    if audit["status"] in {"QUARANTINED", "BLOCKED"}:
        return {"status":"BLOCKED", "reason":"Source project is not eligible for checkpoint", "integrity_status":audit["status"]}
    dest_root.mkdir(parents=True, exist_ok=True)
    tmp = dest_root / f".{checkpoint_id}.staging"
    if tmp.exists(): return {"status":"BLOCKED", "reason":"Staging destination already exists"}
    try:
        shutil.copytree(src, tmp)
        copied_audit = verify_project(tmp)
        if copied_audit["status"] != audit["status"]:
            raise RuntimeError("Checkpoint verification status differs from source")
        meta = {"checkpoint_id":checkpoint_id,"project_id":audit.get("project_id"),"created_at_utc":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
                "source_integrity_status":audit["status"],"source_summary":audit["summary"],"checkpoint_integrity_status":copied_audit["status"]}
        _atomic_json(tmp / "checkpoint-record.json", meta)
        os.replace(tmp, dest)
        return {"status":audit["status"], **meta, "checkpoint_path":str(dest)}
    except Exception as e:
        if tmp.exists(): shutil.rmtree(tmp, ignore_errors=True)
        return {"status":"FAILED", "checkpoint_id":checkpoint_id, "error":str(e)}

def recover_checkpoint(checkpoint_path: str | Path, destination: str | Path) -> dict:
    src, dest = Path(checkpoint_path).resolve(), Path(destination).resolve()
    if not src.is_dir(): return {"status":"BLOCKED", "reason":"Checkpoint does not exist"}
    if dest.exists(): return {"status":"BLOCKED", "reason":"Recovery destination already exists; refusing overwrite"}
    audit = verify_project(src)
    if audit["status"] != "COMPLETE":
        return {"status":"QUARANTINED" if audit["status"]=="QUARANTINED" else "BLOCKED", "reason":"Checkpoint integrity or editable structure is incomplete", "integrity_report":audit}
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.parent / f".{dest.name}.{uuid.uuid4().hex}.recovering"
    try:
        shutil.copytree(src, tmp)
        restored = verify_project(tmp)
        if restored["status"] != "COMPLETE": raise RuntimeError("Recovered project did not pass complete integrity/editability verification")
        os.replace(tmp, dest)
        return {"status":"COMPLETE", "recovery_path":str(dest), "integrity_report":restored}
    except Exception as e:
        if tmp.exists(): shutil.rmtree(tmp, ignore_errors=True)
        return {"status":"FAILED", "error":str(e)}

def transactional_save(project_root: str | Path, updates: dict[str, bytes], transaction_id: str | None = None) -> dict:
    """Copy-on-write save into a new sibling directory; never mutates source."""
    src = Path(project_root).resolve(); transaction_id = transaction_id or f"txn-{uuid.uuid4().hex}"
    dest = src.parent / f"{src.name}.saved-{transaction_id}"
    if dest.exists(): return {"status":"BLOCKED", "reason":"Transaction destination exists"}
    if not isinstance(updates, dict) or any(Path(k).is_absolute() or ".." in Path(k).parts for k in updates):
        return {"status":"BLOCKED", "reason":"Unsafe update path"}
    tmp = src.parent / f".{dest.name}.staging"
    try:
        shutil.copytree(src, tmp)
        for rel, content in updates.items():
            p = (tmp / rel).resolve()
            if tmp not in p.parents: raise ValueError("Update path escapes staging directory")
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open("xb" if not p.exists() else "wb") as f:
                f.write(content); f.flush(); os.fsync(f.fileno())
        journal = {"transaction_id":transaction_id,"source":str(src),"destination":str(dest),"status":"PREPARED","created_at_utc":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),"updates":sorted(updates)}
        _atomic_json(tmp / "transaction-journal.json", journal)
        os.replace(tmp, dest)
        journal["status"]="COMMITTED"; _atomic_json(dest / "transaction-journal.json", journal)
        return {"status":"COMPLETE", "transaction_id":transaction_id,"saved_project":str(dest),"journal":journal}
    except Exception as e:
        if tmp.exists(): shutil.rmtree(tmp, ignore_errors=True)
        return {"status":"FAILED", "transaction_id":transaction_id,"error":str(e),"source_preserved":src.exists()}

def audit_device_transfer(project_root: str | Path, destination_device_id: str, transfer_record: dict | None = None) -> dict:
    audit = verify_project(project_root)
    if audit["status"] != "COMPLETE":
        return {"status":"BLOCKED", "reason":"Project integrity/editability must be COMPLETE before device transfer", "integrity_report":audit}
    if not destination_device_id:
        return {"status":"BLOCKED", "reason":"Destination device identity is required"}
    record = transfer_record or {}
    return {"status":"COMPLETE", "project_id":audit["project_id"], "destination_device_id":destination_device_id,
            "transfer_id":record.get("transfer_id",f"xfer-{uuid.uuid4().hex}"), "integrity_summary":audit["summary"],
            "note":"This validates the local transfer declaration only; it does not connect to or verify a remote device."}

def classify_interrupted_job(job: dict) -> dict:
    if not isinstance(job, dict): return {"status":"QUARANTINED", "reason":"Invalid job record"}
    if job.get("status") not in {"RUNNING","INTERRUPTED","FAILED"}: return {"status":"NOT_APPLICABLE", "reason":"Job is not marked interrupted"}
    if job.get("checkpoint_id") and job.get("checkpoint_verified") is True:
        return {"status":"PARTIAL", "resume_available":True,"checkpoint_id":job["checkpoint_id"],"reason":"Resume candidate exists; render/save completion has not been verified"}
    return {"status":"BLOCKED", "resume_available":False,"reason":"No verified recovery checkpoint"}
