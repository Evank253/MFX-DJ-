import argparse, json
from .engine import verify_project, create_checkpoint, recover_checkpoint

def main():
    p=argparse.ArgumentParser(description="MFX-DJ Stage 5 read-only integrity and recovery tools")
    sub=p.add_subparsers(dest="cmd",required=True)
    v=sub.add_parser("verify"); v.add_argument("project")
    c=sub.add_parser("checkpoint"); c.add_argument("project"); c.add_argument("checkpoint_root")
    r=sub.add_parser("recover"); r.add_argument("checkpoint"); r.add_argument("destination")
    a=p.parse_args()
    if a.cmd=="verify": out=verify_project(a.project)
    elif a.cmd=="checkpoint": out=create_checkpoint(a.project,a.checkpoint_root)
    else: out=recover_checkpoint(a.checkpoint,a.destination)
    print(json.dumps(out,indent=2,sort_keys=True))
    raise SystemExit(0 if out.get("status") in {"COMPLETE","PARTIAL","NOT_APPLICABLE"} else 2)
if __name__=="__main__": main()
