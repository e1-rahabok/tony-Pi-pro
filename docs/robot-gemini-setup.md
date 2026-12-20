# Robot setup: Gemini instead of OpenAI

English mode runs entirely on Google Gemini. No OpenAI service is used. This document holds no secrets; the Gemini key lives only on the robot.

It is mostly about the **factory chat**, which we moved from OpenAI to Gemini. E2's own program uses the same key, and also `gemini-live-1` for live conversation and a spare speech model ([gemini.md](gemini.md)).

## What runs on Gemini

| Function | Model |
|---|---|
| Language model and vision (image understanding) | `gemini-3.5-flash-lite` |
| Speech recognition (microphone to text) | `gemini-3.5-flash-lite`, audio input |
| Speech output (text to voice) | E2: `gemini-3.8-flash-lite-tts`, voice Leda. The factory chat keeps its own setting |

`gemini-2.5-flash` is no longer available to new keys. Use the models above.

## Where things are on the robot

| Item | Location |
|---|---|
| Gemini API key | `/etc/tonypi/gemini.env`, owner root, mode 600, one line `GEMINI_API_KEY=...` |
| Loads the key into the service | `/etc/systemd/system/tonypi.service.d/gemini.conf` (`EnvironmentFile=/etc/tonypi/gemini.env`) |
| Robot config | `~/embodied_intelligence/common/config.py`. English mode points at Gemini. The key lines are empty strings (kept so the vendor app's key setter still matches). The environment key overrides anything it writes. |
| Speech code | `~/embodied_intelligence/common/google_speech.py`: `GeminiASRAdapter` and `GeminiTTS` |
| Agent wiring | `~/embodied_intelligence/agents_router/router_agent.py`, English branch of `RouterAgent.init()` |
| Standalone test | `~/large_models/gemini_demo.py` |

The language and vision calls use Gemini's OpenAI-compatible endpoint (`https://generativelanguage.googleapis.com/v1beta/openai/`) through the vendor's existing client class. Speech recognition and speech output call Gemini's native API directly.

## Voice hardware

The WonderEcho Pro appears as two devices. One is a USB sound card (ALSA card 2, also set as `AUDIODEV` in the service). The other is a CH340 serial port at `/dev/ttyUSB0`, which carries the wake-word signal. All the robot's code that uses the module expects `/dev/ttyUSB0`.

## Volume

These settings are for the factory chat. E2's own gain is 0.275.

- Speaker mixer: `amixer -c 2 sset Speaker 75%`.
- Gemini's voice is scaled down in software by `GEMINI_TTS_GAIN` (default `0.25`, about 12 dB quieter) because it is louder than the vendor's built-in recorded prompts. Change the default in `google_speech.py`, or set `GEMINI_TTS_GAIN` in the service environment, then restart the service.

## Operating it

- The service imports the agent code at startup, so **restart it after any code or config change**: `sudo systemctl restart tonypi.service`. It is back in about 10 to 15 seconds and drops connected apps.
- Rotate the key: edit `/etc/tonypi/gemini.env` with sudo, then restart the service.
- Test the robot interface without the app: send the JSON-RPC method `echo` to port 9030 (see `robot-interfaces.md`). Load chat mode with `LoadFunc(13)`, `StartFunc`, then send `Heartbeat` every 2 to 3 seconds, and finish with `StopFunc` and `UnloadFunc`.
- The agent does not print conversations to the service journal, so the journal cannot be used to check what was said.

## Checked on the robot

- Wake word, speech recognition, Gemini answers and speech output work end to end in chat mode (13).
- The key survives a service restart and a full reboot.

## Not checked, and leftovers

- Modes 14 to 18 have not been run. Only chat (13) has.
- Leftover OpenAI code outside the main path: the web search in `embodied_intelligence_course/llm_sensor.py`, the `large_models/openai_*` demos, and the OpenRouter line in `large_models/config.py`. The vendor app's key screen still shows OpenAI labels.
- The vendor's recorded prompts ("I'm here", "I'm ready", and so on) are fixed files made with an OpenAI voice. They do not call OpenAI at run time. They could be regenerated with Gemini's voice for one consistent voice.
- The robot-side changes are committed in `~/embodied_intelligence` on the robot (commit `134bcc4`, not pushed to its server). They are not copied into this repository, because that repository must not hold robot files or keys.
