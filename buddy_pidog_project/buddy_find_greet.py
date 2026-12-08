#!/usr/bin/env python3
"""Buddy: find a red ball, greet a nearby person, and describe the scene.

Save this file in ~/pidog/examples beside SunFounder's voice_active_dog.py.
It builds on their Ollama voice assistant and ball-tracking examples.
"""

import os
import time
from dotenv import load_dotenv

from pidog.llm import Ollama as LLM
from pidog.tts import Piper
from vilib import Vilib

from voice_active_dog import VoiceActiveDog


load_dotenv()

# Ollama may run on the Pi itself (localhost) or another computer on your LAN.
OLLAMA_IP = os.getenv("OLLAMA_HOST")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL")

NAME = "Buddy"
TOO_CLOSE_CM = 15
FIND_WIDTH = 280
FIND_TIMEOUT_SECONDS = 60
CAMERA_CENTER_X = 320
HEAD_YAW_LIMIT = 70

WAKE_WORD = [f"hey {NAME.lower()}"]

llm = LLM(ip=OLLAMA_IP, model=OLLAMA_MODEL)
tts = Piper(model="en_US-ryan-low")


INSTRUCTIONS = """
You are Buddy, a friendly SunFounder PiDog robot dog.

Your camera can provide a current image. Describe only things you can see in
that image. If asked what is nearby or what the surroundings look like, give
two short sentences and say when something is unclear. Do not guess identities,
intentions, or details outside the image.

When asked to find the red ball, use the exact action `find red ball` and say
briefly that you are starting the search. The program will perform the search
and report its result. Do not add other movement actions to that request.

For all other requests, choose only from these actions:
forward, backward, lie, stand, sit, bark, bark harder, pant, howling,
wag tail, stretch, push up, scratch, handshake, high five, lick hand,
shake head, relax neck, nod, think, recall, head down, fluster, surprise.

Always respond in this exact format:
RESPONSE_TEXT
ACTIONS: action one, action two

Keep replies friendly and concise. Never claim the robot moved, found
something, or detected a person unless the program or camera confirms it.
"""


