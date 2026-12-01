extends Node2D

@export var fog_speed: float = 8.0

func _process(delta: float) -> void:
	position.x += fog_speed * delta
