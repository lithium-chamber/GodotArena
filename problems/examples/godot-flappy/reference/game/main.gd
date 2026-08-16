# godot-flappy reference — Godot 4.7 ONLY (see AGENTS.md rule 3 for the 3.x traps).
#
# Determinism: every rule of motion is integrated in _physics_process with the
# constants below; the demo bot reads only positions; nothing consults the
# wall clock. Two demo runs emit identical events.jsonl.
#
# Demo mode (`-- --demo`): the bot chases the next unpassed gap center with a
# deadband and a reaction delay; after the last pipe it stops flapping, so the
# run always ends in exactly one hit and the game quits by itself.
extends Node2D

const GRAVITY := 1500.0
const FLAP_VY := -430.0
const PIPE_SPEED := 190.0
const PIPE_SPACING := 260.0
const PIPE_W := 78.0
const GAP_H := 165.0
const BIRD_X := 240.0
const BIRD_R := 16.0
const PLAY_W := 960.0
const PLAY_H := 540.0
const GROUND_H := 40.0

const GAP_CENTERS := [190.0, 330.0, 240.0, 380.0, 210.0, 300.0, 350.0, 260.0,
	310.0, 200.0, 340.0, 280.0]

const BOT_DEADBAND := 20.0
const BOT_REACTION_TICKS := 4
const DEAD_HOLD_TICKS := 30

const ST_PLAY := 0
const ST_DEAD := 1

var bird_y := PLAY_H * 0.45
var bird_vy := 0.0
var tick := 0
var state := ST_PLAY
var dead_ticks := 0
var pipes: Array[Dictionary] = []
var demo := false
var score := 0
var _ev: FileAccess
var _shot_pending := false
var _shots := 0
var _bot_last_tick := -BOT_REACTION_TICKS

var _label: Label

func _ready() -> void:
	demo = "--demo" in OS.get_cmdline_user_args()
	var first_left := PLAY_W + 80.0
	for i in range(GAP_CENTERS.size()):
		pipes.append({"left": first_left + PIPE_SPACING * float(i), "center": GAP_CENTERS[i], "scored": false})
	_label = Label.new()
	_label.position = Vector2(16.0, 10.0)
	_label.add_theme_font_size_override("font_size", 30)
	add_child(_label)
	if demo:
		var ev_dir := OS.get_environment("ARENA_EVIDENCE_DIR")
		_ev = FileAccess.open(ev_dir.path_join("events.jsonl"), FileAccess.WRITE)

func _physics_process(_delta: float) -> void:
	tick += 1
	if state == ST_PLAY:
		_step_play()
	else:
		dead_ticks += 1
		if dead_ticks >= DEAD_HOLD_TICKS:
			_finish()
	queue_redraw()

func _step_play() -> void:
	if demo:
		if tick - _bot_last_tick >= BOT_REACTION_TICKS and _bot_wants_flap():
			_flap()
	elif Input.is_action_just_pressed("ui_accept"):
		_flap()

	bird_vy += GRAVITY / 60.0
	bird_y += bird_vy / 60.0
	if bird_y < BIRD_R:
		bird_y = BIRD_R
		bird_vy = 0.0

	for p in pipes:
		p.left -= PIPE_SPEED / 60.0
		if not p.scored and p.left + PIPE_W < BIRD_X - BIRD_R:
			p.scored = true
			score += 1
			_emit({"t": tick, "event": "score", "value": score - 1})
			if _shots == 0:
				_shot_pending = true
		if _hits_pipe(p):
			_die()
			return
	if bird_y + BIRD_R >= PLAY_H - GROUND_H:
		_die()

func _bot_wants_flap() -> bool:
	for p in pipes:
		if not p.scored and p.left + PIPE_W >= BIRD_X - BIRD_R:
			return bird_y > p.center + BOT_DEADBAND
	return false

func _process(_delta: float) -> void:
	if _shot_pending:
		_shot_pending = false
		_capture("mid" if state == ST_PLAY else "hit")

func _flap() -> void:
	bird_vy = FLAP_VY
	_bot_last_tick = tick
	_emit({"t": tick, "event": "flap"})

func _hits_pipe(p: Dictionary) -> bool:
	if BIRD_X + BIRD_R <= p.left or BIRD_X - BIRD_R >= p.left + PIPE_W:
		return false
	var half := GAP_H * 0.5
	return bird_y - BIRD_R < p.center - half or bird_y + BIRD_R > p.center + half

func _die() -> void:
	state = ST_DEAD
	dead_ticks = 0
	_emit({"t": tick, "event": "hit"})
	_shot_pending = true

func _finish() -> void:
	if _ev != null:
		_ev.close()
	get_tree().quit()

func _emit(obj: Dictionary) -> void:
	if _ev == null:
		return
	_ev.store_line(JSON.stringify(obj))
	_ev.flush()

func _capture(tag: String) -> void:
	var dir := OS.get_environment("ARENA_EVIDENCE_DIR")
	if dir == "":
		return
	_shots += 1
	var img := get_viewport().get_texture().get_image()
	img.save_png(dir.path_join("shot_" + tag + ".png"))

func _draw() -> void:
	draw_rect(Rect2(0.0, 0.0, PLAY_W, PLAY_H), Color(0.42, 0.65, 0.94))
	draw_rect(Rect2(0.0, PLAY_H - GROUND_H, PLAY_W, GROUND_H), Color(0.35, 0.6, 0.3))
	var pipe_col := Color(0.24, 0.66, 0.32)
	var half := GAP_H * 0.5
	for p in pipes:
		if p.left <= PLAY_W and p.left + PIPE_W >= 0.0:
			draw_rect(Rect2(p.left, 0.0, PIPE_W, p.center - half), pipe_col)
			draw_rect(Rect2(p.left, p.center + half, PIPE_W, PLAY_H - GROUND_H - (p.center + half)), pipe_col)
	draw_circle(Vector2(BIRD_X, bird_y), BIRD_R, Color(1.0, 0.83, 0.2))
	draw_circle(Vector2(BIRD_X + 6.0, bird_y - 4.0), 3.5, Color(0.1, 0.1, 0.1))
	_label.text = str(score) if state == ST_PLAY else str(score) + "  -  hit"
