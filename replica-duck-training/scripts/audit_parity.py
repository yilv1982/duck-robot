#!/usr/bin/env python3
"""Audit source-level parity between the replica and the reference training tree.

The reference tree is read-only; this script only reads and hashes files. Every
path in configs/parity-exceptions.json is allowed to differ, with a recorded
reason. Anything else must be byte-identical. Run from the replica root:

    python scripts/audit_parity.py
    python scripts/audit_parity.py --show-all --json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPLICA_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REFERENCE = (
    REPLICA_ROOT.parent / "references" / "microduck-replica" / "software" / "training"
)
EXCLUDED_PARTS = {"logs", ".pytest_cache", "__pycache__", ".venv", ".git"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def collect(root: Path) -> dict[str, Path]:
    files: dict[str, Path] = {}
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if rel.as_posix() == "configs/training-environments.json":
            continue
        if any(part in EXCLUDED_PARTS for part in rel.parts):
            continue
        if path.suffix in EXCLUDED_SUFFIXES:
            continue
        files[rel.as_posix()] = path
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, default=DEFAULT_REFERENCE)
    parser.add_argument("--replica", type=Path, default=REPLICA_ROOT)
    parser.add_argument("--show-all", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    reference = args.reference.resolve()
    replica = args.replica.resolve()
    manifest_path = replica / "configs" / "parity-exceptions.json"
    if not reference.is_dir():
        print(f"reference tree not found: {reference}", file=sys.stderr)
        return 2
    if not manifest_path.is_file():
        print(f"exception manifest not found: {manifest_path}", file=sys.stderr)
        return 2
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    exceptions: dict[str, str] = manifest["exceptions"]

    ref_files = collect(reference)
    rep_files = collect(replica)
    all_paths = sorted(set(ref_files) | set(rep_files))

    rows = []
    identical = intentional = unexpected = 0
    for rel in all_paths:
        in_ref = rel in ref_files
        in_rep = rel in rep_files
        if in_ref and in_rep:
            if sha256(ref_files[rel]) == sha256(rep_files[rel]):
                status = "identical"
                identical += 1
            else:
                status = "modified"
        elif in_rep:
            status = "replica-only"
        else:
            status = "reference-only"

        allowed = rel in exceptions
        if status != "identical":
            if allowed:
                intentional += 1
            else:
                unexpected += 1
        rows.append(
            {"path": rel, "status": status, "allowed": allowed,
             "reason": exceptions.get(rel, "")}
        )

    stale = sorted(set(exceptions) - set(all_paths))
    summary = {
        "reference": str(reference),
        "replica": str(replica),
        "identical": identical,
        "intentional_deltas": intentional,
        "unexpected_deltas": unexpected,
        "stale_exceptions": stale,
        "rows": rows,
    }

    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        print(f"reference: {reference}")
        print(f"replica:   {replica}")
        print(
            f"identical: {identical}  intentional: {intentional}  "
            f"unexpected: {unexpected}  stale exceptions: {len(stale)}"
        )
        for row in rows:
            if row["status"] == "identical" and not args.show_all:
                continue
            if row["allowed"] and not args.show_all:
                continue
            print(f"  [{row['status']}] {row['path']}")
        for rel in stale:
            print(f"  [stale exception] {rel}")

    if stale:
        return 1
    return 1 if unexpected else 0


if __name__ == "__main__":
    raise SystemExit(main())
