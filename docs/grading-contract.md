# The grading contract

The one fixed pipeline in an otherwise free arena. Everything about *how* a verdict is produced is the author's business; *where it is produced* is not.

## Invocation

After a run finishes (including timeouts and crashes), the harness executes:

```
bash <problem>/grader/grade.sh <attempt_dir> <run_dir>
```

- `cwd` = the run directory.
- `$ARENA_RUN_DIR`, `$ARENA_ATTEMPT_DIR`, `$ARENA_PROBLEM_DIR` are exported.
- Budget: 300 s wall clock; the grader is killed on expiry (verdict = error).
- Build-phase failures (`status = build_failed` in `run.json`) skip the grader
  entirely — there is nothing to grade; the CLI reports and exits non-zero.
- The script path is whatever `grader = "…"` declares in `problem.toml` (default `grader/grade.sh`).

## Semantics

| Exit code | Meaning |
|---|---|
| 0 | grading itself worked — the attempt may have passed **or** failed |
| non-zero | the grader broke; verdict is forced to `error` |

This separation matters: "the attempt's physics was wrong" (exit 0, status failed) must never be confusable with "my grader crashed" (exit 1, status error).

## `verdict.json`

Written into `<run_dir>` by the grader:

```json
{
  "status": "passed" | "failed" | "error",
  "score": 0.42,                      // or null when unquantifiable
  "checks": [
    {"name": "energy-drift", "status": "passed" | "failed" | "error", "detail": "max rel drift 5.9e-07"}
  ],
  "notes": "free text shown on the report board"
}
```

Normalization by the harness: unknown `status` → `error`; `score` clamped to [0, 1]; `checks` capped at 100 entries. Missing file → `error` with an explanatory note.

## What graders may rely on

- `run_dir/run.json` — status (`ok`/`timeout`/`build_failed`), `exit_code`, `duration_s`.
- `run_dir/run.log`, `build.log` — captured stdout/stderr of the attempt.
- `run_dir/evidence/` — screenshots and anything the attempt wrote to `$ARENA_EVIDENCE_DIR`.
- The attempt directory itself — emitted artifacts (e.g. `stream.jsonl`) live there.
- System `python3` ≥ 3.11 and everything else installed on the machine.

## Anti-gaming guidance

Graders are closed-book for attempt authors by convention (AGENTS.md rule 2) — but anyone cloning the repo can read them. For comparisons you intend to publicize: keep a private variant of the grader, parameterize inputs per-run (seeds, initial conditions, gap tables), or judge from artifacts the attempt cannot tailor to the checker (physical invariants, not exact trajectories). Determinism cuts both ways; prefer invariants.

## Minimal working grader

`problems/_template/grader/grade.sh` — a runnable baseline that checks run shape (entry script, log, evidence, clean exit). Copy it and replace the check list.
