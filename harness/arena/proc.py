"""Shared subprocess primitives: spawn with a new session, wait with
whole-process-tree teardown.

Why not subprocess.run(timeout=...): it signals only the direct child, so a
grader (or a stuck Godot/Xvfb) that spawned children leaks them past the
timeout. Every harness component that runs untrusted or hostile processes
goes through these two functions.

Teardown strategy on timeout (stronger than a bare killpg): a descendant that
called setsid() escapes the process *group*, but not its parent chain — so we
sweep /proc for every PID whose ancestry reaches the root PID and SIGKILL them
first (while the root is still alive, before orphans reparent to init), then
kill the group. Bounded repeat sweeps catch stragglers that spawned during the
kill; a set of processes racing to fork+setsid inside that window could still
escape — cgroups are the complete answer and remain a future track.
"""

from __future__ import annotations

import os
import signal
import subprocess
from pathlib import Path

_SWEEP_PASSES = 3


def spawn(cmd: list[str], cwd: Path | str, env: dict, log) -> subprocess.Popen:
    """Start `cmd` in its own session (own process group); stdout+stderr stream
    into `log`, a binary file object the caller keeps open for the child's
    lifetime."""
    return subprocess.Popen(
        cmd,
        cwd=str(cwd),
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        start_new_session=True,
    )


def _descendants(root_pid: int) -> list[int]:
    """All PIDs whose parent chain reaches root_pid, via one /proc scan."""
    children: dict[int, list[int]] = {}
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        try:
            with open(f"/proc/{entry}/stat", "rb") as f:
                data = f.read()
        except OSError:
            continue  # process vanished mid-scan
        # stat = "pid (comm) state ppid ..."; comm can contain spaces/parens
        fields = data[data.rfind(b")") + 2:].split()
        if len(fields) < 2:
            continue
        try:
            children.setdefault(int(fields[1]), []).append(int(entry))
        except ValueError:
            continue
    out: list[int] = []
    frontier = [root_pid]
    while frontier:
        nxt: list[int] = []
        for pid in frontier:
            for child in children.get(pid, []):
                out.append(child)
                nxt.append(child)
        frontier = nxt
    return out


def _kill_quietly(pid: int) -> None:
    try:
        os.kill(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def wait_kill(p: subprocess.Popen, timeout: int | float) -> tuple[str, int | None]:
    """Wait up to `timeout` seconds; on expiry SIGKILL the entire process
    tree (see module docstring for the sweep strategy). Returns (status,
    returncode) with status in ok|timeout."""
    try:
        rc = p.wait(timeout=timeout)
        return ("ok", rc)
    except subprocess.TimeoutExpired:
        for _ in range(_SWEEP_PASSES):
            doomed = [q for q in _descendants(p.pid) if _alive(q)]
            if not doomed:
                break
            for q in doomed:
                _kill_quietly(q)
        try:
            os.killpg(os.getpgid(p.pid), signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            p.kill()
        p.wait()
        return ("timeout", None)


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True  # exists but is owned by someone else
