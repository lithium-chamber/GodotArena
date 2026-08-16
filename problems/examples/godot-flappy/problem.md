# Flappy-Bird-like in Godot

## One-liner (verbatim)

> Make a playable Flappy Bird.

## Formal specification

Build a Flappy-Bird-style game as a **Godot 4.7** project at `game/`, runnable with the compatibility renderer (`--rendering-method gl_compatibility --rendering-driver opengl3`) inside a virtual display. The visual style is entirely up to you; the *behavior* is specified.

1. **Determinism.** All motion integrates in `_physics_process` with fixed constants. No wall-clock time, no randomness (or a fixed, documented seed). Two runs of the same mode must produce identical event streams.
2. **Human mode.** Launched plain, the game is playable: one input (space / click / tap) flaps; passing a pipe scores; any collision ends the run.
3. **Demo mode (graded).** Launched with user args `-- --demo`, the game plays itself with a bot of your design (deterministic), writes an event stream, captures screenshots, and exits by itself.

### Demo-mode contract (the part your grader reads)

- Events are appended to **`$ARENA_EVIDENCE_DIR/events.jsonl`**, one JSON object per line, flushed after every line:
  - `{"t": <int physics tick>, "event": "flap"}`
  - `{"t": <int>, "event": "score", "value": <zero-based pipe index>}`
  - `{"t": <int>, "event": "hit"}` — first collision only
- The demo must clear **at least 3 pipes** before the (exactly one) `hit`, then quit within a few seconds — never rely on the harness time budget to end your run.
- At least **one screenshot PNG** in `$ARENA_EVIDENCE_DIR` (the arena's starter ships a capture helper; see `scaffold/viz_starter/`).

## Deliverables

- `run.sh`: import (`--headless --import --quit`) then launch the game in demo mode via the pinned binary `$ARENA_GODOT`.
- `game/`: the Godot project.

## What counts as correct

The grader parses `events.jsonl` and the evidence directory and checks: the file exists and parses; at least one flap; at least 3 cleared pipes with strictly increasing pipe indices; exactly one `hit`, occurring after the last score; at least one screenshot; clean exit. Score is the fraction of passed checks.

## Notes for attempts

- `$ARENA_GODOT` holds the absolute path of the pinned Godot 4.7.1 binary; your run happens inside a 1280x720 virtual display.
- Read `docs/bridge-patterns.md` only if you want streaming patterns; this problem needs none.
