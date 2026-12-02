extends Node2D

@export var fog_speed: float = 10.0

@onready var Nieblas1: Node2D = $Nieblas1
@onready var Nieblas2: Node2D = $Nieblas2

const FOG_WIDTH: float = 4224.0

func _process(delta: float) -> void:
	Nieblas1.position.x -= fog_speed * delta
	Nieblas2.position.x -= fog_speed * delta

	if Nieblas1.position.x <= -FOG_WIDTH:
		Nieblas1.position.x += FOG_WIDTH * 2

	if Nieblas2.position.x <= -FOG_WIDTH:
		Nieblas2.position.x += FOG_WIDTH * 2
