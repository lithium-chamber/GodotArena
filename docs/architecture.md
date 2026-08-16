# Architecture

Why the arena is shaped the way it is. Decisions below were validated by investigation (referenced) and by running the shipped examples end-to-end on the reference machine (CPU-only openEuler 24.03).

## The four artifacts

```
Problem ──▶ Attempt ──▶ Run ──▶ Board
(human)     (agent)    (harness)  (report)
```

The arena fixes only the seams between artifacts — the manifest schema, the entry-script contract, the grading contract, the verdict schema, and the evidence layout. Everything inside a problem or an attempt is free-form. This is the difference between an arena and a benchmark: the arena is a *place with rules of engagement*, not a question bank.

## Stack decisions

**Harness: Python 3.11, zero dependencies.** Runs directly on system python3 — no conda, venv, or pip — because the two usual dependencies were designed out: manifests are TOML (stdlib `tomllib`), verdicts JSON (stdlib), and the report is stdlib-formatted HTML. The hardest primitive — wall-clock budgets with whole-process-tree teardown — lives in one well-commented module, `harness/arena/proc.py` (`Popen(start_new_session=True)`, then `os.killpg(SIGKILL)` plus a `/proc` ancestry sweep that also reaps `setsid()` escapees), so future agents copy it rather than reinvent it. (Investigation summary: Python won over Go/Rust/Node/Bash on setup friction, dependency stability, and how well LLM agents maintain it; Go is the documented fallback if single-binary portability ever outweighs that.)

**Frontend: Godot 4.7 + `gl_compatibility`/opengl3.** Chosen over three.js-in-browser, Bevy, raylib, Unity: only Godot had its headless CPU-only capture path verified on the target machine (xvfb + Mesa llvmpipe → PNG), it is MIT-licensed and redistributable as a single pinned binary, and its capability span (2D draw API, 3D, Control-based GUI, animation) covers game remakes and scientific visualization alike. The known weakness — agents emitting Godot 3 syntax — is mitigated structurally: a pinned "Godot 4.7 ONLY" rule in `AGENTS.md`, a vendored runnable starter (`problems/_template/scaffold/viz_starter/`) with the renderer preset and capture helper already wired, and the official migration guide linked from every prompt surface.

**Backends: any language, by contract.** The harness only ever executes `run.sh` — language freedom falls out of the entry-script indirection. The recommended bridge to Godot (append-only JSONL/CSV with per-frame flush, see `docs/bridge-patterns.md`) was selected because it is the only channel that works identically in Rust, C, C++, Go, JS, Julia, Fortran, and Python. Pipes and localhost sockets are documented alternatives with their pitfalls, not defaults.

**Sandboxing: `unshare` namespaces, optional.** `sandbox = "no-network"` wraps the run in a network namespace (no Docker dependency). It is deliberately modest: process-tree isolation and budgets come from the runner; stronger isolation is a future track (below).

## Hard-won details encoded in the code

- `--headless --import --quit` before any windowed/headless Godot run — resources must be imported once or nothing loads (both example `run.sh`s do this).
- Screenshot capture happens in `_process()` (after draw), flagged from `_physics_process()` — capturing from the physics tick yields the previous frame.
- Runs are identified `<timestamp>-<problem>-<attempt>`; evidence goes to `run_dir/evidence/` via `$ARENA_EVIDENCE_DIR`; everything the report needs is inside `runs/`, so the whole tree is shareable.
- Verdict normalization (unknown status → error, score clamping) keeps the report renderable no matter what a grader emits.

## Future tracks (deliberately out of scope for v0.1)

- **three.js/HTML secondary track** — strongest LLM-authoring and URL-sharing story; would slot in as another `frontend.*` manifest family with a Playwright/SwiftShader capture path. The manifest schema was left open for exactly this.
- Docker sandbox profile, agent-API adapters (arena-driven model runs), video evidence (Godot `--write-movie`), Bradley–Terry/Elo statistics on `votes.csv`, CI.

## Provenance

The stack investigations (harness language, visualization engine, bridge universality + Rust offline-build feasibility) were commissioned as parallel research tasks in August 2026; their conclusions are summarized above with sources in the project conversation record. The deployment model (zero-dependency python3) was adopted to serve the clone-and-use goal over the initially considered conda-based one.
