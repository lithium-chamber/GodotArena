# <Problem title>

## One-liner (verbatim)

> TODO: the original informal prompt, exactly as it was given.

## Formal specification

TODO: resolve the one-liner's ambiguities into a testable spec. Be explicit about:

- inputs / initial conditions (including determinism: fixed seeds, fixed data files),
- the required behavior, step by step,
- performance expectations, if any,
- what the attempt may and may not use (`backend.notes` in `problem.toml`, e.g. stdlib-only, no network).

## Deliverables

- `run.sh` (or the entry declared in `problem.toml`) that builds (if needed) and runs everything.
- (If `[frontend.godot] required = true`) a Godot 4.7 project at the declared path, runnable headless-in-a-window via the compatibility renderer, saving visual evidence to `$ARENA_EVIDENCE_DIR`.
- (Recommended) per-frame streaming with a flush after every line if you expect a live bridge — see `docs/bridge-patterns.md`.

## What counts as correct

TODO: describe the checks your grader applies and the tolerances (numeric, timing, structural). If some dimension is deliberately judged by humans looking at evidence, say so.

## Notes for attempts

- Environment variables available at run time: `$ARENA_GODOT`, `$ARENA_EVIDENCE_DIR`, `$ARENA_RUN_DIR`.
- The run happens under a wall-clock budget (`limits.run_s`); overrun = killed tree, status `timeout`.
