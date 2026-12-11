"""Independent SHA-256 manifest verifier.

Uses only the Python standard library and does not import the validator. It checks that:
  1. every entry in manifests/SHA256SUMS exists and its SHA-256 matches;
  2. every file in the package (except the excluded paths) is listed in the manifest.
Exit status 0 only when both checks pass.
"""
import hashlib
import os
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parents[1])
MANIFEST = ROOT / "manifests" / "SHA256SUMS"
# The manifest cannot list itself, and the verification log is written after the manifest.
EXCLUDED = {"manifests/SHA256SUMS", "reports/manifest-verification.txt"}
EXCLUDED_DIRS = {"__pycache__", ".pytest_cache"}


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    listed = {}
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, _, rel = line.partition("  ")
        listed[rel] = digest
    failures = []
    for rel, digest in sorted(listed.items()):
        p = ROOT / rel
        if not p.is_file():
            failures.append(f"MISSING  {rel}")
        elif sha256(p) != digest:
            failures.append(f"MISMATCH {rel}")
    on_disk = set()
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDED_DIRS]
        for f in filenames:
            rel = pathlib.Path(dirpath, f).relative_to(ROOT).as_posix()
            if rel.endswith(".pyc") or rel in EXCLUDED:
                continue
            on_disk.add(rel)
    for rel in sorted(on_disk - set(listed)):
        failures.append(f"UNLISTED {rel}")
    print(f"manifest entries: {len(listed)}")
    print(f"files on disk (excluding {sorted(EXCLUDED)}): {len(on_disk)}")
    for f in failures:
        print(f)
    result = "PASS" if not failures else "FAIL"
    print(f"RESULT: {result} ({len(listed)} verified, {len(failures)} failures)")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
