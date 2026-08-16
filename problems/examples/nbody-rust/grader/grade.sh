#!/usr/bin/env bash
# nbody-rust grader — numeric checks on the stream + evidence + clean exit.
# Contract: docs/grading-contract.md. Exit 0 = grading worked (any verdict).
# Malformed attempt output must grade as "failed", never crash this script.
set -euo pipefail
ATTEMPT="$1"
RUN="$2"

python3 - "$ATTEMPT" "$RUN" <<'PY'
import json
import pathlib
import sys

attempt, run = map(pathlib.Path, sys.argv[1:3])
checks = []

def check(name, ok, detail=""):
    checks.append({"name": name, "status": "passed" if ok else "failed", "detail": detail})

def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)

T_PERIOD = 6.32591398
TOL_DRIFT = 1e-5
TOL_RETURN = 0.05
MIN_FRAMES = 600

frames, malformed = [], 0
stream = attempt / "stream.jsonl"
if stream.is_file():
    for bline in stream.read_bytes().splitlines():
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
        if not isinstance(obj, dict):
            malformed += 1
            continue
        if obj.get("event") == "done":
            break
        bodies, t, e = obj.get("bodies"), obj.get("t"), obj.get("e")
        shape_ok = (
            isinstance(bodies, list) and len(bodies) == 3
            and all(isinstance(b, list) and len(b) == 3 and all(num(c) for c in b) for b in bodies)
            and num(t) and num(e)
        )
        if shape_ok:
            frames.append(obj)
        else:
            malformed += 1
check("stream-parses", stream.is_file() and len(frames) >= MIN_FRAMES,
      f"{len(frames)} frames, {malformed} malformed line(s)" if stream.is_file()
      else "stream.jsonl missing")

if frames:
    try:
        e0 = frames[0]["e"]
        drift = max(abs(f["e"] - e0) for f in frames) / max(abs(e0), 1e-12)
        check("energy-drift", drift < TOL_DRIFT,
              f"max rel drift {drift:.3e} (tol {TOL_DRIFT:.0e}, e0={e0:.6f})")
    except (TypeError, ValueError) as e:
        check("energy-drift", False, f"cannot compute drift: {e}")

    try:
        near = min(frames, key=lambda f: abs(f["t"] - T_PERIOD))
        dists = [max(abs(a - b) for a, b in zip(body, frames[0]["bodies"][k]))
                 for k, body in enumerate(near["bodies"])]
        worst = max(dists)
        check("periodic-return", worst < TOL_RETURN,
              f"t={near['t']:.4f}, worst return error {worst:.2e} (tol {TOL_RETURN})")
    except (TypeError, ValueError) as e:
        check("periodic-return", False, f"cannot compute return error: {e}")

    try:
        worst_gap = max(b["t"] - a["t"] for a, b in zip(frames, frames[1:]))
        check("frame-cadence", worst_gap <= 0.02 + 1e-9,
              f"max gap between consecutive frames {worst_gap:.4f} (spec bound 0.02)")
    except (TypeError, ValueError) as e:
        check("frame-cadence", False, f"cannot compute frame gaps: {e}")
else:
    check("energy-drift", False, "no frames to check")
    check("periodic-return", False, "no frames to check")
    check("frame-cadence", False, "no frames to check")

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
    "notes": "reference grader: figure-8 numerics + evidence",
}, indent=2) + "\n")
PY
