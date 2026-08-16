# Deployment

Goal: clone-and-use with the simplest possible configuration procedure. There is nothing to install — the harness runs on system `python3` with zero third-party packages.

## Requirements

| Component | Required for | Check |
|---|---|---|
| bash, curl, unzip | setup (one-time Godot fetch) | `./arena doctor` |
| python3 ≥ 3.11 | everything (stdlib `tomllib`) | `./arena doctor` |
| Godot 4.7.1 (pinned, auto-fetched) | problems with a Godot frontend | `./setup.sh` |
| xvfb + Mesa (software GL) | offscreen screenshot capture | `./arena doctor --selftest` |
| gcc | linking Rust attempts | `./arena doctor` |
| cargo (`./setup.sh --with-rust`) | Rust problems | `./arena doctor` |
| unshare (util-linux) | `sandbox = "no-network"` | `./arena doctor` |

## The two commands

```bash
./setup.sh              # idempotent: python check, pinned Godot (SHA256-verified), env report
./arena doctor          # per-item [OK]/[WARN]/[RED] with exact fix commands; exit 1 on any red
./arena doctor --selftest   # additionally renders a Godot scene offscreen and verifies the PNG
```

`./setup.sh` downloads Godot once (~76 MB, pinned URL + SHA256, cached under `tools/bootstrap/`); afterwards everything is offline. If the machine already has the binary (or you keep it elsewhere), export `ARENA_GODOT=/path/to/binary` and setup skips the download entirely. An unpinned `godot` on `$PATH` is deliberately **not** used — comparability depends on the renderer version.

## Distro packages for capture support

- openEuler / Fedora / RHEL: `dnf install xorg-x11-server-Xvfb mesa-dri-drivers glxinfo`
- Debian / Ubuntu: `apt install xvfb mesa-utils libgl1-mesa-dri`

The self-test covers the whole path (xvfb → Mesa llvmpipe → Godot `gl_compatibility`/`opengl3` → PNG), so trust it over package lists.

## Rust problems (optional)

`./setup.sh --with-rust` installs rustup with the `minimal` profile (~450 MB) and stable toolchain. gcc is still needed for linking — doctor flags it. Rust attempts build with `cargo build --release --offline`; zero-dependency projects need no network, which is what makes `sandbox = "no-network"` compatible with them.

## Offline / air-gapped machines

The Godot binary is **not** in git (GitHub rejects files > 100 MB); `setup.sh` fetches and SHA256-verifies it on demand. To go offline:

1. On any networked machine: `./setup.sh` (or manually download the pinned zip from the URL in `setup.sh`).
2. Move the repo to the target machine, then either copy `tools/godot/` over alongside it, re-run `./setup.sh` if any network exists, or export `ARENA_GODOT=/path/to/binary`.
3. On the target: `./arena doctor`. Everything except first-time downloads is local.

## AI-agent deployment

`AGENTS.md` contains the pinned SETUP PROMPT (run `./setup.sh`, then `./arena doctor --selftest`, resolve only `[RED]` lines with their printed fix commands, stop when green). Doctor's output format is machine-parseable for exactly this purpose.

## Troubleshooting

- **`[RED] godot`** → run `./setup.sh`; if the download checksum fails, delete `tools/bootstrap/*.zip` and retry.
- **`[RED] capture-selftest` with xvfb present** → Mesa DRI drivers missing (install per table above); verify with `ldconfig -p | grep libGL`.
- **Runs produce no screenshots but Godot starts** → the attempt must keep the compatibility renderer (`--rendering-method gl_compatibility --rendering-driver opengl3`); the Forward+ renderer cannot run on llvmpipe.
- **`unshare: Operation not permitted` on a no-network problem** → unprivileged user namespaces disabled (`sysctl kernel.unprivileged_userns_clone`); either enable or set the problem's `sandbox = "none"`.
