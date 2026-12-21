# Known limitations and roadmap

This page lists what E2 does not do well yet, and what we plan to do about it. The problems in the factory robot are in [issues.md](issues.md). The security limits are in [security.md](security.md).

## Known limitations

| Limit | What it means | Plan |
|---|---|---|
| **The battery estimate is partly a guess.** | E2 counts each minute by what he is doing (see [design.md](design.md), Battery). Only the weight for "asleep" (0.25) comes from display readings. The weights for waiting (0.7), chatting (1.0) and moving (1.7) are guesses. The estimate can run a few points fast or slow. The motors' voltage or your typed voltage corrects it. | Measure the awake weights (R1 below). |
| **He sees the cable only when it moves.** | A cable that is already in at switch-on is not seen, and he does not know when the pack is full. | Check the motor voltage against the display over a full charge. |
| **He does not say when the Gemini credit is gone.** | With no credit left (error 402) he is silent. Only the app shows an error. | Say it from a saved sentence, and show it in the app. |
| **Nothing works without the internet.** | With no network, or a weak Wi-Fi signal, he does not answer. He only says that he cannot reach the network. He has no light or screen for it. | A light or a sound for "no network" that is always there is the most that can be done on this hardware. |
| **His Wi-Fi is outdated and weak.** | Wi-Fi 5 with one small antenna. The router can hear him faintly, so he must be near it or near an access point. | Keep him near one. A USB Wi-Fi adapter might help (not tried, [issues.md](issues.md) M22). |
| **The camera picture is soft.** | E2 can misjudge what he sees. The camera has no focus setting in software, so focus is in the lens. | Adjust or replace the lens (R6). |
| **To cut in you must say "Hello Hiwonder".** | "Hey E2" does not work while he talks. His microphone hears his own speaker, about 140 times louder than a quiet room. The echo canceller in the sound system is not enough. | A microphone away from the speaker (hardware). |
| **He remembers little of each chat.** | One short sentence per conversation, the last five. | Enough for now. |
| **His head turns a short way.** | About 22 degrees sideways and 13 degrees up. The limits are in our motion patch and in E2's program. | Raise the limits (R7). |
| **A voltage reading is only good at rest.** | The pack's voltage drops while the motors work, so a reading taken during a dance is too low. The app's curve is for a resting pack. | Read the display while E2 is asleep or waiting. |
| **His voice has a daily limit.** | Each speech model makes only so many sentences a day. With both used up he says no new sentences. | Live conversation still works. See [gemini.md](gemini.md). |
| **The spare speech model ends.** | Google switches `gemini-3.1-flash-tts-preview` off on 30 January 2027. | Choose another spare (`TONY_TTS_FALLBACK_MODEL`). |

## Roadmap

Priority is low, medium or high.

| # | Item | Priority | Notes |
|---|---|---|---|
| R1 | **Measure the awake battery weights.** | Low | Needs one test with the robot, about 25 minutes (see below). Until then the estimate stays as it is. Movement while he talks may make it run a little high. |
| R6 | **A sharper camera.** | Medium | Turn the lens barrel by hand while `python tools/focus_meter.py` shows the sharpness number. Stop at the highest number. If the lens cannot turn, replace the camera. |
| R7 | **Turn his head further.** | Low | Change the limits in our motion patch (`robot-patches/tony-motion.py.txt`) and in `robot/tony/` (`motion.py`, `main.py`). |
| R9 | **Timers and reminders.** "Remind me to call Ben at 3." | High | He waves and tells you when it is time. |
| R10 | **Lists and quick notes.** "Add milk to my list." | High | He reads them back, and the app shows them. |
| R11 | **Details on your phone.** "Send me that." | Medium | He says it briefly and puts the full answer, with links, in the app. |
| R12 | **Talk helper.** Your notes pasted in the app. | High | He introduces you, answers the audience from the notes and warns you before your time ends. |
| R13 | **Your calendar.** "What is my next meeting?" | Medium | Needs you to sign in to the calendar. |
| R14 | **Morning briefing.** Weather, your reminders, news you care about. | Low | After R9 and R10. |
| R15 | **Teacher.** Quizzes and stories for visitors. | Low | An instruction change. |
| R16 | **Break buddy.** "Stretch with me!" every hour. | Low | A small addition. |

### R1: how to measure the awake weights

1. Let E2 sleep. Read the voltage on the robot's display and note the time.
2. Wake him. Talk with him and let him move on the spot for 15 minutes.
3. Let him fall asleep (3 quiet minutes). Wait 2 more minutes so the voltage settles.
4. Read the display again and note the time.
5. Type both readings into the app (Battery, Set voltage) while he sleeps. The history keeps each one with the state he was in.

The drop between the two readings, less the asleep part, gives the cost of 15 awake minutes. Repeat once with mostly talking and once with mostly moving to separate the two weights. The display moves in steps of 0.1 V, about 4 points on the curve, so one run is a rough answer. Three runs are better.
