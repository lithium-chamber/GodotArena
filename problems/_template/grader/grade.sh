#!/usr/bin/env bash
# Baseline grader — EDIT ME. Contract: docs/grading-contract.md
#   invoked as: grade.sh <attempt_dir> <run_dir>   (cwd = run dir)
#   exit 0  = grading itself worked (the attempt may still have failed)
#   write   = <run_dir>/verdict.json
# This stub checks only the shape of the run; replace the checks with real ones.
set -euo pipefail
ATTEMPT="$1"
RUN="$2"
# The entry path must match backend.entry in this problem's problem.toml.
MANIFEST="$(cd "$(dirname "$0")/.." && pwd)/problem.toml"
ENTRY="$(python3 -c '
import pathlib, sys, tomllib
d = tomllib.loads(pathlib.Path(sys.argv[1]).read_text())
print(d.get("backend", {}).get("entry", "run.sh"))' "$MANIFEST" 2>/dev/null || echo run.sh)"

python3 - "$ATTEMPT" "$RUN" "$ENTRY" <<'PY'
import json
import pathlib
import sys

attempt, run = map(pathlib.Path, sys.argv[1:3])
entry = attempt / sys.argv[3]
checks = []

def check(name: str, ok: bool, detail: str = "") -> None:
    checks.append({"name": name, "status": "passed" if ok else "failed", "detail": detail})

check("entry-script", entry.is_file(), str(entry))
check("run-log", (run / "run.log").is_file(), "run.log captured by the harness")
ev = sorted((run / "evidence").glob("*.png"))
check("evidence", bool(ev), f"{len(ev)} png(s) in evidence/")
# TODO: real checks here — numeric tolerances, parsed artifacts, replay outcomes, ...

status = "passed" if all(c["status"] == "passed" for c in checks) else "failed"
(run / "verdict.json").write_text(json.dumps({
    "status": status,
    "score": None,
    "checks": checks,
    "notes": "baseline template grader — replace with real checks",
}, indent=2) + "\n")
PY
