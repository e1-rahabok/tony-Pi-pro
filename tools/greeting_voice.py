#!/usr/bin/env python3
"""Make sound files of greetings in E2's own voice. It runs on the robot, where the Gemini key is, and moves nothing.

Usage, on the robot:  python3 greeting_voice.py GREETINGS_FILE OUTPUT_FOLDER
with E2's settings in the environment and /home/pi/tony_app on PYTHONPATH.
Each line of GREETINGS_FILE is "name|sentence". It writes OUTPUT_FOLDER/name.wav."""
import os, sys, wave

from tony import config, gemini


def main(source, target):
    os.makedirs(target, exist_ok=True)
    with open(source, encoding="utf-8") as f:
        lines = [line.strip().split("|", 1) for line in f if "|" in line]
    for name, text in lines:
        pcm = b"".join(gemini.synthesize(text))
        with wave.open(os.path.join(target, name + ".wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(config.TTS_RATE)
            w.writeframes(pcm)
        print("%s: %.1f s" % (name, len(pcm) / 2 / config.TTS_RATE))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
