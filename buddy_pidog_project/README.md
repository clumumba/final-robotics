# Buddy PiDog Companion

This starter project connects typed requests to a local Ollama model and maps
its action suggestions through a local Python allowlist. PiDog hardware handles
movement and ultrasonic range sensing; Vilib optionally reports whether a
person is visible. The first milestone intentionally uses keyboard input so
hardware control and safety can be validated before adding speech recognition.

## Files

- `buddy_companion.py` — interactive entry point and device lifecycle.
- `buddy_ai.py` — Ollama `/api/chat` client using Python's standard library.
- `buddy_controller.py` — action allowlist, distance guard, and fixed PiDog calls.
- `buddy_config.py` — environment-based settings and conservative limits.

## Requirements

1. A calibrated PiDog with a working ultrasonic sensor. Confirm the PiDog
   hardware version matches the Raspberry Pi model.
2. SunFounder `robot-hat`, `pidog`, and `vilib` installed using the current
   official setup instructions.
3. Ollama reachable on the Pi or a trusted local computer, with a model pulled.
   The default is `llama3.2:3b`; set `OLLAMA_MODEL` to the exact installed model.

## Run without robot hardware

```bash
python3 buddy_companion.py --dry-run --no-camera
```

Ollama must still be reachable for AI-generated replies. `--dry-run` skips all
PiDog imports and prints the actions the local policy would route.

## Run on PiDog

```bash
python3 buddy_companion.py
```

For a single request:

```bash
python3 buddy_companion.py --once "Sit and wag your tail"
```

If Ollama runs on another computer, put its LAN endpoint in `OLLAMA_HOST`, for
example `http://192.168.1.20:11434`. Keep the service on a trusted network.

## Configuration

Set environment variables before launching:

- `OLLAMA_HOST` — defaults to `http://localhost:11434`.
- `OLLAMA_MODEL` — defaults to `llama3.2:3b`.
- `BUDDY_STOP_DISTANCE_CM` — forward movement is blocked below this distance;
  defaults to 18 cm. Calibrate from measured sensor behavior.
- `BUDDY_CAMERA=0` — disable camera startup.
- `BUDDY_FACE_DETECTION=0` — skip Vilib face detection.

## Safety behavior

- Model output is data only; it is never evaluated as Python or shell code.
- Only listed actions are accepted, with a maximum of two per reply.
- Forward movement is one step and is rejected for missing, invalid, or close
  range readings. Use a clear, flat test area and keep a person at the power/stop
  control during motion tests.
- The model is instructed not to move toward people. Face detection is treated
  only as a present/not-present signal and does not identify anyone.
- On exit, the script commands a stop and closes the camera and PiDog handles.

The distance threshold and movement speed are unvalidated starting values, not
certified safety limits. Test stationary sensing first, then test one action at
a time with the robot supported and supervised.

## Next milestones

1. Record sensor readings and tune the stop threshold on the actual floor.
2. Add the Vosk/Piper voice pipeline after typed interaction is stable.
3. Add a dedicated Vilib color-detection behavior for red-ball search.
4. Add a ROS 2 interface only if the project rubric needs topics/services.
5. Collect repeated-run success, response time, and stop-distance results for
   the report and presentation. Do not report unmeasured results.
