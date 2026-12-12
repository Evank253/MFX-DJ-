import hashlib, json, tempfile, unittest
from pathlib import Path
from integrity_recovery.engine import verify_project, create_checkpoint, recover_checkpoint, transactional_save, audit_device_transfer, classify_interrupted_job

ROLES=["original_audio","stems","midi","beat_pad","vocal","effects_automation","arrangement","ai_production","plugin_dependencies","project_history"]

def make_project(root: Path):
    root.mkdir(parents=True,exist_ok=True); artifacts=[]
    for i,role in enumerate(ROLES):
        rel=f"assets/{role}.dat"; p=root/rel; p.parent.mkdir(parents=True,exist_ok=True); data=f"payload-{role}".encode(); p.write_bytes(data)
        artifacts.append({"artifact_id":f"a{i}","path":rel,"sha256":hashlib.sha256(data).hexdigest(),"size_bytes":len(data),"editable_role":role,"depends_on":[]})
    (root/"project.json").write_text(json.dumps({"project_id":"test-project","revision":1,"editable":True}))
    artifacts.append({"artifact_id":"project-record","path":"project.json","sha256":hashlib.sha256((root/"project.json").read_bytes()).hexdigest(),"size_bytes":(root/"project.json").stat().st_size,"editable_role":"project_history","depends_on":["a0"]})
    manifest={"project_id":"test-project","schema_version":"0.4.0","required_editable_roles":ROLES,"artifacts":artifacts}
    (root/"project-manifest.json").write_text(json.dumps(manifest))
    return root

class Stage5Tests(unittest.TestCase):
    def test_01_whole_project_integrity_complete(self):
        with tempfile.TemporaryDirectory() as td:
            p=make_project(Path(td)/"p"); self.assertEqual(verify_project(p)["status"],"COMPLETE")
    def test_02_missing_asset_partial(self):
        with tempfile.TemporaryDirectory() as td:
            p=make_project(Path(td)/"p"); (p/"assets/stems.dat").unlink(); self.assertEqual(verify_project(p)["status"],"PARTIAL")
    def test_03_corrupt_asset_partial(self):
        with tempfile.TemporaryDirectory() as td:
            p=make_project(Path(td)/"p"); (p/"assets/midi.dat").write_bytes(b"corrupt"); self.assertEqual(verify_project(p)["status"],"PARTIAL")
    def test_04_unresolved_dependency_partial(self):
        with tempfile.TemporaryDirectory() as td:
            p=make_project(Path(td)/"p"); m=json.loads((p/"project-manifest.json").read_text()); m["artifacts"][0]["depends_on"]=["absent"]; (p/"project-manifest.json").write_text(json.dumps(m)); self.assertEqual(verify_project(p)["status"],"PARTIAL")
    def test_05_editability_missing_role_partial(self):
        with tempfile.TemporaryDirectory() as td:
            p=make_project(Path(td)/"p"); m=json.loads((p/"project-manifest.json").read_text()); m["artifacts"]=[a for a in m["artifacts"] if a.get("editable_role")!="midi"]; (p/"project-manifest.json").write_text(json.dumps(m)); self.assertEqual(verify_project(p)["status"],"PARTIAL")
    def test_06_duplicate_ids_quarantined(self):
        with tempfile.TemporaryDirectory() as td:
            p=make_project(Path(td)/"p"); m=json.loads((p/"project-manifest.json").read_text()); m["artifacts"].append(dict(m["artifacts"][0])); (p/"project-manifest.json").write_text(json.dumps(m)); self.assertEqual(verify_project(p)["status"],"QUARANTINED")
    def test_07_checkpoint_and_recover_editable(self):
        with tempfile.TemporaryDirectory() as td:
            p=make_project(Path(td)/"p"); c=create_checkpoint(p,Path(td)/"checkpoints"); self.assertEqual(c["status"],"COMPLETE"); r=recover_checkpoint(c["checkpoint_path"],Path(td)/"restored"); self.assertEqual(r["status"],"COMPLETE"); self.assertEqual(verify_project(Path(td)/"restored")["status"],"COMPLETE")
    def test_08_recovery_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            p=make_project(Path(td)/"p"); c=create_checkpoint(p,Path(td)/"c"); dest=Path(td)/"dest"; dest.mkdir(); self.assertEqual(recover_checkpoint(c["checkpoint_path"],dest)["status"],"BLOCKED")
    def test_09_partial_checkpoint_is_never_promoted_to_complete(self):
        with tempfile.TemporaryDirectory() as td:
            p=make_project(Path(td)/"p"); (p/"assets/original_audio.dat").write_bytes(b"bad"); self.assertEqual(create_checkpoint(p,Path(td)/"c")["status"],"PARTIAL")
    def test_10_transactional_save_preserves_source(self):
        with tempfile.TemporaryDirectory() as td:
            p=make_project(Path(td)/"p"); before=(p/"project.json").read_bytes(); out=transactional_save(p,{"notes.txt":b"hello"},"t1"); self.assertEqual(out["status"],"COMPLETE"); self.assertEqual((p/"project.json").read_bytes(),before); self.assertTrue((Path(out["saved_project"])/"notes.txt").exists())
    def test_11_transaction_refuses_existing_destination(self):
        with tempfile.TemporaryDirectory() as td:
            p=make_project(Path(td)/"p"); (Path(td)/"p.saved-t2").mkdir(); self.assertEqual(transactional_save(p,{"x":b"x"},"t2")["status"],"BLOCKED")
    def test_12_device_transfer_requires_complete_editable_project(self):
        with tempfile.TemporaryDirectory() as td:
            p=make_project(Path(td)/"p"); self.assertEqual(audit_device_transfer(p,"device-2")["status"],"COMPLETE"); self.assertEqual(audit_device_transfer(p,"")["status"],"BLOCKED")
    def test_13_interrupted_render_resume_candidate_not_complete(self):
        r=classify_interrupted_job({"status":"INTERRUPTED","checkpoint_id":"c1","checkpoint_verified":True}); self.assertEqual(r["status"],"PARTIAL"); self.assertTrue(r["resume_available"])
    def test_14_interrupted_job_without_checkpoint_blocked(self):
        self.assertEqual(classify_interrupted_job({"status":"INTERRUPTED"})["status"],"BLOCKED")
    def test_15_invalid_manifest_quarantined(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td); (p/"project-manifest.json").write_text("[]"); self.assertEqual(verify_project(p)["status"],"QUARANTINED")

if __name__=="__main__": unittest.main()
