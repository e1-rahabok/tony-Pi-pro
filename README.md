# E2: an AI companion built on a Hiwonder TonyPi Pro

E2 is a small humanoid robot (a Hiwonder TonyPi Pro with a Raspberry Pi 5) that acts like a real robot. You switch it on. It gets up by itself, looks around, says something short and funny, and starts to listen. It talks with you using Google Gemini, remembers people, looks after its own battery, and saves photos to its own Google Photos account. It does not need a phone or a controller.

An Android app is included. It is an optional dashboard: live camera, battery and health, and a chat view that shows what the robot heard and said.

![The app's first screen](docs/guide/img/connect-screen.png)

## Before you buy

**The camera is too poor for photos and video. It is a basic 640×480 camera with no focus setting in software. E2 also misjudges what he sees. If this is your main purpose, do not buy.**

**E2 needs the internet to hear, think and talk. With no network, or a weak Wi-Fi signal, he does not answer. He says that he cannot reach the network, but he has no light or screen that shows it.**

**Its Wi-Fi is outdated and weak. It is Wi-Fi 5 with one small antenna: no Wi-Fi 6, 6E or 7. It needs to be near your router or an access point.**

Other limits are in [Safety and limits](docs/guide/11-safety-and-limits.md).

## Build one yourself

The guide starts from zero. You do not need to know Android programming, and you do not need to use Claude or any AI coding tool. It has diagrams and real screenshots.

**Start here: [docs/guide/README.md](docs/guide/README.md)**

| Chapter | About |
|---|---|
| [0. The goal, and what we changed](docs/guide/00-goal-and-changes.md) | Why it is a "real robot", and every change to the robot and the app |
| [1. The big picture](docs/guide/01-big-picture.md) | The parts, and a glossary |
| [2. Prepare your computer](docs/guide/02-prepare-your-computer.md) | Install the tools |
| [3. Prepare your phone](docs/guide/03-prepare-your-phone.md) | Developer mode and adb |
| [4. Know your robot](docs/guide/04-know-your-robot.md) | Hardware, ports, SSH |
| [5. Build and install the app](docs/guide/05-build-the-app.md) | Three commands |
| [6. Try it without a robot](docs/guide/06-run-without-a-robot.md) | A pretend robot for safe testing |
| [7. Put E2's brain on the robot](docs/guide/07-e2-on-the-robot.md) | Deploy, settings, start at power-on |
| [8. Gemini and Google Photos](docs/guide/08-gemini-and-photos.md) | Key, billing, photo upload |
| [9. Make the app fit your phone](docs/guide/09-customise-for-your-phone.md) | Other phones, tablets, foldables |
| [10. When things go wrong](docs/guide/10-troubleshooting.md) | Real problems, with causes |
| [11. Safety and limits](docs/guide/11-safety-and-limits.md) | What is and is not tested |
| [Security](docs/security.md) | What is open, where the secrets are, what we did not check |
| [12. Optional: Claude Code](docs/guide/12-using-claude-code.md) | Let an AI assistant write commands |
| [13. Wi-Fi at different places](docs/guide/13-venue-wifi.md) | Hotel, office and home with one robot |

## What is in this repository

| Folder | Contents |
|---|---|
| `app/` | The Android app (Kotlin, Jetpack Compose) |
| `core/` | The app's logic without any Android code, with unit tests |
| `robot/tony/` | E2's own program (Python) that runs on the robot |
| `robot-patches/` | Small changes to the factory software, as text (the factory source is not copied here) |
| `tools/` | Scripts: deploy to the robot, one-command tests, set up "Hey E2", a pretend robot, a pretend E2, a read-only robot probe, Google sign-in |
| `docs/guide/` | The step-by-step guide |
| `docs/*.md` | Reference: design, robot protocol, [Google Gemini](docs/gemini.md), tests, known issues, security, roadmap, glossary |

## Rules

- No API keys, tokens or passwords in this repository. The Gemini key lives only on the robot.
- The robot's network ports have no password. This is accepted for a home network. See [chapter 11](docs/guide/11-safety-and-limits.md) before you use it anywhere else.
- Never run an action that repeats forever on the robot.
