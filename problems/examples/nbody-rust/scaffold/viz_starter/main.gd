# godotArena viz_starter — Godot 4.7 ONLY.
#
# This file targets Godot 4.7 / GDScript. Do NOT use Godot 3 APIs:
#   File -> FileAccess, export var -> @export, onready var -> @onready,
#   KinematicBody2D -> CharacterBody2D, instance() -> instantiate(),
#   connect("sig", self, "m") -> sig.connect(m)
# Migration reference: https://docs.godotengine.org/en/stable/tutorials/migrating/upgrading_to_godot_4.html
#
# Wired-in behavior (keep or adapt):
#   - When $ARENA_EVIDENCE_DIR is set, screenshots are saved there at
#     CAPTURE_FRAMES; when $ARENA_AUTOCLOSE=1 the app quits after the last one.
#   - The demo scene below renders five colored boxes so the capture pipeline
#     is visibly exercised. Replace it with your visualization.
#
# Bridge hint (backend -> Godot), recommended default — see docs/bridge-patterns.md:
#   your backend appends complete lines to a file and flushes every frame; poll it:
#     var f := FileAccess.open(path, FileAccess.READ)
#     f.seek(last_offset); while f.get_position() < f.get_length(): var line := f.get_line() ...
extends Node3D

const CAPTURE_FRAMES: Array[int] = [30, 90, 150]

var _frame := 0
var _evidence_dir := ""
var _autoclose := false
var _next_capture := 0

func _ready() -> void:
	_evidence_dir = OS.get_environment("ARENA_EVIDENCE_DIR")
	_autoclose = OS.get_environment("ARENA_AUTOCLOSE") == "1"
	_build_demo_scene()

func _build_demo_scene() -> void:
	var cam := Camera3D.new()
	add_child(cam)
	cam.position = Vector3(0.0, 1.4, 4.5)
	cam.look_at(Vector3.ZERO)

	var light := DirectionalLight3D.new()
	light.rotation_degrees = Vector3(-45.0, 30.0, 0.0)
	add_child(light)

	for i in range(5):
		var mesh := MeshInstance3D.new()
		var box := BoxMesh.new()
		box.size = Vector3(0.6, 0.6, 0.6)
		var mat := StandardMaterial3D.new()
		mat.albedo_color = Color.from_hsv(float(i) / 5.0, 0.7, 0.9)
		box.material = mat
		mesh.mesh = box
		add_child(mesh)
		mesh.position = Vector3(float(i) - 2.0, sin(float(i) * 1.2) * 0.3, 0.0)

func _process(_delta: float) -> void:
	if _evidence_dir == "":
		return
	_frame += 1
	if _next_capture < CAPTURE_FRAMES.size() and _frame >= CAPTURE_FRAMES[_next_capture]:
		_capture("frame_%03d" % _frame)
		_next_capture += 1
		if _next_capture == CAPTURE_FRAMES.size() and _autoclose:
			get_tree().quit()

func _capture(tag: String) -> void:
	var img := get_viewport().get_texture().get_image()
	img.save_png(_evidence_dir.path_join("shot_" + tag + ".png"))
