"""Command-line entrypoint: ./arena <command>."""

from __future__ import annotations

import argparse
import sys

from . import __version__


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="arena",
        description="godotArena — formalize informal LLM engineering comparisons. Docs: docs/",
    )
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("doctor", help="environment checks; exit 1 if any [RED]")
    p.add_argument("--selftest", action="store_true", help="also render a Godot scene offscreen and verify a PNG is produced")

    p = sub.add_parser("problem", help="problem management")
    gp = p.add_subparsers(dest="sub", required=True)
    q = gp.add_parser("new", help="scaffold a new problem from problems/_template")
    q.add_argument("slug")
    q = gp.add_parser("validate", help="static checks (+ optional live grader dry-run against reference/)")
    q.add_argument("dir")
    q.add_argument("--run-reference", action="store_true",
                   help="execute reference/ as an attempt and run the grader (a real run)")

    p = sub.add_parser("attempt", help="attempt management")
    gp = p.add_subparsers(dest="sub", required=True)
    q = gp.add_parser("new", help="scaffold an attempt directory for a problem")
    q.add_argument("slug", help="problem slug, e.g. nbody-rust")
    q.add_argument("--name", default=None,
                   help="attempt name: letters, digits, '.', '_', '-' (default attempt-1)")
    q = gp.add_parser("run", help="execute + grade an attempt")
    q.add_argument("dir", help="attempt directory (contains the entry script and attempt.toml)")
    q.add_argument("--problem", default=None, help="problem directory (default: inferred from attempt.toml)")
    q.add_argument("--no-grade", action="store_true", help="only execute; skip the grader")

    sub.add_parser("report", help="build runs/report/index.html from all runs")

    args = ap.parse_args(argv)

    if args.cmd == "doctor":
        from . import doctor
        return doctor.run(selftest=args.selftest)

    if args.cmd == "problem":
        from . import problem
        if args.sub == "new":
            try:
                dest = problem.new_from_template(args.slug)
            except (problem.ProblemError, OSError) as e:
                print(f"error: {e}", file=sys.stderr)
                return 2
            print(f"created {dest}\nnext: edit problem.md + problem.toml, write grader/, then\n"
                  f"  ./arena problem validate {dest}")
            return 0
        if args.sub == "validate":
            return _validate(args.dir, run_reference=args.run_reference)

    if args.cmd == "attempt":
        from . import problem
        if args.sub == "new":
            try:
                dest = problem.new_attempt(args.slug, args.name)
            except (problem.ProblemError, OSError) as e:
                print(f"error: {e}", file=sys.stderr)
                return 2
            print(f"created {dest}\nnext: fill in attempt.toml, implement the entry script declared in "
                  f"the problem's problem.toml, then ./arena attempt run {dest}")
            return 0
        if args.sub == "run":
            return _run_attempt(args.dir, problem_dir=args.problem, grade=not args.no_grade)

    if args.cmd == "report":
        from . import report
        try:
            idx = report.build()
        except OSError as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
        print(f"report: {idx}")
        return 0

    return 2


def _validate(problem_dir: str, run_reference: bool) -> int:
    from . import problem as prob
    from .doctor import status_mark

    reds = 0
    for level, msg in prob.validate(problem_dir):
        print(f"{status_mark(level)} {msg}")
        reds += level == "red"
    valid = reds == 0
    print(f"\n{'valid' if valid else 'not valid'}")
    if not run_reference:
        return 0 if valid else 1

    ref = prob.Path(problem_dir) / "reference"
    if not ref.is_dir():
        print(f"{status_mark('red')} --run-reference but no reference/ directory")
        return 1
    print("--run-reference: executing reference/ as a real run …")
    run_rc = _run_attempt(str(ref), problem_dir=problem_dir, grade=True)
    return 0 if valid and run_rc == 0 else 1


def _run_attempt(attempt_dir: str, problem_dir: str | None, grade: bool) -> int:
    from . import grader, problem as prob, runner
    from .paths import find_problem_dir

    attempt_dir = prob.Path(attempt_dir).resolve()
    try:
        if problem_dir is None:
            meta = prob.load_attempt_meta(attempt_dir)
            slug = str(meta.get("problem", ""))
            problem_dir = str(find_problem_dir(slug)) if slug else None
            if problem_dir is None:
                print("error: cannot infer the problem — set 'problem = \"<slug>\"' in attempt.toml "
                      "or pass --problem <dir>", file=sys.stderr)
                return 2
        run_dir, rec = runner.run_attempt(problem_dir, attempt_dir)
    except (runner.RunError, prob.ProblemError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    log_name = "build.log" if rec["status"] == "build_failed" else "run.log"
    print(f"run {rec['run_id']}: status={rec['status']} duration={rec['duration_s']}s log={run_dir}/{log_name}")

    if rec["status"] == "build_failed":
        print("build phase failed — see build.log; grader skipped")
        return 1
    if not grade:
        # No grader ran, so the run's own health decides: a timed-out or
        # crashed attempt must not exit 0 just because grading was skipped.
        return 0 if rec["status"] == "ok" and rec["exit_code"] == 0 else 1

    verdict = grader.grade(problem_dir, attempt_dir, run_dir)
    print(f"verdict: {verdict['status']}" + (f" score={verdict['score']}" if verdict.get("score") is not None else ""))
    tty = sys.stdout.isatty()
    for c in verdict.get("checks", []):
        tok = {"passed": "+", "failed": "-"}.get(c["status"], "!")
        if tty:
            tok = f"\033[{'32' if c['status'] == 'passed' else '33' if c['status'] == 'failed' else '31'}m{tok}\033[0m"
        print(f"  {tok} {c['name']}: {c['detail']}")
    if verdict.get("notes"):
        print(f"  notes: {verdict['notes']}")
    print(f"run dir: {run_dir}")
    return 0 if verdict["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
