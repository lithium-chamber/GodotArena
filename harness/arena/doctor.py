"""`arena doctor` — environment report with exact fix commands.

Output format is machine-friendly (AGENTS.md documents it):
  [OK]/[WARN]/[RED] item  detail | fix: <command>
Exit code is 0 iff no [RED].
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from .paths import GODOT_VERSION, godot_bin


def check() -> list[dict]:
    out: list[dict] = []

    v = sys.version_info
    out.append(_res(
        "ok" if v >= (3, 11) else "red",
        "python3", f"{v.major}.{v.minor}.{v.micro}",
        fix=None if v >= (3, 11) else "install python3 >= 3.11 (stdlib tomllib is required)",
    ))

    g = godot_bin()
    if g is not None:
        try:
            ver = subprocess.run(
                [str(g), "--version", "--headless"], capture_output=True, text=True, timeout=30
            ).stdout.strip().splitlines()[-1]
            # Compare the numeric prefix, sliced (a bare startswith would
            # wrongly accept 4.7.10 as the 4.7.1 pin).
            want = GODOT_VERSION.split("-")[0].split(".")
            got = ver.split(".")[:3]
            if got == want:
                out.append(_res("ok", "godot", ver))
            else:
                out.append(_res("red", "godot", f"{ver} (pin: {GODOT_VERSION})",
                                fix="point ARENA_GODOT at the pinned Godot binary (./setup.sh fetches it)"))
        except Exception as e:  # noqa: BLE001 — any failure here is a red
            out.append(_res("red", "godot", f"failed to execute: {e}", fix="./setup.sh"))
    elif os.environ.get("ARENA_GODOT"):
        out.append(_res("red", "godot",
                        f"ARENA_GODOT points at a non-executable file: {os.environ['ARENA_GODOT']}",
                        fix="unset ARENA_GODOT or point it at the pinned Godot binary"))
    else:
        out.append(_res("red", "godot", "pinned 4.7.1 binary not found", fix="./setup.sh"))

    if shutil.which("xvfb-run"):
        out.append(_res("ok", "xvfb-run", "virtual display available"))
    else:
        out.append(_res("red", "xvfb-run", "missing — required for Godot screenshot capture",
                        fix=_pkg_install("xorg-x11-server-Xvfb", "xvfb")))

    mesa = _mesa_state()
    if mesa == "ok":
        out.append(_res("ok", "mesa-gl", "libGL + DRI drivers present (software rendering available)"))
    elif mesa == "drivers":
        out.append(_res("warn", "mesa-gl", "libGL found but no DRI drivers detected", fix=_pkg_install("mesa-dri-drivers", "libgl1-mesa-dri")))
    else:
        out.append(_res("red", "mesa-gl", "no OpenGL library found", fix=_pkg_install("mesa-libGL", "libgl1")))

    if shutil.which("curl") and shutil.which("unzip"):
        out.append(_res("ok", "download-tools", "curl + unzip (one-time Godot fetch)"))
    else:
        out.append(_res("warn", "download-tools", "curl/unzip missing (only needed if Godot still must be downloaded)",
                        fix=_pkg_install("curl unzip", "curl unzip")))

    if shutil.which("gcc"):
        out.append(_res("ok", "gcc", "linker present (required by Rust problems)"))
    else:
        out.append(_res("warn", "gcc", "missing — required to link Rust problems",
                        fix=_pkg_install("gcc", "build-essential")))

    if shutil.which("cargo"):
        out.append(_res("ok", "cargo", "Rust toolchain present"))
    else:
        out.append(_res("warn", "cargo", "Rust toolchain absent (only needed for Rust problems)",
                        fix="./setup.sh --with-rust"))

    if shutil.which("unshare"):
        usable = _unshare_usable()
        if usable:
            out.append(_res("ok", "unshare", "works (sandbox=no-network support)"))
        else:
            out.append(_res("warn", "unshare",
                            "present but cannot create user namespaces — sandbox=no-network runs will fail",
                            fix="enable unprivileged user namespaces (e.g. sysctl kernel.unprivileged_userns_clone=1)"))
    else:
        out.append(_res("warn", "unshare", "missing — problems with sandbox=no-network will not run",
                        fix=_pkg_install("util-linux", "util-linux")))

    return out


def run(selftest: bool = False) -> int:
    results = check()
    for r in results:
        _print(r)
    if selftest:
        from . import evidence

        ok, detail = evidence.selftest()
        r = _res("ok" if ok else "red", "capture-selftest", detail,
                 fix=None if ok else "see docs/deployment.md")
        results.append(r)
        _print(r)
    reds = sum(1 for r in results if r["status"] == "red")
    print(f"\n{reds} red item(s)" if reds else "\nenvironment green — arena ready")
    return 1 if reds else 0


_TOKENS = {"ok": "[OK]", "warn": "[WARN]", "red": "[RED]"}
_COLORS = {"ok": "32", "warn": "33", "red": "31"}


def status_mark(level: str) -> str:
    """The [OK]/[WARN]/[RED] token — ANSI-colored only on a terminal, so
    piped/captured output stays machine-parseable as documented (AGENTS.md)."""
    token = _TOKENS[level]
    if sys.stdout.isatty():
        return f"\033[{_COLORS[level]}m{token}\033[0m"
    return token


def _print(r: dict) -> None:
    line = f"{status_mark(r['status'])} {r['item'].ljust(16)}{r['detail']}"
    if r.get("fix"):
        line += f"  | fix: {r['fix']}"
    print(line)


def _res(status: str, item: str, detail: str, fix: str | None = None) -> dict:
    return {"status": status, "item": item, "detail": detail, "fix": fix}


def _unshare_usable() -> bool:
    """Presence is not usability: probe an actual namespace creation."""
    try:
        return subprocess.run(
            ["unshare", "--map-root-user", "--net", "true"],
            capture_output=True, timeout=10,
        ).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _mesa_state() -> str:
    libgl = False
    try:
        cache = subprocess.run(["ldconfig", "-p"], capture_output=True, text=True, timeout=15).stdout
        libgl = "libGL.so.1" in cache
    except Exception:  # noqa: BLE001
        pass
    drivers = False
    dri_dirs: list[Path] = [Path("/usr/lib64/dri"), Path("/usr/lib/x86_64-linux-gnu/dri"), Path("/usr/lib/dri")]
    for base in (Path("/usr/lib64"), Path("/usr/lib")):
        dri_dirs.extend(base.glob("*/dri"))
    for cand in dri_dirs:
        if cand.is_dir() and any(cand.glob("*_dri.so")):
            drivers = True
            break
    if libgl and drivers:
        return "ok"
    return "drivers" if libgl else "none"


def _pkg_install(dnf_pkg: str, apt_pkg: str) -> str:
    if shutil.which("dnf"):
        return f"dnf install {dnf_pkg}"
    if shutil.which("apt"):
        return f"apt install {apt_pkg}"
    return f"install '{dnf_pkg}' (dnf) or '{apt_pkg}' (apt) via your package manager"
