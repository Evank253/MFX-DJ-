from __future__ import annotations
import hashlib, json, uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

LAYERS = ("STRUCTURAL", "SEMANTIC", "CROSS_RECORD", "AUDIO_TIMELINE", "PRESERVATION_INTEGRITY", "AUTHORIZATION")
SCHEMA_ID_TO_PATH = {f"MFX-SCH-{i:03d}": p for i, p in enumerate([
    "project.schema.json","ownership.schema.json","asset.schema.json","audio.schema.json","deck.schema.json","mixer.schema.json","music-analysis.schema.json","timeline.schema.json","midi.schema.json","beat-pad.schema.json","instrument.schema.json","vocal.schema.json","ai-operation.schema.json","effects.schema.json","plugin.schema.json","render.schema.json","preservation.schema.json","synchronization.schema.json"],1)}

class ValidationEngine:
    def __init__(self, root: str | Path):
        self.root=Path(root).resolve()
        self.registry_doc=json.loads((self.root/"registry/registry.json").read_text())
        resources=[]
        for p in (self.root/"common").glob("*.schema.json"):
            obj=json.loads(p.read_text())
            if "$id" in obj: resources.append((obj["$id"],Resource.from_contents(obj)))
        self.registry=Registry().with_resources(resources)
        self.schemas={}
        for sid, rel in SCHEMA_ID_TO_PATH.items():
            p=self.root/"schemas"/rel
            self.schemas[sid]=(p,json.loads(p.read_text()))
        self.validators={sid:Draft202012Validator(schema,registry=self.registry,format_checker=FormatChecker()) for sid,(_,schema) in self.schemas.items()}

    def validate(self, bundle: dict[str,Any], asset_root: str|Path|None=None) -> dict[str,Any]:
        records=bundle.get("records",[])
        issues=[]
        counts={k:{"status":"NOT_CHECKED","errors":0,"warnings":0} for k in LAYERS}
        def add(layer, severity, code, path, message):
            issues.append({"layer":layer,"severity":severity,"code":code,"path":path,"message":message})
            counts[layer]["errors" if severity=="ERROR" else "warnings"]+=1
        if not isinstance(records,list):
            add("STRUCTURAL","ERROR","RECORDS_NOT_ARRAY","/records","records must be an array")
            records=[]
        # Structural validation
        counts["STRUCTURAL"]["status"]="PASS"
        ids={}; typed={}
        for i,rec in enumerate(records):
            ptr=f"/records/{i}"
            if not isinstance(rec,dict):
                add("STRUCTURAL","ERROR","RECORD_NOT_OBJECT",ptr,"Each record must be a JSON object"); continue
            sid=rec.get("schema_id")
            if sid not in self.validators:
                add("STRUCTURAL","ERROR","UNKNOWN_SCHEMA_ID",ptr+"/schema_id",f"Unknown or absent schema_id: {sid!r}"); continue
            for err in sorted(self.validators[sid].iter_errors(rec),key=lambda e:list(e.path)):
                ep=ptr+"/"+"/".join(map(str,err.absolute_path))
                add("STRUCTURAL","ERROR","SCHEMA_VALIDATION",ep,err.message)
            rid=rec.get("id")
            if rid:
                if rid in ids: add("STRUCTURAL","ERROR","DUPLICATE_RECORD_ID",ptr+"/id",f"Record id duplicates record index {ids[rid]}")
                else: ids[rid]=i
            typed.setdefault(sid,[]).append(rec)
        if counts["STRUCTURAL"]["errors"]: counts["STRUCTURAL"]["status"]="FAIL"

        # Semantic validation
        counts["SEMANTIC"]["status"]="PASS"
        for i,r in enumerate(records):
            if not isinstance(r,dict): continue
            p=f"/records/{i}"
            def bad(code,field,msg): add("SEMANTIC","ERROR",code,p+"/"+field,msg)
            if r.get("created_at") and r.get("updated_at") and r["updated_at"] < r["created_at"]: bad("TIMESTAMP_ORDER","updated_at","updated_at precedes created_at")
            rt=r.get("record_type")
            if rt=="TIMELINE":
                for ti,t in enumerate(r.get("tracks",[])):
                    for ei,e in enumerate(t.get("events",[])):
                        if isinstance(e,dict) and isinstance(e.get("start_tick"),int) and isinstance(e.get("end_tick"),int) and e["end_tick"]<=e["start_tick"]:
                            bad("TIMELINE_EVENT_RANGE",f"tracks/{ti}/events/{ei}/end_tick","end_tick must be greater than start_tick")
            if rt=="BEAT_PAD":
                indexes=[x.get("pad_index") for x in r.get("pads",[]) if isinstance(x,dict)]
                if len(indexes)==16 and set(indexes)!=set(range(1,17)): bad("PAD_INDEX_SET","pads","4x4 pad layout must contain each pad_index 1..16 exactly once")
            if rt=="AI_OPERATION" and r.get("execution_status") in {"EXECUTED","COMPLETED","SUCCEEDED"}:
                if not r.get("authorization_id"): bad("AI_EXECUTION_WITHOUT_AUTH","authorization_id","Executed AI operation requires an authorization reference")
                if not r.get("executed_actions"): bad("AI_EXECUTION_WITHOUT_ACTIONS","executed_actions","Executed operation must identify executed actions")
            if rt=="VOCAL":
                vm=r.get("voice_model")
                if isinstance(vm,dict):
                    if vm.get("status") not in {"ACTIVE","AUTHORIZED"}: bad("VOICE_MODEL_NOT_ACTIVE","voice_model/status","Voice model must be active/authorized for use")
                    if not vm.get("consent_record_id") or not vm.get("authorized_scopes"): bad("VOICE_CONSENT_INCOMPLETE","voice_model","Voice model requires a consent record and explicit authorized scopes")
            if rt=="RENDER_JOB" and r.get("status")=="COMPLETED" and not r.get("output_asset_id"):
                bad("RENDER_COMPLETED_WITHOUT_OUTPUT","output_asset_id","Completed render must reference a registered output asset")
            if rt=="SYNCHRONIZATION" and r.get("sync_status")=="COMPLETED" and r.get("conflicts") and any(c.get("resolution")=="UNRESOLVED" for c in r["conflicts"]):
                bad("SYNC_UNRESOLVED_CONFLICT","conflicts","Completed synchronization cannot retain unresolved conflicts")
        if counts["SEMANTIC"]["errors"]: counts["SEMANTIC"]["status"]="FAIL"

        # Cross-record relationship checks. Project/asset references are checked only where a corresponding family record is present.
        counts["CROSS_RECORD"]["status"]="PASS"
        by_family={sid:rs for sid,rs in typed.items()}
        project_ids={r.get("project_id") for r in by_family.get("MFX-SCH-001",[]) if r.get("project_id")}
        asset_ids={r.get("asset_id") for r in by_family.get("MFX-SCH-003",[]) if r.get("asset_id")}
        revision_ids={r.get("revision_id") for r in records if isinstance(r,dict) and r.get("revision_id")}
        has_projects="MFX-SCH-001" in by_family; has_assets="MFX-SCH-003" in by_family
        for i,r in enumerate(records):
            if not isinstance(r,dict): continue
            p=f"/records/{i}"
            if has_projects and r.get("record_type")!="PROJECT" and r.get("project_id") and r["project_id"] not in project_ids:
                add("CROSS_RECORD","ERROR","PROJECT_REFERENCE_UNRESOLVED",p+"/project_id","Referenced project_id is absent from this validation bundle")
            if has_assets:
                refs=[]
                for key in ("asset_id","source_asset_id","sample_asset_id","output_asset_id"):
                    if r.get(key): refs.append((key,r[key]))
                refs.extend(("source_asset_ids",x) for x in r.get("source_asset_ids",[]) if isinstance(x,str))
                refs.extend(("source_references",x) for x in r.get("source_references",[]) if isinstance(x,str))
                for field,val in refs:
                    if val not in asset_ids and r.get("record_type")!="ASSET": add("CROSS_RECORD","ERROR","ASSET_REFERENCE_UNRESOLVED",p+"/"+field,f"Referenced asset {val!r} is absent from this validation bundle")
            if r.get("source_revision_id") and revision_ids and r["source_revision_id"] not in revision_ids:
                add("CROSS_RECORD","ERROR","REVISION_REFERENCE_UNRESOLVED",p+"/source_revision_id","Referenced source revision is absent from this validation bundle")
        if counts["CROSS_RECORD"]["errors"]: counts["CROSS_RECORD"]["status"]="FAIL"

        # Audio/timeline: explicit sample clock and musical tick domains remain separate.
        counts["AUDIO_TIMELINE"]["status"]="PASS"
        for i,r in enumerate(records):
            if not isinstance(r,dict): continue
            p=f"/records/{i}"
            if r.get("record_type")=="AUDIO" and r.get("audio_record_kind")=="CLOCK_POSITION":
                if not isinstance(r.get("sample_position"),int) or r["sample_position"]<0:
                    add("AUDIO_TIMELINE","ERROR","INVALID_SAMPLE_POSITION",p+"/sample_position","Audio clock position requires a non-negative integer sample_position")
                if not r.get("audio_clock_id"): add("AUDIO_TIMELINE","ERROR","MISSING_AUDIO_CLOCK_ID",p+"/audio_clock_id","Clock-position record requires audio_clock_id")
            if r.get("record_type")=="TIMELINE":
                if r.get("timebase") in {"PPQ","TICKS","MUSICAL_TICKS"} and (not isinstance(r.get("ticks_per_quarter_note"),int) or r.get("ticks_per_quarter_note",0)<=0):
                    add("AUDIO_TIMELINE","ERROR","INVALID_PPQ",p+"/ticks_per_quarter_note","Tick-based timeline requires positive integer PPQ")
                for ti,t in enumerate(r.get("tracks",[])):
                    for ei,e in enumerate(t.get("events",[])):
                        if isinstance(e,dict) and ("start_sample" in e or "end_sample" in e):
                            if not isinstance(e.get("start_sample"),int) or not isinstance(e.get("end_sample"),int) or e["start_sample"]<0 or e["end_sample"]<=e["start_sample"]:
                                add("AUDIO_TIMELINE","ERROR","INVALID_SAMPLE_RANGE",f"{p}/tracks/{ti}/events/{ei}","Sample-domain event requires non-negative integer start_sample < end_sample")
        if counts["AUDIO_TIMELINE"]["errors"]: counts["AUDIO_TIMELINE"]["status"]="FAIL"

        # Integrity: verify local asset bytes only when asset_root is supplied and references resolve inside it.
        counts["PRESERVATION_INTEGRITY"]["status"]="NOT_CHECKED"
        integrity_results=[]
        if asset_root is not None:
            base=Path(asset_root).resolve(); counts["PRESERVATION_INTEGRITY"]["status"]="PASS"
            for i,r in enumerate(records):
                if not isinstance(r,dict) or r.get("record_type")!="ASSET": continue
                ref=r.get("storage_reference")
                if not isinstance(ref,str) or not ref:
                    integrity_results.append({"record_index":i,"status":"MISSING","reason":"storage_reference absent"}); continue
                path=(base/ref).resolve()
                try: path.relative_to(base)
                except ValueError:
                    integrity_results.append({"record_index":i,"status":"UNREADABLE","reason":"path escapes asset_root"}); continue
                if not path.is_file():
                    integrity_results.append({"record_index":i,"status":"MISSING","path":ref}); continue
                try:
                    h=hashlib.sha256(); size=0
                    with path.open("rb") as f:
                        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk); size+=len(chunk)
                    expected=r.get("content_hash",{}).get("value") if isinstance(r.get("content_hash"),dict) else r.get("content_hash")
                    declared_size=r.get("size_bytes")
                    status="VERIFIED" if expected==h.hexdigest() and declared_size==size else "MISMATCH"
                    integrity_results.append({"record_index":i,"status":status,"sha256":h.hexdigest(),"size_bytes":size})
                    if status!="VERIFIED": add("PRESERVATION_INTEGRITY","ERROR","ASSET_INTEGRITY_MISMATCH",f"/records/{i}","Computed SHA-256 or byte size does not match asset declaration")
                except OSError as e:
                    integrity_results.append({"record_index":i,"status":"UNREADABLE","reason":str(e)})
            if counts["PRESERVATION_INTEGRITY"]["errors"]: counts["PRESERVATION_INTEGRITY"]["status"]="FAIL"

        # Authorization: validate evidence references, never claim an external identity provider was queried.
        counts["AUTHORIZATION"]["status"]="PASS"
        decisions={d.get("id"):d for d in bundle.get("authorization_decisions",[]) if isinstance(d,dict) and d.get("id")}
        for i,r in enumerate(records):
            if not isinstance(r,dict): continue
            p=f"/records/{i}"
            if r.get("record_type")=="AI_OPERATION" and r.get("execution_status") in {"EXECUTED","COMPLETED","SUCCEEDED"}:
                aid=r.get("authorization_id"); dec=decisions.get(aid)
                if not dec: add("AUTHORIZATION","ERROR","AUTHORIZATION_EVIDENCE_MISSING",p+"/authorization_id","No matching authorization_decision supplied; external authorization is not verified")
                elif dec.get("decision") not in {"ALLOW","APPROVED","AUTHORIZED"}: add("AUTHORIZATION","ERROR","AUTHORIZATION_NOT_GRANTED",p+"/authorization_id","Authorization decision is not an affirmative grant")
            if r.get("record_type")=="VOCAL" and isinstance(r.get("voice_model"),dict):
                vm=r["voice_model"]
                if vm.get("status") not in {"ACTIVE","AUTHORIZED"} or not vm.get("consent_record_id") or not vm.get("authorized_scopes"):
                    add("AUTHORIZATION","ERROR","VOICE_AUTHORIZATION_INSUFFICIENT",p+"/voice_model","Voice model consent/status/scope evidence is incomplete")
        if counts["AUTHORIZATION"]["errors"]: counts["AUTHORIZATION"]["status"]="FAIL"

        overall="FAIL" if any(v["status"]=="FAIL" for v in counts.values()) else ("PASS_WITH_UNCHECKED" if any(v["status"]=="NOT_CHECKED" for v in counts.values()) else "PASS")
        return {"report_id":str(uuid.uuid4()),"generated_at":datetime.now(timezone.utc).isoformat(),"package":"MFX-DJ-SCHEMA-002","package_version":"0.2.0-stage2","schema_registry_version":self.registry_doc.get("registry_version"),"overall_status":overall,"layers":counts,"record_count":len(records),"issue_count":len(issues),"issues":issues,"integrity_results":integrity_results,"limitations":["Authorization checks validate supplied evidence only; no external identity provider or consent repository is queried.","Cross-record reference checks can only resolve records included in this bundle.","Integrity checks are NOT_CHECKED unless an explicit local asset_root is supplied.","Validation is read-only and does not alter source records or assets."]}
