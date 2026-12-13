import argparse,json,sys
from pathlib import Path
from .engine import ValidationEngine

def main():
    ap=argparse.ArgumentParser(description="Read-only MFX-DJ schema bundle validator")
    ap.add_argument("bundle",help="JSON file containing {records:[...]}")
    ap.add_argument("--asset-root",help="Optional root directory for local asset integrity checks")
    ap.add_argument("--report",help="Write machine-readable JSON report to this path")
    ap.add_argument("--package-root",default=str(Path(__file__).resolve().parents[1]))
    args=ap.parse_args()
    try:
        bundle=json.loads(Path(args.bundle).read_text(encoding="utf-8"))
        report=ValidationEngine(args.package_root).validate(bundle,args.asset_root)
    except Exception as e:
        print(json.dumps({"overall_status":"FAILED_TO_RUN","error":str(e)},indent=2),file=sys.stderr); return 2
    out=json.dumps(report,indent=2,ensure_ascii=False)
    if args.report: Path(args.report).write_text(out+"\n",encoding="utf-8")
    print(out)
    return 1 if report["overall_status"]=="FAIL" else 0
if __name__=="__main__": raise SystemExit(main())
