# AGENTS.md — operating manual for AI agents in godotArena

You may be asked to act in one of three roles. Identify your role, follow that section exactly, and obey the global rules.

## Global rules (always apply)

1. **Never modify**: `harness/` (arena core), any `grader/` directory, any `reference/` directory, or `tools/`. If a task seems to require it, stop and report instead.
2. **Graders and reference solutions are closed-book** unless the problem's `problem.md` explicitly says otherwise. Do not read files under the problem's `grader/` or `reference/` directories while authoring an attempt.
3. **Godot 4.7 ONLY.** All Godot code you write must target Godot 4.7 / GDScript (typed where natural). Never emit Godot 3 APIs — the classic confusions: `File` (4.x: `FileAccess`), `export var` (4.x: `@export`), `onready var` (4.x: `@onready`), `KinematicBody2D` (4.x: `CharacterBody2D`), `connect("sig", self, "m")` (4.x: `sig.connect(m)`), `instance()` (4.x: `instantiate()`). When unsure, consult the official [Godot 3 → 4 migration guide](https://docs.godotengine.org/en/stable/tutorials/migrating/upgrading_to_godot_4.html).
4. **Report honestly.** When you finish, state exactly which commands you ran and paste the final `./arena doctor` / verdict output. Never claim a run passed without its `verdict.json`.
5. Environment facts you may rely on: the harness runs on system `python3` (≥ 3.11, zero pip packages); the Godot binary path is in `$ARENA_GODOT` during runs; visual evidence directory is `$ARENA_EVIDENCE_DIR`.

## Role 1 — Deployer: finalize the arena on this machine

Follow this pinned procedure (humans: the same steps minus the copy-paste):

```
SETUP PROMPT — deploy godotArena on this machine.
1. cd into the repository root (the directory containing this AGENTS.md).
2. Run: ./setup.sh
   - It verifies python3 >= 3.11, ensures the pinned Godot 4.7.1 binary under
     tools/godot/ (downloading it once if missing), and checks xvfb/Mesa.
   - If a check fails, fix ONLY what it tells you to fix, using the exact
     command it prints. Do not invent alternative fixes.
3. Run: ./arena doctor --selftest
   - Every line must be [OK] or [WARN]. Resolve every [RED] line.
   - The self-test renders a Godot scene offscreen and must produce a PNG.
4. When doctor is green, deployment is DONE. Do not modify anything else.
   Do not create problems, attempts, or runs unless explicitly asked.
```

Distro hints when doctor reports missing capture dependencies: `dnf install xorg-x11-server-Xvfb mesa-dri-drivers glxinfo` (openEuler/Fedora) or `apt install xvfb mesa-utils libgl1-mesa-dri` (Debian/Ubuntu). See `docs/deployment.md`.

## Role 2 — Attempt author: solve a problem

1. Read the problem directory: `problem.toml` (machine contract) and `problem.md` (the spec). Note `backend.allowed`, the required `backend.entry` script, whether `[frontend.godot] required = true`, and the time limits.
2. Create your workspace: `./arena attempt new <problem-slug>` (or use an existing directory). Fill in `attempt.toml` honestly (`model`, `agent`, `prompt` verbatim).
3. Engineer the solution:
   - Any allowed backend language. The harness executes only your entry script (default `run.sh`) with bash, from the attempt directory, under `limits.run_s` wall-clock budget — anything longer is SIGKILLed as a whole process tree.
   - If Godot visualization is required: build the project under the declared `frontend.godot.project` path (start from the problem's `scaffold/viz_starter/` if provided — it already has the compatibility renderer preset and an evidence-capture helper). **The bridge between your backend and Godot is yours to design**; the recommended default is an append-only JSONL/CSV file — backend writes complete lines and flushes every frame; Godot polls. Full patterns and pitfalls: `docs/bridge-patterns.md`.
   - Your run may be launched inside a virtual display; save any visual evidence to `$ARENA_EVIDENCE_DIR`. The starter's capture helper already does.
4. Do not run the grader yourself and do not read it. Verify locally by simply running your entry script.
5. When done, tell the human one of: "ready to run", or the specific blocker. The human (or you, if asked) runs: `./arena attempt run <attempt-dir>`.

## Role 3 — Problem author: formalize a prompt

1. `./arena problem new <slug>`, then edit the copies of everything under `problems/<slug>/`.
2. `problem.md` must contain: the original one-liner verbatim; a formal spec resolving its ambiguities; what counts as correct; and, if Godot is required, the bridge expectations (recommend the JSONL/CSV default and *mandate per-frame flushing* — see `docs/bridge-patterns.md`).
3. The grader is yours to define, but it must obey the contract in `docs/grading-contract.md`: executable at the declared path, invoked as `grade.sh <attempt_dir> <run_dir>`, exit 0 when grading itself worked, and write `verdict.json` into the run dir.
4. Provide `reference/` — your own solution shaped like an attempt. Then `./arena problem validate problems/<slug> --run-reference` must end green. A grader you have not seen pass against your own reference is not done.

## Doctor output format (for programmatic self-verification)

```
[OK]  item    detail
[WARN] item   detail | optional fix: <command>
[RED] item    detail | fix: <command>
```

Exit code 0 iff no `[RED]`. Resolve reds with the printed commands only; re-run until green; then stop.
