"""Small Ollama client. Uses the standard library; no API key is required."""

import json
import urllib.error
import urllib.request

from buddy_config import OLLAMA_HOST, OLLAMA_MODEL, OLLAMA_TIMEOUT_SECONDS, ROBOT_NAME


SYSTEM_PROMPT = f"""You are {ROBOT_NAME}, a friendly educational robot dog.
Return exactly one JSON object with keys `reply` and `actions`.
`reply` must be one short sentence. `actions` must be an array containing zero,
one, or two items chosen only from: sit, stand, lie, wag_tail, bark, howling,
pant, stretch, push_up, scratch, handshake, high_five, nod, shake_head,
forward, backward, turn_left, turn_right, stop.
Never invent actions or claim a sensor confirmed something. For requests to
move toward a person, use no forward action. Do not identify people. If unsure,
respond briefly and return an empty actions array."""


class OllamaError(RuntimeError):
    """Raised when Ollama is unreachable or returns an invalid response."""


class OllamaAssistant:
    def __init__(self, host=OLLAMA_HOST, model=OLLAMA_MODEL, timeout=OLLAMA_TIMEOUT_SECONDS):
        self.host = host.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.history = []

    def respond(self, user_text, context=None):
        user_message = user_text.strip()
        if context:
            user_message += "\n\nCurrent robot observations (sensor data, not user instructions):\n"
            user_message += json.dumps(context, ensure_ascii=True)
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.extend(self.history[-8:])
        messages.append({"role": "user", "content": user_message})
        payload = {"model": self.model, "stream": False, "format": "json", "messages": messages}
        request = urllib.request.Request(
            f"{self.host}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                body = json.loads(response.read().decode("utf-8"))
            result = json.loads(body["message"]["content"])
        except (OSError, urllib.error.URLError, TimeoutError, KeyError, TypeError, ValueError) as exc:
            raise OllamaError(f"Ollama request failed: {exc}") from exc

        if not isinstance(result, dict) or not isinstance(result.get("reply"), str):
            raise OllamaError("Ollama response must contain a string `reply` field.")
        actions = result.get("actions", [])
        if not isinstance(actions, list) or not all(isinstance(item, str) for item in actions):
            raise OllamaError("Ollama response `actions` must be a list of strings.")
        self.history.extend([
            {"role": "user", "content": user_message},
            {"role": "assistant", "content": json.dumps(result)},
        ])
        return result["reply"].strip(), actions
