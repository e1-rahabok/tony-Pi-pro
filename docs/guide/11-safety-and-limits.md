# 11. Safety and what we have not verified

**Goal:** know what can go wrong, what protects you, and what has not been tested.

## You are controlling a real machine

A TonyPi Pro has strong little motors, called **servos**. A fall can break a servo. A pinched finger hurts. Read this page before you test movement.

### Rules we follow

1. **Put the robot on its stand, feet off the ground, for any test that can move it.** Do this for every new motion.
2. **Never run an action that repeats forever.** An action with a repeat count of `0` keeps going if the phone drops its link. The app and E2 never send it.
3. **Keep the Stop button in reach.** In the app it is always at the bottom of the screen. Saying "stop" also works.
4. **Watch the first run of any new move.** E2 moves his head, arms and legs a little by himself. `TONY_ARMS=0` or `TONY_LEGS=0` turns a part off. The break dance needs `TONY_DANCE=1` and clear space ([chapter 7](07-e2-on-the-robot.md)). Test it on a flat floor with space around it, with you beside the robot.
5. **Keep it away from edges.** A robot on a table can walk or fall off.
6. **Do not switch it off at the power switch while it runs.** Use the app's **Shut down**, or `sudo poweroff` over SSH (typing commands on the robot from your computer). Wait for the lights to go out.
7. **Charge with the robot switched off.**

### What protects the robot

```mermaid
flowchart LR
    subgraph Robot["On the robot (works with no phone)"]
        A[Clean shutdown<br/>at 20 percent]
        B[Get-up limited to<br/>3 tries per 10 minutes]
        C[Only gets up when<br/>lying still]
        D[Small moves only,<br/>limited on the robot]
        E[Safe updates:<br/>old or new, never half]
    end
    subgraph App["In the app"]
        F[Stop always visible]
        G[Stops modes when the<br/>screen locks]
        H[Asks before shutdown]
    end
```

## Network security

A **port** is a numbered door for network messages. None of the robot's ports has a password. This is how the factory software works. We did not add one. [security.md](../security.md) lists what is open, where the secrets are, and what we did not check.

- At home, anyone on your Wi-Fi can see the camera and give the robot commands.
- On a hotel, office or conference network, other guests may be able to do the same.
- Never forward these ports to the internet. (Forwarding lets people outside your network reach them.)
- If you use the robot in a public place, use your own phone's hotspot (Wi-Fi shared by your phone). Or use a small travel router that only you use.

The robot's camera and microphone are also in the room. Tell people nearby. Do not use it where recording is not allowed.

## Privacy

