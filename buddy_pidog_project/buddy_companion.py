#!/usr/bin/env python3
"""Interactive Ollama-first PiDog companion with local motion safeguards.

Run on the Raspberry Pi after installing SunFounder PiDog and Vilib. Use
`--dry-run` on a computer without robot hardware to inspect safe action routing.
"""

import argparse
import json
import sys

from buddy_ai import OllamaAssistant, OllamaError
from buddy_config import ENABLE_CAMERA, ENABLE_FACE_DETECTION, ROBOT_NAME, STOP_DISTANCE_CM
from buddy_controller import BuddyController


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Do not initialize PiDog hardware.")
    parser.add_argument("--no-camera", action="store_true", help="Skip Vilib camera setup.")
    parser.add_argument("--once", metavar="TEXT", help="Handle one typed request and exit.")
    return parser.parse_args()


def open_hardware(disable_camera=False):
    from pidog import Pidog

    dog = Pidog()
    vilib = None
    camera_on = ENABLE_CAMERA and not disable_camera
    if camera_on:
        from vilib import Vilib

        vilib = Vilib
        vilib.camera_start(vflip=False, hflip=False)
        if ENABLE_FACE_DETECTION:
            vilib.human_detect_switch(True)
    return dog, vilib


def read_observations(dog, vilib):
    context = {"safety_note": "Never move toward a person. Range stop threshold applies locally."}
    try:
        context["distance_cm"] = float(dog.ultrasonic.read_distance())
    except Exception as exc:  # A sensor failure must not disable the local forward guard.
        context["distance_cm"] = None
        context["distance_error"] = type(exc).__name__
    if vilib is not None:
        try:
            params = vilib.detect_obj_parameter
            context["face_present"] = int(params.get("human_n", 0) or 0) > 0
        except Exception:
            context["face_present"] = False
    return context


def main():
    args = parse_args()
    dog = vilib = None
    dry_run = args.dry_run
    try:
        if not dry_run:
            dog, vilib = open_hardware(args.no_camera)
        assistant = OllamaAssistant()
        controller = BuddyController(dog, dry_run=dry_run)
        print(f"{ROBOT_NAME} is ready. Ollama model: {assistant.model}. Type 'quit' to stop.")
        while True:
            try:
                request_text = args.once if args.once is not None else input("You> ").strip()
            except EOFError:
                break
            if not request_text:
                if args.once is not None:
                    break
                continue
            if request_text.lower() in {"quit", "exit", "stop program"}:
                break

            context = read_observations(dog, vilib) if not dry_run else {"dry_run": True}
            reply = "I couldn't reach my AI service, so I will stay still."
            actions = []
            try:
                reply, actions = assistant.respond(request_text, context)
            except OllamaError as exc:
                print(f"AI unavailable: {exc}", file=sys.stderr)
            executed, rejected = controller.apply(
                actions,
                context.get("distance_cm"),
                person_present=context.get("face_present", False),
            )
            print(f"{ROBOT_NAME}> {reply}")
            if rejected:
                print("Safety/policy rejected: " + ", ".join(rejected))
            print("Executed: " + (", ".join(executed) if executed else "none"))
            if not dry_run and hasattr(dog, "wait_all_done"):
                dog.wait_all_done()
            if args.once is not None:
                break
        return 0
    except KeyboardInterrupt:
        print("\nStopping Buddy.")
        return 130
    except (ImportError, RuntimeError) as exc:
        print(f"Startup failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if dog is not None:
            try:
                dog.body_stop()
                dog.close()
            except Exception as exc:
                print(f"Hardware cleanup warning: {exc}", file=sys.stderr)
        if vilib is not None:
            try:
                vilib.camera_close()
            except Exception as exc:
                print(f"Camera cleanup warning: {exc}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
