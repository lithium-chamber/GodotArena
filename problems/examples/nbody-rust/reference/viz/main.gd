# nbody reference viz — Godot 4.7 ONLY (AGENTS.md rule 3 for the 3.x traps).
#
# Consumes the solver's JSONL stream (file-poll bridge, docs/bridge-patterns.md):
# parses the whole file up front, then replays it frame by frame with trails,
# captures two screenshots into $ARENA_EVIDENCE_DIR, and quits at the end.
extends Node2D

const SCALE := 150.0
const CENTER := Vector2(480.0, 250.0)
const COLORS := [Color(1.0, 0.55, 0.3), Color(0.4, 0.8, 1.0), Color(0.75, 0.55, 1.0)]

var frames: Array = []
var trails: Array[PackedVector2Array] = []
var idx := 0
var _shots := 0

var _hud: Label

func _ready() -> void:
	_hud = Label.new()
	_hud.position = Vector2(12.0, 8.0)
	_hud.add_theme_font_size_override("font_size", 18)
	add_child(_hud)

	var path := OS.get_environment("ARENA_STREAM_FILE")
	if path == "":
		_push_error_quit("ARENA_STREAM_FILE not set")
		return
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		_push_error_quit("cannot open stream: " + path)
		return
	while not f.eof_reached():
		var line := f.get_line().strip_edges()
		if line == "":
			continue
		var obj = JSON.parse_string(line)
		if obj == null or not obj is Dictionary:
			continue
		if obj.get("event", "") == "done":
			break
		if obj.get("bodies") != null:
			frames.append(obj)
	f.close()
	if frames.is_empty():
		_push_error_quit("stream contains no frames")
		return
	trails.resize(3)
	queue_redraw()

func _process(_delta: float) -> void:
	if frames.is_empty():
		return
	idx += 1
	var i := mini(idx, frames.size() - 1)
	for b in range(3):
		var p = frames[i]["bodies"][b]
		trails[b].append(CENTER + SCALE * Vector2(float(p[0]), -float(p[1])))
	if idx == frames.size() / 2 and _shots == 0:
		_capture("half")
	if idx >= frames.size() - 1:
		if _shots < 2:
			_capture("final")
		get_tree().quit()
		return
	queue_redraw()

func _draw() -> void:
	draw_rect(Rect2(0.0, 0.0, 960.0, 540.0), Color(0.06, 0.07, 0.11))
	for b in range(3):
		if trails[b].size() >= 2:
			draw_polyline(trails[b], COLORS[b].darkened(0.45), 2.0)
	if not frames.is_empty():
		var i := mini(idx, frames.size() - 1)
		var fr = frames[i]
		for b in range(3):
			var p = fr["bodies"][b]
			draw_circle(CENTER + SCALE * Vector2(float(p[0]), -float(p[1])), 9.0, COLORS[b])
		_hud.text = "t=%.3f   E=%.6f   (%d/%d frames)" % [float(fr["t"]), float(fr["e"]), i + 1, frames.size()]

func _capture(tag: String) -> void:
	_shots += 1
	var dir := OS.get_environment("ARENA_EVIDENCE_DIR")
	if dir == "":
		return
	var img := get_viewport().get_texture().get_image()
	img.save_png(dir.path_join("shot_" + tag + ".png"))

func _push_error_quit(why: String) -> void:
	push_error(why)
	_hud.text = "error: " + why
	get_tree().quit(1)
