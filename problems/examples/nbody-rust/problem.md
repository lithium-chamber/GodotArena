# Three-body figure-8 (Rust) with live Godot visualization

## One-liner (verbatim)

> Simulate gravitating bodies in Rust and watch them move.

## Formal specification

Simulate the three-body **figure-8 choreography** (Chenciner–Montgomery) and visualize it live in Godot. This is a deliberately *harder-language* demonstration of the arena's backend freedom: the numerics are classical, the language is not optional.

### Physics (fixed — the grader checks these numbers)

- Units: G = 1, masses m₁ = m₂ = m₃ = 1. Motion is planar (z = 0 throughout).
- Initial conditions (8 significant decimals, use exactly these):
  - x₁ = (0.97000436, −0.24308753), x₂ = −x₁, x₃ = (0, 0)
  - v₁ = v₂ = (0.4662036850, 0.4323657300), v₃ = (−0.9324073700, −0.8647314600)
- Orbital period: T ≈ 6.32591398.
- Integrate from t = 0 to t ≥ 6.326 (at least one full period) with a fixed step dt ≤ 0.002. Any accurate scheme is acceptable (velocity-Verlet recommended); the grader judges accuracy, not method.

### Output contract (the bridge)

- Emit **at least 600 frames** over the run — the reference emits every 0.01 time units (633 frames over one period), and an interval above ~0.0105 cannot reach 600. The spacing bound below is an upper bound on gaps, not a target.
- Frame cadence: no gap between consecutive frames wider than 0.02 time units, **flushing after every line** (the Godot side polls the file; see `docs/bridge-patterns.md`):
  `{"t": <float>, "step": <int>, "bodies": [[x, y, z] × 3], "ke": <float>, "pe": <float>, "e": <float>}`
- Write the stream to **`stream.jsonl` in the attempt directory** (the entry script's `$PWD`) — the grader reads it there, not in `$ARENA_EVIDENCE_DIR` or `$ARENA_RUN_DIR`.
- After the last frame, append a sentinel `{"t": <end>, "event": "done"}` and exit.

### Visualization (required)

- A Godot 4.7 project at `viz/` (start from `scaffold/viz_starter/`): reads the stream, animates the three bodies with visible trails, shows time and total energy on screen, saves at least one screenshot to `$ARENA_EVIDENCE_DIR`, and quits by itself after the sentinel.
- The bridge design is yours (the JSONL file is the recommended default; your `run.sh` coordinates the two processes).

## Deliverables

- `build.sh`: `cargo build --release --offline` (stdlib only — no crates.io access exists during runs).
- `run.sh`: build-if-needed is fine, then run the solver and the Godot frontend together; both must terminate on their own.

## What counts as correct

The grader parses `stream.jsonl` (from the attempt directory) and the evidence and checks: ≥ 600 well-formed frames; **relative energy drift** max|e − e₀|/|e₀| < 1e-5; **periodic return** — at the frame closest to t = 6.32591398 every body is within 0.05 of its t = 0 position; **frame cadence** — no gap between consecutive frames wider than 0.02; ≥ 1 screenshot; clean exit. Score is the fraction of passed checks.

## Notes for attempts

- The run executes under `sandbox = "no-network"` (network namespace isolation) — another reason the build must be dependency-free.
- `cargo build --release --offline` with an empty `[dependencies]` needs no network; a first `cargo new` locally during development is fine.
