# 11. Safety and what we have not verified

**Goal:** know what can go wrong, what protects you, and what has not been tested.

## You are controlling a real machine

A TonyPi Pro has strong little motors. A fall can break a servo. A pinched finger hurts. Read this page before you test movement.

### Rules we follow

1. **Put the robot on its stand, feet off the ground, for any test that can move it.** Do this for every new motion.
2. **Never run an action that repeats forever.** An action with a repeat count of `0` keeps going if the phone drops. The app and E2 never send it.
3. **Keep the Stop button in reach.** In the app it is always at the bottom of the screen. Saying "stop" also works.
4. **Test arms and legs last.** E2 moves only the **head** by default. Arms need `TONY_ARMS=1`. Legs need `TONY_LEGS=1`. Both are off. The happy dance (walking steps) needs `TONY_DANCE=1` and measured step lengths ([chapter 7](07-e2-on-the-robot.md)). Test it on a flat floor with space around it, with you beside the robot.
5. **Keep it away from edges.** A robot that stands on a table can walk or fall off.
6. **Do not switch it off at the power switch while it runs.** Use the app's **Shut down**, or `sudo poweroff` over SSH. Wait for the lights to go out.
7. **Charge with the robot switched off.**

### What protects the robot

```mermaid
flowchart LR
    subgraph Robot["On the robot (works with no phone)"]
        A[Clean shutdown<br/>at 20 percent]
        B[Get-up limited to<br/>3 tries per 10 minutes]
        C[Only gets up when<br/>lying still]
        D[Head-only moves<br/>by default]
        E[Safe updates:<br/>old or new, never half]
    end
    subgraph App["In the app"]
        F[Stop always visible]
        G[Stops modes when the<br/>screen locks]
        H[Asks before shutdown]
    end
```

## Network security

None of the robot's ports has a password. This is how the factory software works. We did not add one. The full list of what is open, where the secrets are, and what we did not check is in [security.md](../security.md).

- At home, anyone on your Wi-Fi can read the camera and give the robot commands.
- On a hotel, office or conference network, other guests may be able to do the same.
- Never forward these ports to the internet.
- If you use the robot in a public place, use your own phone's hotspot, or a small travel router that only you use.

The robot's camera and microphone are also in the room. Tell people nearby. Do not use it where recording is not allowed.

## Privacy

- Audio and camera pictures are sent to Google (Gemini) to be understood. Read Google's terms for the API you use.
- Faces are matched **on the robot**. E2 only learns a face for names on the `TONY_MAY_REMEMBER` list, and only when the person agrees.
- The photo permission is "add only". The robot cannot read your library.

## What is verified, and what is not

We tested things in three ways: with unit tests on a laptop, with the pretend robot, and on the real robot.

| Feature | Unit tests | Pretend robot | Real robot |
|---|---|---|---|
| Find the robot, connect, video | yes | yes | yes |
| Chat by voice with Gemini | n/a | n/a | yes |
| Typed message to E2 | yes | yes | yes |
| Get up from lying (power-on) | yes | n/a | yes (face down, and on back) |
| Head gestures | yes | n/a | yes |
| Wake-up greeting | yes | n/a | yes |
| Google Photos upload | n/a | n/a | yes (test image) |
| Battery estimate (weights, typed voltage) | yes | n/a | **works; only the asleep weight is measured. The awake weights are guesses** |
| Clean shutdown steps | yes | yes | **ran to the end twice. The robot stopped answering 23 s and 6 s after the command, with the slow factory services stopped. The last boot's log was not read** |
| Sleep after 3 quiet minutes, wake | yes | partly | **he fell asleep on the real robot. Waking was not re-checked** |
| 30-second follow-up without the wake word | yes | n/a | **not yet watched on the robot** |
| Happy dance (wave, squat, twist, four single steps, head sway) | yes (planner, limits, stop, tilt) | n/a | **ran on the real robot: finished, stayed upright, no error. Forward and back measured (2.9 cm); left and right not re-measured** |
| Arms and legs (single gestures) | no | no | **never run** |
| Face enrolment | partly | no | **not run** |
| Foldable half-fold postures | no | no | **not run** |
| Narrow (folded) layout | no | no | **not looked at** |
| Wi-Fi setup for a new place (five steps, kinds, watchdog) | yes | partly (pretend robot) | **saved networks and priorities set on the robot, and the watchdog runs. The seeking and the repair have not run on a real failure** |
| History and the Health view | yes | yes | yes (real data on the phone) |
| A custom second wake word | no | no | **tried, did not work** |

If a row says "not yet", treat the feature as untested. Test it yourself, with the robot on its stand.

## Known limits

- **Replies take 5 to 7 seconds.** The voice is a turn-by-turn exchange, not a live call.
- **The battery estimate is a guess.** The 60 minutes from full to the 20 % line is not measured. A person says when the pack is charged or gives the display voltage.
- **Charging has no indicator and no limit.** Nothing tells you when the pack is full, and nothing stops the charge at about 90 %. Use the display voltage and your own timing ([issues](../issues.md), M17).
- **Noisy rooms** hurt recognition. A closer microphone is the real fix.
- **The robot has no clock chip.** Its time is wrong until it joins a network.
- **The factory software owns the camera mode.** E2 reads frames from it. If the factory software stops, so does E2's camera.
- **One robot.** The app has no list of robots and no accounts.

## You are done when

- You have read the rules.
- You know which features have not been run on a real robot.

Next: [12. Optional: building with Claude Code](12-using-claude-code.md).
