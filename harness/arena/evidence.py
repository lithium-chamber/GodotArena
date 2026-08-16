"""Visual evidence: offscreen Godot capture, and the doctor render self-test.

The capture pipeline this module encodes was verified on CPU-only openEuler:
xvfb-run (virtual display) + Mesa llvmpipe + Godot gl_compatibility / opengl3.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from .paths import godot_bin, repo_root
from .proc import spawn, wait_kill

SELFTEST_TIMEOUT_S = 120


def xvfb_wrap(cmd: list[str], width: int = 1280, height: int = 720) -> list[str]:
    return ["xvfb-run", "-a", "-s", f"-screen 0 {width}x{height}x24", *cmd]


def render_screenshot(project_dir: str | Path, out_dir: str | Path, timeout_s: int = 120) -> tuple[list[Path], str]:
    """Run a Godot project offscreen; return (whatever PNGs it wrote to out_dir,
    status) with status in ok|timeout (projects with the viz_starter capture
    helper save automatically)."""
    g = godot_bin()
    if g is None:
        raise RuntimeError("no pinned Godot binary — run ./setup.sh")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = xvfb_wrap(
        [str(g), "--path", str(project_dir),
         "--rendering-method", "gl_compatibility", "--rendering-driver", "opengl3"],
        width=320, height=180,
    )
    env = dict(os.environ, ARENA_EVIDENCE_DIR=str(out_dir), ARENA_AUTOCLOSE="1")
    with (out_dir / "render.log").open("wb") as log:
        p = spawn(cmd, Path(project_dir), env, log)
        status, _ = wait_kill(p, timeout_s)
    pngs = sorted(pth for pth in out_dir.glob("*.png") if pth.stat().st_size > 0)
    return pngs, status


def selftest() -> tuple[bool, str]:
    """End-to-end proof of the capture pipeline using the vendored starter."""
    starter = repo_root() / "problems" / "_template" / "scaffold" / "viz_starter"
    if not (starter / "project.godot").is_file():
        return False, "problems/_template/scaffold/viz_starter missing — cannot self-test"
    g = godot_bin()
    if g is None:
        return False, "no pinned Godot binary — run ./setup.sh"
    try:
        with tempfile.TemporaryDirectory(prefix="arena-selftest-") as td:
            pngs, status = render_screenshot(starter, Path(td) / "ev", timeout_s=SELFTEST_TIMEOUT_S)
            last_size = pngs[-1].stat().st_size if pngs else 0
    except OSError as e:
        return False, f"render failed to start: {e}"
    if status == "timeout":
        return False, f"render timed out after {SELFTEST_TIMEOUT_S}s (software rendering too slow?)"
    if not pngs:
        return False, "no PNG produced — xvfb/Mesa software GL is not working; see docs/deployment.md"
    if last_size < 2000:
        return False, f"suspiciously small PNG ({last_size}B) — likely a blank frame"
    return True, f"rendered offscreen OK ({len(pngs)} frame(s), last {pngs[-1].name} {last_size}B)"
