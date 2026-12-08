"""Configuration for the Buddy PiDog companion."""

import os


ROBOT_NAME = os.getenv("BUDDY_NAME", "Buddy")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
OLLAMA_TIMEOUT_SECONDS = float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "25"))

# Conservative starting values. Measure the sensor in your own setup before
# changing these. A close or invalid reading always blocks forward movement.
STOP_DISTANCE_CM = float(os.getenv("BUDDY_STOP_DISTANCE_CM", "18"))
MAX_FORWARD_STEPS = 1
MAX_TURN_STEPS = 1
MAX_ACTIONS_PER_TURN = 2

ENABLE_CAMERA = os.getenv("BUDDY_CAMERA", "1").lower() not in {"0", "false", "no"}
ENABLE_FACE_DETECTION = os.getenv("BUDDY_FACE_DETECTION", "1").lower() not in {"0", "false", "no"}

# The model may select only these semantic actions. Robot commands are mapped
# locally in buddy_controller.py; never execute model-provided Python/code.
ALLOWED_ACTIONS = {
    "sit", "stand", "lie", "wag_tail", "bark", "howling", "pant",
    "stretch", "push_up", "scratch", "handshake", "high_five", "nod",
    "shake_head", "forward", "backward", "turn_left", "turn_right", "stop",
}
