# Bridge patterns: backend ↔ Godot

When a problem requires a Godot frontend, the attempt runs **two cooperating processes** — a backend in any language and a Godot 4.7 project — and the bridge between them is the attempt's design. This document is the arena's engineering guidance: one recommended default, and the alternatives with their real pitfalls. The design constraint behind everything: **the bridge must work in any backend language** (Rust, C, C++, Go, JS, Julia, Fortran, Python), because the arena promises backend freedom.

## The default: append-only JSONL (or CSV) file, polled

The backend appends complete lines and **flushes after every line**; Godot polls the file and consumes only complete lines. Works everywhere: every language listed can open a file in append mode and write a line; Godot's `FileAccess` reads it with no protocol at all.

### Godot side (complete, copy-paste)

```gdscript
# Godot 4.7 — poll an append-only JSONL file written by another process.
# Consumes only complete '\n'-terminated lines; a partially-written tail is
# retried on the next poll. _offset always parks just past the last complete
# line, so every frame is delivered exactly once — including the final
# newline-terminated line of the stream (where the "done" sentinel lives).
var _offset := 0

func _poll_stream(path: String) -> Array:
	var frames := []
	if not FileAccess.file_exists(path):
		return frames
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return frames
	var size := f.get_length()
	f.seek(_offset)
	while f.get_position() < size:
		var line := f.get_line()
		var pos := f.get_position()
		# Complete = the read stopped before EOF (a '\n' was consumed), or the
		# byte just before the cursor is that '\n' (final line of the file).
		var complete := pos < size
		if not complete and pos > 0:
			f.seek(pos - 1)
			complete = f.get_8() == 10
			f.seek(pos)
		if not complete:
			break                      # partial tail: retry from _offset next poll
		var obj = JSON.parse_string(line)
		if obj != null:
			frames.append(obj)
		_offset = pos
	f.close()
	return frames
```

Call it from `_process()`. Trust `get_length() > _offset` as the freshness signal, not the modification time — mtime granularity can miss rapid appends. For CSV, split instead: `line.split(",")` — even more universal than JSON (hand-writing JSON in Fortran or C is error-prone; CSV is five lines anywhere).

Simplification when liveness doesn't matter: if the backend finishes before the visualization starts (short simulations), parse the whole file once in `_ready()` and replay it — the `nbody-rust` reference does exactly this.

### Backend side — the one rule that matters

**Flush after every line.** Stdio is line-buffered on a terminal but **fully buffered (~4–8 KB) when redirected or piped**; an unflushed producer means Godot sees nothing for seconds and then a wall of lines. Per language:

| Language | How to flush |
|---|---|
| Python | `print(..., flush=True)` or `f.flush()` |
| Rust | `writeln!(w, …)?; w.flush()?;` (`stdout()` is line-buffered only on a tty) |
| C / C++ | `fflush(fp)` after each `fprintf`; C++ `std::endl` or `flush()` |
| Go | `w.Flush()` on the `bufio.Writer` |
| Node | `fs.writeSync(fd, line)` or callback discipline |
| Julia | `flush(io)` |
| Fortran | `flush(unit)` (gfortran intrinsic) |

The harness does not wrap producers with `stdbuf` — your flush discipline is your own; you may wrap your own long-lived producer with `stdbuf -oL` as a mitigation, but problem authors should *mandate* the flush in `problem.md` (both shipped examples do).

## Alternative: localhost TCP or UDP socket

`StreamPeerTCP` (or `UDPServer`) in Godot, `poll()`-ed every frame. Fine for Python/Rust/Go/Node backends. Pitfalls:

- **Not universal** — plain C and Fortran have no stdlib sockets; if a problem wants to keep every language eligible, it must not *require* sockets.
- During `STATUS_CONNECTING` you must keep polling every frame or the connect silently dies (godotengine/godot#62001).
- Either process may start first; build in a connect-retry loop with a deadline, and remember the harness kills the whole tree at the time budget — write your sentinel before that.

## Alternative: stdout pipe

Godot 4.2+ has `OS.execute_with_pipe()` returning `{stdio, stderr, pid}` with a non-blocking mode; the workable shape is a reader `Thread` plus `poll()`. Known sharp edges (GH#102340 and friends): argument escaping, buffer growth if you stop draining, confusion between non-blocking reads and partial lines. Viable for an attempt that wants zero files on disk; strictly more work than the file bridge. Note `OS.execute()` (without pipe) **blocks the main thread until exit** — never use it for live streaming.

## What the harness guarantees around your bridge

- Your `run.sh` orchestrates both processes; the harness wraps it in a virtual display when the problem declares a Godot frontend, and kills the entire process tree at `limits.run_s`.
- `$ARENA_GODOT`, `$ARENA_EVIDENCE_DIR`, `$ARENA_RUN_DIR` are exported to your entry script.
- Termination is your responsibility: end with a sentinel your consumer acts on (`{"event": "done"}` in the nbody example; flappy has no bridge and quits on a post-hit timer) so the Godot side quits *before* the budget kills it — a timeout run fails the clean-exit check in most graders.
