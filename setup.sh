#!/usr/bin/env bash
# godotArena one-command deployment. Idempotent: safe to re-run any time.
#
#   ./setup.sh              verify python3, ensure the pinned Godot binary, check xvfb/Mesa
#   ./setup.sh --with-rust  additionally ensure a Rust toolchain (for Rust problems)
#
# Offline behaviour: if tools/godot already contains the binary, nothing is downloaded.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ---- pinned artifacts -------------------------------------------------------
GODOT_VERSION="4.7.1-stable"
GODOT_BIN_NAME="Godot_v${GODOT_VERSION}_linux.x86_64"
GODOT_ZIP_NAME="${GODOT_BIN_NAME}.zip"
GODOT_URL="https://github.com/godotengine/godot/releases/download/${GODOT_VERSION}/${GODOT_ZIP_NAME}"
GODOT_SHA256="c7ff14fd28472c8d4f193043de30278dcf7e5241a1dcf7566b02e27addaa33ba"

WITH_RUST=0
for arg in "$@"; do
  case "$arg" in
    --with-rust) WITH_RUST=1 ;;
    *) echo "unknown option: $arg (supported: --with-rust)"; exit 2 ;;
  esac
done

say()  { printf '\033[1m==>\033[0m %s\n' "$*"; }
ok()   { printf '  \033[32m[OK]\033[0m %s\n' "$*"; }
bad()  { printf '  \033[31m[RED]\033[0m %s\n' "$*"; }

# ---- 1) python3 >= 3.11 (the harness runs on system python, zero installs) --
say "checking python3"
if command -v python3 >/dev/null 2>&1; then
  if python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)'; then
    ok "python3 $(python3 --version | cut -d' ' -f2)"
  else
    bad "python3 found but older than 3.11 (tomllib is required). Install python3 >= 3.11."
    exit 1
  fi
else
  bad "python3 not found. Install it, e.g.: dnf install python3  /  apt install python3"
  exit 1
fi

# ---- 2) Godot binary (pinned; downloaded once, then cached in the repo) -----
say "checking Godot ${GODOT_VERSION}"
GODOT_PATH="${ARENA_GODOT:-$REPO_ROOT/tools/godot/$GODOT_BIN_NAME}"
if [[ -x "$GODOT_PATH" ]]; then
  ok "found: $GODOT_PATH"
else
  if [[ -n "${ARENA_GODOT:-}" ]]; then
    bad "ARENA_GODOT is set but not executable: $ARENA_GODOT"
    exit 1
  fi
  command -v curl >/dev/null 2>&1 || { bad "curl required for the one-time download; install it and re-run."; exit 1; }
  command -v unzip >/dev/null 2>&1 || { bad "unzip required for the one-time download; install it and re-run."; exit 1; }
  command -v sha256sum >/dev/null 2>&1 || { bad "sha256sum required to verify the download; install it (coreutils) and re-run."; exit 1; }
  mkdir -p "$REPO_ROOT/tools/bootstrap" "$REPO_ROOT/tools/godot"
  ZIP="$REPO_ROOT/tools/bootstrap/$GODOT_ZIP_NAME"
  if [[ ! -f "$ZIP" ]]; then
    say "downloading ${GODOT_ZIP_NAME} (one-time, ~76 MB)"
    curl -fSL --retry 3 -o "$ZIP" "$GODOT_URL"
  fi
  echo "$GODOT_SHA256  $ZIP" | sha256sum -c - >/dev/null 2>&1 \
    || { bad "checksum mismatch for $ZIP — delete it and re-run ./setup.sh"; exit 1; }
  unzip -oq "$ZIP" -d "$REPO_ROOT/tools/godot"
  chmod +x "$REPO_ROOT/tools/godot/$GODOT_BIN_NAME"
  ok "installed: tools/godot/$GODOT_BIN_NAME"
fi

# ---- 3) optional: Rust toolchain --------------------------------------------
if [[ "$WITH_RUST" == 1 ]]; then
  say "checking Rust toolchain"
  if command -v cargo >/dev/null 2>&1; then
    ok "cargo $(cargo --version | cut -d' ' -f2)"
  else
    command -v curl >/dev/null 2>&1 || { bad "curl required to install rustup"; exit 1; }
    say "installing rustup (minimal profile, stable toolchain)"
    curl -fSs https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain stable
    ok "installed to ~/.cargo — run 'source ~/.cargo/env' or open a new shell"
  fi
fi

# ---- 4) full environment report ---------------------------------------------
say "running arena doctor"
"$REPO_ROOT/arena" doctor
