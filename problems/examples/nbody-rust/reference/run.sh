#!/usr/bin/env bash
# nbody-rust reference run: solver streams JSONL frames; the Godot frontend
# replays the stream with trails, then quits on the "done" sentinel.
set -euo pipefail
GODOT="${ARENA_GODOT:?set by the arena; run via ./arena attempt run}"
STREAM="$PWD/stream.jsonl"
rm -f "$STREAM"

./target/release/nbody --dt 0.001 --steps 6326 --every 10 --out "$STREAM" &
SIM="$!"

"$GODOT" --headless --import --quit --path viz >/dev/null 2>&1 || true

ARENA_STREAM_FILE="$STREAM" "$GODOT" --path viz \
  --rendering-method gl_compatibility --rendering-driver opengl3
wait "$SIM"
