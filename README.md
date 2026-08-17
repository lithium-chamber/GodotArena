# godotArena

An **empty arena** that turns the informal ritual of *"give an LLM a one-sentence prompt, let it write an HTML page, eyeball the browser"* into a proper engineering workflow — reproducible runs, real toolchains, any backend language, and [Godot 4.7](https://godotengine.org) as the shared visualization front-end when a problem asks for one.

It is deliberately **not** a benchmark: no question bank, no mandatory scoring scheme, no annotators. Humans write problems and define correctness however they like; AI agents answer them in whatever language fits; the arena supplies the *place and pipeline* that make outcomes comparable.

## Quickstart

```bash
git clone https://github.com/lithium-chamber/GodotArena.git && cd GodotArena
./setup.sh          # one command: verifies python3, ensures pinned Godot 4.7.1, checks xvfb/Mesa
./arena doctor      # environment report; resolve any [RED] lines using the printed fix commands
```

That's the whole deployment. The harness runs on system `python3` (≥ 3.11) with **zero third-party Python packages** — no conda, no venv, no pip. The only large artifact is the Godot binary, fetched once (pinned URL + SHA256) unless already present.

Optional: `./setup.sh --with-rust` installs a minimal Rust toolchain (only needed for problems that allow Rust backends).

## The four artifacts

| Informal ritual | Arena artifact | Lives in |
|---|---|---|
| The one-sentence prompt | **Problem** — verbatim one-liner + formal spec + machine manifest + author-defined grader | `problems/<slug>/` |
| "Paste it in the chat" | **Attempt** — a directory an agent engineers; any language; universal `run.sh` entrypoint | `attempts/<problem>/<name>/` |
| "Open the browser and look" | **Run** — budgeted execution, captured logs, automatic screenshots, machine verdict | `runs/<id>/` |
| "This one looks better" | **Board** — static HTML report comparing attempts side-by-side with embedded evidence | `runs/report/` |

## Commands

```bash
./arena doctor [--selftest]      # environment checks (+ live offscreen-render self-test)
./arena problem new <slug>       # scaffold a new problem from problems/_template
./arena problem validate <dir>   # lint manifest, check grader contract (--run-reference to execute)
./arena attempt new <slug>       # scaffold an attempt for a problem
./arena attempt run <dir>        # execute + grade an attempt -> runs/<id>/verdict.json
./arena report                   # build runs/report/index.html from all runs
```

## How a comparison happens

1. A human writes a problem: `./arena problem new nbody-rust`, fills in `problem.md` (the original one-liner, then a formal spec that resolves its ambiguity) and `grader/grade.sh` (any method: unit tests, numeric tolerances, human eyeballs — the arena only fixes *where* the verdict is written).
2. An AI agent (or human) makes an attempt: read the problem, engineer a solution in an allowed backend language, and — when the problem requests visualization — build a Godot 4.7 front-end plus whatever bridge it designs between the two processes.
3. `./arena attempt run` executes the attempt under wall-clock budgets, captures logs and offscreen screenshots, then invokes the grader.
4. `./arena report` lays every attempt on the same problem side by side: verdict, checks, duration, evidence.

## Repository tour

```
problems/_template/     the problem convention, embodied (copy me)
problems/examples/      two worked examples with reference solutions
harness/                the arena tooling (Python, zero deps) — invoked via ./arena
tools/godot/            the pinned Godot binary lives here after ./setup.sh (not tracked in git)
docs/                   authoring guide, grading contract, bridge patterns, deployment
```

Start with `docs/authoring.md` to write your first problem, or try the examples:

```bash
./arena attempt run problems/examples/godot-flappy/reference
./arena attempt run problems/examples/nbody-rust/reference
./arena report
```

## Design notes

- **Godot 4.7 + `gl_compatibility`/opengl3** is the visualization standard: MIT-licensed, single binary, and its headless CPU-only screenshot pipeline (xvfb + Mesa) is verified end-to-end by `./arena doctor --selftest`.
- **Backends are unconstrained**: the harness only ever executes your `run.sh`. The recommended bridge to Godot is an append-only JSONL/CSV file the backend flushes per frame and Godot polls — universal across every language checked (Rust, C, C++, Go, JS, Julia, Fortran, Python). See `docs/bridge-patterns.md`.
- **Agents are first-class users**: `AGENTS.md` contains a pinned setup prompt an AI agent can follow to deploy this repo on a fresh machine, plus the rules of engagement for making attempts.

## License & attribution

MIT (see `LICENSE`). Godot Engine is © its contributors, MIT-licensed; `./setup.sh` fetches it unmodified from the official release downloads (SHA256-verified) — nothing is redistributed in this repository.