class BuddyFindGreet(VoiceActiveDog):
    """SunFounder voice assistant with a scripted red-ball search action."""

    def init_pidog(self):
        super().init_pidog()
        self.search_result = ""

    def on_start(self):
        super().on_start()
        # The VoiceAssistant camera path is enabled by WITH_IMAGE below.
        # Vilib supplies the color/person detections used by this project.
        Vilib.color_detect_switch(True)
        Vilib.human_detect_switch(True)

    def parse_response(self, text):
        """Run our custom search action, then let PiDog handle normal actions."""
        response_text, marker, action_text = text.strip().partition("ACTIONS:")
        actions = [a.strip().lower() for a in action_text.split(",") if a.strip()]

        if "find red ball" in actions:
            # The base action worker is in THINK state while the model responds,
            # so this bounded local routine can safely control the servos here.
            self.search_result = self.find_red_ball()
            actions = [a for a in actions if a != "find red ball"]
            if self.search_result:
                response_text = f"{response_text.strip()} {self.search_result}".strip()

        # ActionFlow expects at least one action so it can leave THINK state.
        if actions:
            self.action_flow.add_action(*actions)
        else:
            self.action_flow.add_action("stop")

        return response_text.strip()

    def find_red_ball(self):
        """Search with Vilib color tracking; use PiDog for all robot movement."""
        dog = self.dog
        deadline = time.monotonic() + FIND_TIMEOUT_SECONDS
        yaw = 0
        scan_direction = 1
        last_scan = 0.0
        last_target_seen = time.monotonic()

        dog.body_stop()
        dog.do_action("stand", speed=55)
        dog.wait_all_done()
        dog.rgb_strip.set_mode("breath", "cyan", bps=1)

        while time.monotonic() < deadline:
            distance = float(dog.ultrasonic.read_distance())
            params = Vilib.detect_obj_parameter
            target_width = int(params.get("color_w", 0) or 0)
            target_x = int(params.get("color_x", CAMERA_CENTER_X) or CAMERA_CENTER_X)
            person_count = int(params.get("human_n", 0) or 0)

            if target_width >= FIND_WIDTH:
                dog.body_stop()
                dog.rgb_strip.set_mode("breath", "green", bps=1)
                dog.do_action("wag_tail", step_count=4, speed=75)
                dog.wait_all_done()
                if person_count > 0:
                    return "I found the red ball. Hello there! Want me to describe what I see?"
                return "I found the red ball and wagged my tail. Say, describe the surroundings, to hear what I see."

            # A valid close reading stops movement before another step.
            if 1 < distance < TOO_CLOSE_CM:
                dog.body_stop()
                dog.rgb_strip.set_mode("bark", "red", bps=2)
                dog.speak("single_bark_1", volume=65)
                return (
                    f"I stopped because an obstacle is about {distance:.0f} "
                    "centimeters ahead. Please clear the path and ask me to try again."
                )

            if target_width > 0:
                last_target_seen = time.monotonic()
                offset_x = target_x - CAMERA_CENTER_X

                # Pan the head toward the target, following SunFounder's ball
                # tracking example. Keep the head inside its safe angle range.
                if offset_x > 15 and yaw > -HEAD_YAW_LIMIT:
                    yaw = max(-HEAD_YAW_LIMIT, yaw - 2)
                elif offset_x < -15 and yaw < HEAD_YAW_LIMIT:
                    yaw = min(HEAD_YAW_LIMIT, yaw + 2)
                dog.head_move([[yaw, 0, 0]], immediately=True, speed=70)

                # Move only when the ball is roughly centered and the range
                # sensor reports a valid, clear path.
                if abs(offset_x) <= 45 and distance >= TOO_CLOSE_CM and dog.is_legs_done():
                    dog.do_action("forward", step_count=1, speed=45)
                    dog.wait_legs_done()
                elif abs(yaw) >= 55 and dog.is_legs_done():
                    # Turn the body a small step, then recenter the head.
                    dog.do_action("turn_right" if yaw < 0 else "turn_left", step_count=1, speed=45)
                    dog.wait_legs_done()
                    yaw = 0
                continue

            # No target in view: slowly scan with the head. If it has not seen
            # the ball for a while, rotate the body a small step and scan again.
            now = time.monotonic()
            if now - last_scan >= 0.7:
                yaw += 18 * scan_direction
                if yaw >= HEAD_YAW_LIMIT or yaw <= -HEAD_YAW_LIMIT:
                    yaw = max(-HEAD_YAW_LIMIT, min(HEAD_YAW_LIMIT, yaw))
                    scan_direction *= -1
                dog.head_move([[yaw, 0, 0]], immediately=True, speed=55)
                last_scan = now

            if now - last_target_seen > 8 and dog.is_legs_done():
                dog.do_action("turn_right", step_count=1, speed=40)
                dog.wait_legs_done()
                yaw = 0
                last_target_seen = time.monotonic()

            time.sleep(0.08)

        dog.body_stop()
        dog.rgb_strip.set_mode("breath", "yellow", bps=0.7)
        return "I did not find the red ball yet. Please move it into my camera view and try again."

    def on_stop(self):
        try:
            Vilib.color_detect_switch(False)
            Vilib.human_detect_switch(False)
        finally:
            super().on_stop()


def main():
    assistant = BuddyFindGreet(
        llm,
        name=NAME,
        too_close=TOO_CLOSE_CM,
        with_image=True,
        stt_language="en-us",
        tts=tts,
        keyboard_enable=True,
        wake_enable=True,
        wake_word=WAKE_WORD,
        answer_on_wake="Hi there! I'm Buddy.",
        welcome=f"Hi, I'm {NAME}. Say 'Hey Buddy' to wake me up.",
        instructions=INSTRUCTIONS,
        disable_think=True,
    )
    assistant.run()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nBuddy stopped by the user.")
    finally:
        Vilib.camera_close()
