# E2 (TonyPi Pro): project instructions

E2 is the owner's Hiwonder TonyPi Pro humanoid robot (Raspberry Pi 5). It acts by itself: it gets up at power-on, looks around, talks with Google Gemini, and looks after its own battery. The Android app is an optional dashboard. The owner's phone is an Honor Magic V3 (foldable, Android 17), and the app is installed from a file (sideloaded).

## Read these first

1. `docs/README.md`: the map of all documents.
2. `docs/design.md`: how E2 and the app are designed, and the rules they follow.
3. `docs/robot-interfaces.md`: the robot's network protocol, checked on the real robot.
4. `docs/testing.md`: the automated tests and the manual plan for the real robot.
5. `docs/glossary.md`: the words to use. One word for one thing (for example "joined" and "address given", never just "connected").
6. `docs/issues.md`: known problems in the factory software, and what we did about each. `docs/roadmap.md`: what E2 does not do well yet. `docs/security.md`: what is exposed.
7. `docs/guide/README.md`: the public step-by-step guide. **Keep it in step with the code** when behaviour, screens or setup change.

## Build, test, deploy

| Task | Command |
|---|---|
| Test the app's logic | `./gradlew :core:test` |
| Build the app | `./gradlew :app:assembleDebug` (set `JAVA_HOME` to Android Studio's `jbr` folder) |
| Test everything, install, push | `python tools/qa.py --release` (see `docs/testing.md`; the `e2-qa` agent runs and judges it) |
| Test E2's program | `python robot/tests/test_tony.py` |
| Try the app with no robot | `python tools/fake_robot.py --bind 127.0.0.1` and `python tools/fake_e2.py` |
| Put E2 on the robot | `bash tools/deploy_tony.sh --host pi@<robot-ip>`, then `sudo systemctl restart tony.service` on the robot |

The Gradle project is at the repository root: `:core` (Kotlin with no Android code) and `:app` (Jetpack Compose). E2's program is in `robot/tony/`.

## Rules

- **Commit directly to `main`, then push. Every time.** No pull requests. The owner is the only user. Merge any other branch into `main`.
- **Write down every bug**, also our own, in `docs/issues.md`: what went wrong, how we know, and how to avoid it. Details for a private report to the robot's maker (serial number, addresses, logs) go in `private/`, which git ignores, and to the owner's Google Drive. Never to GitHub.
- **Commit author:** `Iwan Ang <iwan.ang@gmail.com>`.
- **Keep private details out of the repository.** This covers code, tests, docs, screenshots and commit messages. The repository is public.
  - Never commit keys, tokens or passwords of any kind.
  - Never commit the names of the owner's Wi-Fi networks or phone hotspot. Use `Home_Wifi_Name` and `Phone_Hotspot`.
  - Never commit real IP or MAC addresses, or the robot's serial number. Use `192.168.1.x`.
  - Never commit E2's Google address, photos from the robot's camera, recordings, chat history, or folder names that hold the owner's user name. The commit author line is the only place the owner's email appears.
  - Look at every screenshot before you commit it. Take them from the pretend robot when you can.
  - Run `bash tools/check_private.sh --all` before you push. A git hook runs it on every commit (`bash tools/check_private.sh --install` sets it up). The owner's own private words go in the ignored file `.private-words`.
  - Never copy the factory software's source code into the repository. Describe it in your own words.
  - The full rules and the reasons are in `docs/security.md`.
- **Safety first: this controls a physical robot.**
  - Never loop an action. The repeat count is never `0`, because the robot keeps going if the connection drops.
  - Keep the Stop button and the heartbeat as described in `docs/design.md`.
  - Test new movement with the robot on its stand, feet off the ground.
  - E2's small moves on the spot (head, arms, a slight leg sway, one little step forward and back) need no approval, but check he is on the floor before the step runs. Ask before anything bigger, or a new leg move: someone should be near.
  - Never send Shutdown or Reboot to the real robot unless the owner is at the robot.
- **The robot's ports have no password.** The owner accepted this for a home network.
- **The robot's address changes.** Use discovery (UDP port 9027) or ask. Do not hard-code one.
- **The owner finds typing long answers hard.** Ask open questions in the chat as a short list, each with a suggested default. When a decision is delegated ("you decide"), decide, say why, and say so.
- **Say what you chose** at the end of each piece of work, so the owner can redirect you.
- **Times:** use Singapore time (UTC+8) when you give a time. The robot has no clock chip, so its logs can be hours wrong until the network sets the time. Say which clock you used.

## Writing

- Write documents and on-screen text in simple English for a global reader: short sentences, no idioms, no jargon without an explanation.
- Do not write like an AI assistant. No filler openings, no buzzwords, no "it is worth noting".
- Documents describe how things are **now**. No dates, no "we added on", no history. Put a fact in the one document where it belongs and link to it from elsewhere.

## Changes to the robot

- The factory software stays as it is. Our small changes to it are kept as text in `robot-patches/` and described in `docs/robot-interfaces.md`.
- Deploys are atomic (`tools/deploy_tony.sh`). Never update the robot's operating system.
- Ask the owner before changing anything on the robot that is not E2's own folder.
- The robot is reachable over SSH on the owner's Wi-Fi. Restarting the factory service (`sudo systemctl restart tonypi.service`) disconnects any app for about 10 seconds.
