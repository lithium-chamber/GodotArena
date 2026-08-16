#!/usr/bin/env bash
# godot-flappy reference attempt: import once, then run the game in demo mode.
set -euo pipefail
GODOT="${ARENA_GODOT:?set by the arena; run via ./arena attempt run}"

"$GODOT" --headless --import --quit --path game >/dev/null 2>&1

exec "$GODOT" --path game \
  --rendering-method gl_compatibility --rendering-driver opengl3 \
  -- --demo