- Audio and camera pictures are sent to Google (Gemini, Google's AI) to be understood. Read Google's terms for the API you use. (An API is a way for one program to use a service.) [security.md](../security.md) lists everything that leaves the robot.
- Faces are matched **on the robot**. E2 only learns a face for names on the `TONY_MAY_REMEMBER` list, and only when the person agrees.
- The photo permission is "add only". The robot cannot read your library.

## What is verified, and what is not

We tested things in three ways:

- with unit tests (small automatic code tests) on a laptop,
- with the pretend robot,
- on the real robot.

| Feature | Unit tests | Pretend robot | Real robot |
|---|---|---|---|
| Find the robot, connect, video | yes | yes | yes |
| Chat by voice with Gemini | n/a | n/a | yes |
| Live conversation | yes | n/a | yes |
| "Hey E2" | yes | n/a | yes |
| Charger cable seen | yes | n/a | yes |
| Correcting the battery count from the motor voltage | yes | n/a | **not yet recorded** |
| Weak access point | yes | n/a | **not yet recorded** |
| Saved sentence or beeps with no network | yes | n/a | **not yet recorded** |
| Typed message to E2 | yes | yes | yes |
| Get up from lying (power-on) | yes | n/a | yes (face down, and on back) |
| Head gestures | yes | n/a | yes |
| Wake-up greeting | yes | n/a | yes |
| Google Photos upload | n/a | n/a | yes (test image) |
| Battery estimate (weights, typed voltage) | yes | n/a | **works; only the asleep weight is measured. The awake weights are guesses** |
| Clean shutdown steps | yes | yes | **ran to the end twice. The robot stopped answering 23 s and 6 s after the command, with the slow factory services stopped. The last boot's log was not read** |
| Sleep after 3 quiet minutes, wake | yes | partly | **he fell asleep on the real robot. Waking was not checked again** |
| 30-second follow-up without the wake word | yes | n/a | **not yet watched on the robot** |
| Break dance at wake-up (fast passages, then the floor) | yes (recipe, limits, fall, stop) | n/a | **ran on the real robot, on a wood floor: fast passages, down on his back and up again** |
| Arms, legs and head while talking, and waving | yes | n/a | **ran on the real robot, on the floor. The tilt stayed well inside the limit** |
| Face enrolment (teaching him a face) | partly | no | **not run** |
| Foldable half-fold postures | no | no | **not run** |
| Narrow (folded) layout | no | no | **not looked at** |
| Wi-Fi setup for a new place (five steps, kinds, watchdog) | yes | partly (pretend robot) | **saved networks and priorities set on the robot, and the watchdog runs. Seeking has run on the robot, including a real drop. The repair has not run on a real failure** |
| History and the Health view | yes | yes | yes (real data on the phone) |
| A custom second wake word | no | no | **tried, did not work** |

In this table, **n/a** means that the test does not apply. The **watchdog** is a part of E2 that keeps checking the Wi-Fi.

If a row says "not yet", treat the feature as untested. Test it yourself, with the robot on its stand.

## Known limits

- **You take turns.** He does not hear you while he talks. Say "Hello Hiwonder" to stop him. Typed messages, and speech when live voice cannot connect, are slower.
- **The battery estimate is a guess.** We have not measured the 60 minutes from full to the 20 % line. The motors' voltage can only correct it upwards. You can say the pack is charged, or give the display voltage.
- **Charging has no indicator and no limit.** Nothing tells you when the pack is full. Nothing stops the charge at about 90 %. Use the display voltage and your own timing ([issues](../issues.md), M17).
- **He sees the charger cable only when it moves.** He notices the voltage jump as the cable goes in or out, while he is standing still and quiet. A cable that was already in at switch-on is not seen, and a jump while he is moving or talking can be missed. Then say "I am charged" or tap **Charged** in the app. He still does not know when the pack is full.
- **His voice has a daily limit.** Google allows each speech model only so many sentences a day. When both are used up, he cannot say new sentences until the next day in Google's time (about 3 or 4 pm in Singapore). He says so from a saved sentence, or beeps. Live conversation still works.
  The app shows a yellow line at the top while this lasts, with the time his voice comes back.
- **He needs the internet.** With no network, or a weak Wi-Fi signal, he cannot hear, think or talk. He says so from a sentence saved on the robot, when you say his wake word and again every 3 minutes (only once while presenting). Before he has saved that sentence, on a new robot, he gives two sad beeps instead. He has no light or screen that shows the problem.
- **His Wi-Fi is outdated and weak.** The Raspberry Pi 5 has Wi-Fi 5 (from 2013) with one small antenna, on 2.4 and 5 GHz. It cannot use 6 GHz, Wi-Fi 6, 6E or 7. The router can hear him faintly even when he hears it well, so keep him near the router or an access point. In a home with several access points he can end up on a far one. He moves to a much stronger one by himself when he is idle; if not, move him nearer to one, or switch him off and on ([issues](../issues.md), M22).
- **The camera is poor.** The camera is too poor for photos and video. It is a basic 640×480 camera with no focus setting in software. E2 also misjudges what he sees. If this is your main purpose, do not buy. ([issues](../issues.md), M21).
- **The power switch is hidden.** The sensor cables lie over it. Find it before you need it. Move the cables gently, so that you do not pull a connector ([issues](../issues.md), M20).
- **Noisy rooms** make it harder for him to understand speech. A closer microphone is the real fix.
- **The robot has no clock chip** (a part that keeps the time when power is off). Its time is wrong until it joins a network.
- **Only one program can use the camera.** While E2 runs, he owns it, so the factory camera modes cannot use it at the same time.
- **One robot.** The app has no list of robots and no accounts.

## You are done when

- You have read the rules.
- You know which features have not been run on a real robot.

Next: [12. Optional: building with Claude Code](12-using-claude-code.md).
