"""Local policy and PiDog hardware adapter."""

import math

from buddy_config import (
    ALLOWED_ACTIONS,
    MAX_ACTIONS_PER_TURN,
    MAX_FORWARD_STEPS,
    MAX_TURN_STEPS,
    STOP_DISTANCE_CM,
)


class BuddyController:
    """Validates model suggestions, then maps them to fixed PiDog calls."""

    def __init__(self, dog, dry_run=False):
        self.dog = dog
        self.dry_run = dry_run

    @staticmethod
    def valid_distance(value):
        try:
            distance = float(value)
        except (TypeError, ValueError):
            return None
        if not math.isfinite(distance) or distance <= 0 or distance > 500:
            return None
        return distance

    def apply(self, suggested_actions, distance_cm=None, person_present=False):
        """Execute safe actions; return (executed, rejected) for logging."""
        executed, rejected = [], []
        if not isinstance(suggested_actions, list):
            return executed, ["invalid_action_list"]

        # Deduplicate and cap model output before any hardware call.
        candidates = []
        for item in suggested_actions:
            action = item.strip().lower() if isinstance(item, str) else ""
            if action not in ALLOWED_ACTIONS:
                rejected.append(action or "invalid_action")
            elif action not in candidates:
                candidates.append(action)
        if len(candidates) > MAX_ACTIONS_PER_TURN:
            rejected.extend(candidates[MAX_ACTIONS_PER_TURN:])
            candidates = candidates[:MAX_ACTIONS_PER_TURN]

        for action in candidates:
            if action == "forward":
                if person_present:
                    rejected.append("forward_blocked_while_person_visible")
                    self._stop()
                    continue
                distance = self.valid_distance(distance_cm)
                if distance is None or distance < STOP_DISTANCE_CM:
                    rejected.append("forward_blocked_by_range_or_invalid_reading")
                    self._stop()
                    continue
                self._run(action, lambda: self.dog.do_action("forward", step_count=MAX_FORWARD_STEPS, speed=40))
            elif action in {"backward", "turn_left", "turn_right"}:
                steps = MAX_TURN_STEPS if action.startswith("turn_") else MAX_FORWARD_STEPS
                self._run(action, lambda a=action, n=steps: self.dog.do_action(a, step_count=n, speed=40))
            elif action == "stop":
                self._stop()
            elif action in {"sit", "stand", "lie", "wag_tail", "stretch", "push_up", "scratch", "handshake", "high_five", "nod", "shake_head", "pant", "howling"}:
                self._run(action, lambda a=action: self.dog.do_action(a, speed=55))
            elif action == "bark":
                self._run(action, lambda: self.dog.speak("single_bark_1", volume=60))
            executed.append(action)
        return executed, rejected

    def _run(self, label, operation):
        if self.dry_run:
            print(f"[DRY RUN] {label}")
            return
        operation()

    def _stop(self):
        if self.dry_run:
            print("[DRY RUN] stop")
        else:
            self.dog.body_stop()
