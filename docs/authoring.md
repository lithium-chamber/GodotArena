# Authoring a problem

A problem formalizes an informal prompt. The arena's value is precisely the discipline of this step: take a one-liner that would have produced "paste this into a chat" chaos, and decide what a serious engineer would need to know to build and judge it.

## The ritual

```bash
./arena problem new my-slug          # copies problems/_template
$EDITOR problems/my-slug/problem.md  # the spec (the real work)
$EDITOR problems/my-slug/problem.toml
$EDITOR problems/my-slug/grader/grade.sh
cp -r problems/my-slug/scaffold/viz_starter problems/my-slug/reference/viz/   # if Godot is required
./arena problem validate problems/my-slug            # static checks
./arena problem validate problems/my-slug --run-reference   # prove the grader passes
```

Commit when green. That's the whole authoring pipeline.

## Writing `problem.md`

Three sections carry the weight:

1. **One-liner (verbatim).** Paste the original prompt, unmodified — it is the artifact being formalized, and it anchors difficulty discussion.
2. **Formal specification.** Resolve the ambiguity: inputs, initial conditions, determinism (fixed seeds/data), exact output contracts, tolerances, and the environment contract (entry script, Godot project path, evidence expectations). If you find yourself writing "etc." here, the spec isn't done.
3. **What counts as correct.** Enumerate the checks your grader applies. Ambiguity here is where comparisons go to die. Dimensions you cannot or will not automate (aesthetics, taste) belong here too, explicitly marked as human-judged — voters see the same evidence the grader saw.

Manifest reference: every key is documented inline in `problems/_template/problem.toml`.

## Writing the grader

The full contract is `docs/grading-contract.md`; the short version: your script gets `<attempt_dir> <run_dir>`, exits 0 when grading itself worked, and writes `run_dir/verdict.json`. Recipes that work well:

- **Numeric problems** (the strongest comparisons): parse the attempt's emitted artifacts and compare against tolerances — see `problems/examples/nbody-rust/grader/grade.sh` (energy drift, periodic return).
- **Behavioral problems**: have the attempt run a deterministic self-play mode that writes an event log, then assert on the log — see `problems/examples/godot-flappy/grader/grade.sh` (flaps, cleared pipes, single collision).
- **Structural problems**: run the attempt's own test suite (`pytest`, `cargo test`), mapping failures to checks.
- **Human-judged dimensions**: emit `score: null` with checks describing what to look at; the report board shows the evidence side by side for `runs/votes.csv` voting.

Graders may use `python3` (≥ 3.11 is a harness requirement) and anything installed on the machine; they run with a 300 s budget.

## The reference solution

Non-optional. `reference/` is a real attempt-shaped solution (entry script + optional `attempt.toml`). Two rules of thumb:

- If writing the reference feels tedious, the problem is over-specified for its purpose — cut scope.
- If the reference barely passes your own tolerances, loosen them; knife-edge graders produce noise, not comparisons.

`--run-reference` executes it as a genuine run — the resulting `runs/<id>/` doubles as a demo of what attempts produce.

## Difficulty calibration

The two shipped examples span the deliberate range: `godot-flappy` (single-engine greenfield) and `nbody-rust` (harder language + cross-process bridge + physics accuracy + no network). When adding tiers, prefer parameterization over new problems — a fixed gap table makes flappy arbitrarily hard without touching the grader.
