#!/usr/bin/env bash
# godot-flappy grader — parses the demo-mode event stream and evidence dir.
# Contract: docs/grading-contract.md. Exit 0 = grading worked (any verdict).
# Malformed attempt output must grade as "failed", never crash this script.
set -euo pipefail
ATTEMPT="$1"
RUN="$2"

python3 - "$ATTEMPT" "$RUN" <<'PY'
import json
import pathlib
import sys

run = pathlib.Path(sys.argv[2])
checks = []

def check(name, ok, detail=""):
    checks.append({"name": name, "status": "passed" if ok else "failed", "detail": detail})

events, malformed = [], 0
events_file = run / "evidence" / "events.jsonl"
if events_file.is_file():
    for bline in events_file.read_bytes().splitlines():
        try:
            # decode + parse inside one guard: non-UTF-8 bytes count as one
            # malformed line, never a crash (UnicodeDecodeError is a ValueError)
            line = bline.decode("utf-8").strip()
            if not line:
                continue
            obj = json.loads(line)
        except ValueError:
            malformed += 1
            continue
        if not isinstance(obj, dict) or not isinstance(obj.get("t"), int) or isinstance(obj.get("t"), bool):
            malformed += 1
            continue
        ev = obj.get("event")
        if ev == "score":
            v = obj.get("value")
            if isinstance(v, int) and not isinstance(v, bool) and v >= 0:
                events.append({"t": obj["t"], "event": ev, "value": obj["value"]})
            else:
                malformed += 1
        elif ev in ("flap", "hit"):
            events.append({"t": obj["t"], "event": ev})
        else:
            malformed += 1
check("events-file", events_file.is_file() and bool(events),
      f"{len(events)} events, {malformed} malformed line(s)" if events_file.is_file()
      else "events.jsonl missing")

flaps = [e for e in events if e["event"] == "flap"]
scores = [e for e in events if e["event"] == "score"]
hits = [e for e in events if e["event"] == "hit"]

check("demo-flew", len(flaps) >= 1, f"{len(flaps)} flaps")
indices = [e["value"] for e in scores]
increasing = indices == sorted(set(indices)) and (not indices or indices[0] == 0)
check("cleared-pipes", len(scores) >= 3 and increasing,
      f"cleared {len(scores)} pipes, indices={indices[:8]}{'...' if len(indices) > 8 else ''}")

# >= (not >): the reference legitimately emits "score" and "hit" on the same
# physics tick, so a hit exactly at the last score's tick is not a violation.
one_clean_hit = (len(hits) == 1
                 and (not scores or hits[0]["t"] >= scores[-1]["t"]))
check("single-collision", one_clean_hit, f"{len(hits)} hit event(s)")

pngs = [p for p in (run / "evidence").glob("*.png") if p.stat().st_size > 2048] \
    if (run / "evidence").is_dir() else []
check("evidence", len(pngs) >= 1, f"{len(pngs)} screenshot(s)")

try:
    run_rec = json.loads((run / "run.json").read_text()) if (run / "run.json").is_file() else {}
    clean = run_rec.get("status") == "ok" and run_rec.get("exit_code") == 0
    detail = f"status={run_rec.get('status')} exit={run_rec.get('exit_code')}"
except ValueError as e:
    clean, detail = False, f"unreadable run.json: {e}"
check("clean-exit", clean, detail)

passed = sum(1 for c in checks if c["status"] == "passed")
status = "passed" if passed == len(checks) else "failed"
(run / "verdict.json").write_text(json.dumps({
    "status": status,
    "score": round(passed / len(checks), 2),
    "checks": checks,
    "notes": "reference grader: demo-event-stream checks",
}, indent=2) + "\n")
PY
