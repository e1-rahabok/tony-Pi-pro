# Known limitations and roadmap

This page lists what E2 does not do well yet, and what we plan to do about it. The problems in the factory robot are in [issues.md](issues.md). The security limits are in [security.md](security.md).

## Known limitations

| Limit | What it means | Plan |
|---|---|---|
| **The battery estimate is partly a guess.** | E2 counts each minute by what he is doing (see [design.md](design.md), Battery). Only the weight for "asleep" (0.25) comes from display readings. The weights for waiting (0.7), chatting (1.0) and moving (1.7) are guesses. The estimate can run a few points fast or slow. Your typed voltage corrects it each time. | Measure the awake weights (R1 below). |
| **He cannot tell that he is charged or plugged in.** | On the cable his count still goes down. If nobody says "I am charged", he shuts down with a full pack. | Needs a real battery sensor (hardware). |
| **Nothing works without the internet.** | With no network, or a weak Wi-Fi signal, he does not answer. He only says that he cannot reach the network. He has no light or screen for it. | A light or a sound for "no network" that is always there is the most that can be done on this hardware. |
| **His Wi-Fi is outdated and weak.** | Wi-Fi 5 with one small antenna. The router can hear him faintly, so he must be near it or near an access point. | Keep him near one. A USB Wi-Fi adapter might help (not tried, [issues.md](issues.md) M22). |
| **He can stay on a far access point.** | In a home with several, his signal can be weak while a stronger one is near. | Move to a stronger access point by himself when the signal is weak (R17). |
| **The camera picture is soft.** | E2 can misjudge what he sees. The camera has no focus setting in software, so focus is in the lens. | Adjust or replace the lens (R6). |
| **To cut in you must say the wake word.** | His microphone hears his own speaker, about 140 times louder than a quiet room. The echo canceller in the sound system is not enough. | A microphone away from the speaker (hardware). |
| **He remembers little of each chat.** | One short sentence per conversation, the last five. | Enough for now. |
| **His head turns a short way.** | The limits in the factory motion file allow about 22 degrees sideways and 13 degrees up. | Raise the limits (R7). |
| **A voltage reading is only good at rest.** | The pack's voltage drops while the motors work, so a reading taken during a dance is too low. The app's curve is for a resting pack. | Read the display while E2 is asleep or waiting. |

## Roadmap

Priority is low, medium or high.

| # | Item | Priority | Notes |
|---|---|---|---|
| R1 | **Measure the awake battery weights.** | Low | Needs one test with the robot, about 25 minutes (see below). Until then the estimate stays as it is. Movement while he talks may make it run a little high. |
| R6 | **A sharper camera.** | Medium | Turn the lens to focus if it can turn, or replace the camera. |
| R17 | **Pick the stronger access point.** When his signal is weak and the same Wi-Fi is much stronger on another access point, he joins that one. | Medium | |
| R7 | **Turn his head further.** | Low | One line in the factory motion file on the robot (`robot-patches/tony-motion.py.txt`). |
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
