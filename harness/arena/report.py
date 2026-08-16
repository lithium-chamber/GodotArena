"""`arena report` — the Board: a static HTML side-by-side comparison.

Reads every runs/*/run.json (+ verdict.json, evidence/), groups by problem,
and writes runs/report/index.html. No server, no dependencies; evidence is
referenced by relative path so the runs/ tree can be shared as-is.
"""

from __future__ import annotations

import csv
import html
import json
import os
from pathlib import Path

from .paths import runs_root

_STATUS_COLORS = {"passed": "#2ea043", "failed": "#d29922", "error": "#da3633",
                  "ok": "#2ea043", "timeout": "#da3633", "build_failed": "#da3633"}


def build(out_dir: str | Path | None = None) -> Path:
    root = runs_root()
    out = Path(out_dir) if out_dir else root / "report"
    out.mkdir(parents=True, exist_ok=True)

    runs = []
    for run_dir in sorted(p for p in root.iterdir() if p.is_dir() and p.name != "report"):
        rj = run_dir / "run.json"
        if not rj.is_file():
            continue
        rec = _load_json(rj)
        if not isinstance(rec, dict):
            continue  # corrupt run record: nothing renderable
        vj = run_dir / "verdict.json"
        verdict = _load_json(vj) if vj.is_file() else None
        rec["verdict"] = verdict if isinstance(verdict, dict) else None
        ev = sorted((run_dir / "evidence").glob("*.png")) if (run_dir / "evidence").is_dir() else []
        rec["evidence"] = [os.path.relpath(p, out) for p in ev]
        rec["dir"] = run_dir.name
        runs.append(rec)

    by_problem: dict[str, list[dict]] = {}
    for r in runs:
        by_problem.setdefault(r.get("problem", "?"), []).append(r)

    wins = _wins(root / "votes.csv")
    html_doc = _page(by_problem, wins)
    index = out / "index.html"
    index.write_text(html_doc)
    return index


def _load_json(path: Path):
    try:
        return json.loads(path.read_text())
    except (ValueError, OSError):
        return None


def _wins(votes_csv: Path) -> dict[tuple[str, str], int]:
    wins: dict[tuple[str, str], int] = {}
    if not votes_csv.is_file():
        return wins
    with votes_csv.open(newline="") as f:
        for row in csv.DictReader(f):
            try:
                key = (row["problem"], row["winner"])
                wins[key] = wins.get(key, 0) + 1
            except (KeyError, TypeError):
                continue
    return wins


def _page(by_problem: dict[str, list[dict]], wins: dict[tuple[str, str], int]) -> str:
    nav = "".join(
        f'<a href="#{html.escape(pid)}">{html.escape(pid)}</a>'
        for pid in sorted(by_problem)
    )
    sections = []
    for pid in sorted(by_problem):
        rows = []
        for r in by_problem[pid]:
            rows.append(_row(r, pid, wins))
        sections.append(
            f"<section id=\"{html.escape(pid)}\">\n<h2>{html.escape(pid)}</h2>\n"
            f"<table>\n<thead><tr><th>attempt</th><th>model</th><th>verdict</th>"
            f"<th>score</th><th>checks</th><th>duration</th><th>votes</th><th>evidence</th></tr></thead>\n"
            f"<tbody>{''.join(rows)}</tbody>\n</table>\n</section>"
        )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>godotArena board</title>
<style>
 body{{background:#0d1117;color:#c9d1d9;font:14px/1.5 -apple-system,'Segoe UI',sans-serif;margin:2rem}}
 h1,h2{{color:#f0f6fc}} nav{{margin:1rem 0}} nav a{{color:#58a6ff;margin-right:1rem;text-decoration:none}}
 table{{border-collapse:collapse;margin-bottom:2.5rem;width:100%}}
 th,td{{border:1px solid #30363d;padding:.45rem .6rem;text-align:left;vertical-align:top}}
 th{{background:#161b22}}
 .chip{{padding:.1rem .5rem;border-radius:10px;color:#fff;font-weight:600;white-space:nowrap}}
 .thumb{{max-width:200px;max-height:113px;border:1px solid #30363d;margin:2px;display:block}}
 .meta{{color:#8b949e;font-size:.85rem}}
 code{{background:#161b22;padding:0 .3rem;border-radius:4px}}
</style></head><body>
<h1>godotArena board</h1>
<p class="meta">static report — regenerate with <code>./arena report</code>. Drop pairwise votes into <code>runs/votes.csv</code> (columns: problem,winner,loser) to add win counts.</p>
<nav>{nav}</nav>
{''.join(sections) or '<p>no runs yet — make one with <code>./arena attempt run &lt;dir&gt;</code></p>'}
</body></html>"""


def _row(r: dict, pid: str, wins: dict[tuple[str, str], int]) -> str:
    who = html.escape(str(r.get("attempt", "?")))
    meta = r.get("attempt_meta")
    meta = meta if isinstance(meta, dict) else {}
    model = html.escape(str(meta.get("model") or ""))
    run_status = str(r.get("status", "?"))
    v = r.get("verdict")
    if v:
        color = _STATUS_COLORS.get(str(v.get("status")), "#8b949e")
        verdict = f'<span class="chip" style="background:{color}">{html.escape(str(v.get("status")))}</span>'
        raw = v.get("score")
        score = f"{raw:.2f}" if isinstance(raw, (int, float)) and not isinstance(raw, bool) else "—"
        checks = v.get("checks")
        checks = checks if isinstance(checks, list) else []
        passed = sum(1 for c in checks if isinstance(c, dict) and c.get("status") == "passed")
        names = html.escape(", ".join(f"{c.get('name')}:{c.get('status')}"
                                      for c in checks if isinstance(c, dict)))
        checks_html = f'<span title="{names}">{passed}/{len(checks)}</span>'
        notes = html.escape(str(v.get("notes", "")))
        if notes:
            verdict += f'<div class="meta" title="{notes}">{notes[:90]}</div>'
    else:
        verdict = f'<span class="chip" style="background:#8b949e">ungraded ({html.escape(run_status)})</span>'
        score = checks_html = "—"
    dur = html.escape(str(r.get("duration_s", "?")))
    w = wins.get((pid, str(r.get("attempt", ""))), 0)
    thumbs = "".join(f'<a href="{html.escape(p)}"><img class="thumb" src="{html.escape(p)}" loading="lazy"></a>'
                     for p in r["evidence"][:3]) or '<span class="meta">none</span>'
    return (f"<tr><td>{who}<div class='meta'>{html.escape(r['dir'])}</div></td>"
            f"<td>{model or '—'}</td><td>{verdict}</td><td>{score}</td><td>{checks_html}</td>"
            f"<td>{dur}s</td><td>{w}W</td><td>{thumbs}</td></tr>")
