# 7. Put E2's brain on the robot

**Goal:** E2's own program runs on the robot and starts by itself at power-on. After this chapter the robot works with no phone.

```mermaid
flowchart LR
    A[Robot is on,<br/>on your Wi-Fi,<br/>has internet] --> B[Put the Gemini key<br/>on the robot]
    B --> C[Run the deploy script]
    C --> D[Start the service<br/>and watch the log]
    D --> E[Check the status page]
    E --> F[Enable at boot]
```

## Before you start

- The robot is on, on your Wi-Fi, and **has internet**. (Gemini and the face models need it.)
- You can log in with SSH ([chapter 4](04-know-your-robot.md)).
- You have a Gemini API key ([chapter 8](08-gemini-and-photos.md)).
- The robot is **standing on a flat surface with space around it**. E2 will move his head and may stand up.

## Step 1. Put the Gemini key on the robot

The key is a secret. It lives **only on the robot**, in a file that only the administrator can read. It never goes in this repository.

```bash
ssh -i ~/.ssh/tonypi_ed25519 pi@<robot-ip>
sudo mkdir -p /etc/tonypi
echo 'GEMINI_API_KEY=PASTE_YOUR_KEY_HERE' | sudo tee /etc/tonypi/gemini.env > /dev/null
sudo chmod 600 /etc/tonypi/gemini.env
exit
```

E2's service file reads this file at start. The factory software can use the same file. See `docs/robot-gemini-setup.md` for how the factory chat was moved from OpenAI to Gemini.

## Step 2. Deploy

From the repository folder on your laptop:

```bash
bash tools/deploy_tony.sh --host pi@<robot-ip>
```

It does four things:

1. **Copies the code safely.** It unpacks into a new folder, flushes it to disk, checks that it compiles, then swaps the folders with one rename. If the power fails at any moment, the robot has the old copy or the new copy, never half of each. The old copy stays as `tony_app.old`.
2. **Downloads the face models once** (two small files from OpenCV's public model collection).
3. **Installs the service file** the same safe way.
4. **Prints how to start it.**

Add `--enable` to start E2 at every power-on. Add `--token <file>` to copy the Google Photos token ([chapter 8](08-gemini-and-photos.md)).

The deploy script does **not** restart E2. That is on purpose, so you choose when the robot moves.

## Step 3. Start it and watch

```bash
ssh -i ~/.ssh/tonypi_ed25519 pi@<robot-ip> "sudo systemctl restart tony.service"
ssh -i ~/.ssh/tonypi_ed25519 pi@<robot-ip> "journalctl -u tony.service -f"
```

Stand clear. After about 20 seconds E2 reads his tilt, looks left and right, then says a short hello. Press `Ctrl+C` to stop watching the log. (The robot keeps running.)

## Step 4. Check the status page

Open this in a browser on your laptop:

```
http://<robot-ip>:9040/status
```

You should see JSON with `"state": "idle"`, a battery section, `"camera_ok": true`, and a `gemini` section with `"errors": 0`. The chat history is at `/transcript`.

## Step 5. Start at every power-on

```bash
bash tools/deploy_tony.sh --host pi@<robot-ip> --enable
```

Then do the real test: shut the robot down cleanly, lay it on its back or front on a clear surface, flip the power switch, and wait about 90 seconds. It should get up, look around and say hello, with no phone.

## What E2 does, and the settings that change it

You change behaviour with **environment variables** in the service. A variable is a named setting. To set one, add a line to `robot/tony.service`, for example `Environment=TONY_SLEEP_AFTER_SECONDS=300`, then deploy again.

| Variable | Default | What it does |
|---|---|---|
| `TONY_SLEEP` | `1` | `0` turns sleep mode off. |
| `TONY_SLEEP_AFTER_SECONDS` | `180` | Quiet time before sleep. |
| `TONY_FOLLOWUP_SECONDS` | `30` | How long a conversation stays open for follow-ups. |
| `TONY_AUTO_GETUP` | `1` | `0` stops him getting up by himself. |
| `TONY_ARMS` | `0` | `1` allows arm gestures. **Test with the robot on its stand first.** |
| `TONY_LEGS` | `0` | `1` allows leg movement. Leave it off. |
| `TONY_SHUTDOWN_ON_EMPTY` | `1` | `0` turns off the clean shutdown at 20 %. |
| `TONY_DANCE` | `0` | `1` turns on the happy dance at wake-up. Needs `TONY_STEP_CM` (below) and the robot on a flat floor. |
| `TONY_STEP_CM` | empty | The distance of ONE run of each walking action, measured with a ruler, for example `forward=2.5,back=2.5,left=2.0,right=2.0`. Use `tools/calibrate_steps.py` to run them one by one. The dance will not start without all four numbers. |
| `TONY_DANCE_MOVES` | `wave=3.6,squat=1.4,stand_slow=1.4,twist=3.9` | The full-body actions to play before the steps, as `name=seconds`. The seconds must be a little longer than the action file. Empty means steps only. |
| `TONY_DANCE_RADIUS_CM` | `5` | The furthest E2 may get from his start in any direction (5 cm each way is a 10 cm square). The dance uses fewer steps if your steps are long. |
| `TONY_VENDOR_SERVICES` | `tonypi.service,joystick.service` | Factory services that E2 stops himself at shutdown (see [chapter 10](10-troubleshooting.md)). |
| `TONY_RUN_SHUTDOWN_MINUTES` | `60` | Minutes from a full battery to the 20 % line. Measure yours, then set it. |
| `TONY_MAY_REMEMBER` | one name | Names he may learn faces for. |
| `GEMINI_TTS_GAIN` | `0.275` | Voice loudness. Raise it to be louder. |
| `ASR_SILENCE_DURATION` | `1.6` | How long a pause ends your turn. |
| `TONY_TEXT_MODEL`, `TONY_TTS_MODEL`, `TONY_TTS_VOICE` | see `config.py` | Which Gemini models and voice. |

All settings are in `robot/tony/config.py`, with a comment for each.

The **personality** is a plain text file, `robot/tony/character.txt`. Open it, change the description, deploy, restart. This is the easiest way to make the robot your own.

## Dances from the app

Tap **Dance**, next to the message box, and choose one. There are four dances with music (about 1 minute each) and a few short moves. They come with the robot.

- Give him clear space. The arms and legs swing widely.
- He starts only when he is idle, standing still and the battery is high enough. If not, the app shows why.
- **STOP** ends the dance and the music.

## The happy dance at wake-up

At wake-up E2 looks left, right and ahead, takes a picture at each, then (if the dance is on) dances on the spot **while he speaks**. The dance uses the robot's own full-body action files, so the arms swing high and the body moves in a natural way. The order is: a wave, a squat and stand-up, a body twist, then one walking step forward, back, left and right. The head sways the whole time. It takes about 18 seconds. Each action runs once and gets its full time, because the robot ignores a new action while one is still running. Our own small arm moves (`TONY_ARMS=1`) were too small to look good, so they stay off. Set `TONY_DANCE_STEPS` higher for more steps. He uses fewer if your steps are long. His greeting then talks about what he saw.

The dance is **off by default** in the code (the service file in this repo turns it on), and it stays safe by design:

- Each step is **one run** of the robot's own walking action. The count is never `0`, so nothing can repeat forever.
- You must **measure** how far one run moves the robot. We do not guess. If the measured steps are long, he uses fewer steps. If even one step is longer than the radius, he does not dance.
- He starts only when he is **upright and still**, and the battery is **35 % or more**.
- After every step he checks his tilt. If he tips, he stops the step, goes to his stand pose and does not dance again for two minutes.
- "Stop" (in the app or by voice) ends the dance at once.

To set it up, with the robot on a **flat floor with half a metre of free space, and you standing beside it**:

1. `python tools/calibrate_steps.py --host <robot-ip> --direction forward` does a dry run that moves nothing. Add `--yes` to run one step. Measure how far he moved. Repeat for `back`, `left` and `right`.
2. Put the four numbers in `TONY_STEP_CM`, set `TONY_DANCE=1`, deploy, and restart E2.

Tip: add `--times 10` to run ten steps at once and divide your measurement by ten. It is more exact. On our robot, on a wood floor, ten forward runs went about 29 cm (2.9 cm each). Ten back runs came back to the start line, but the robot ended turned about 30 degrees. A walking robot drifts, so keep the dance short.

## How E2 looks after his battery

```mermaid
stateDiagram-v2
    [*] --> Normal: switch on (carries on from the saved record)
    Normal --> Low: 30 percent (says so once)
    Low --> Critical: 25 percent (stays still)
    Critical --> ShuttingDown: 20 percent for 60 s
    ShuttingDown --> [*]: says goodbye, saves, powers off
```

Not in the first minute after boot, and never while charging. The 60-second wait stops a short voltage dip, when a motor starts, from causing a shutdown.

**The battery record.** The robot's own battery number is wrong, so E2 counts the minutes he has **run since the last charge**. He saves that count in a file on the robot (`battery_state.json`) every 30 seconds, so a restart or a power-off does not reset it. A restart must not set the estimate back to full, because the pack may be low. So **only a person can say the pack was charged**:

- Say: "I am charged" (or "I charged you", "the battery is full").
- Or tap **Charged** under the gauge in the app.
- Or tap **Set voltage** and type the number on the robot's display, for example 11.5. E2 sets his estimate from it.

If the last run ended with a flat battery, or ended without a clean stop while the estimate was already low, E2 asks at the next wake-up: "Did you charge me? Please say: I am charged." If nobody answers, he powers off again cleanly after about a minute, which protects a pack that is really flat. The app shows "Charge not confirmed" until you tell him.

The estimate is still a guess: 60 minutes from full to the 20 % line. Measure your own run time and set `TONY_RUN_SHUTDOWN_MINUTES`. The first charge ever needs the same word, because a new robot has no record.

## The rules E2 follows about moving

- Only the **head** moves by default.
- He gets up **only** when the robot lies still. If you carry him, the tilt keeps changing, and he waits.
- At most **3 get-up tries in 10 minutes**, then he says so and waits for help.
- He never runs a repeating action.
- The app's **Stop** button, or saying "stop", ends what he is doing.

## Roll back

If a new version misbehaves:

```bash
ssh -i ~/.ssh/tonypi_ed25519 pi@<robot-ip> \
  "cd /home/pi && sudo systemctl stop tony.service && rm -rf tony_app.bad && mv tony_app tony_app.bad && mv tony_app.old tony_app && sudo systemctl start tony.service"
```

## You are done when

- `/status` shows `idle` and `errors: 0`.
- You said "Hello Hiwonder", heard a chime, asked a question, and heard an answer.
- After a power-off and power-on, E2 gets up and greets you with no phone.

Next: [8. Gemini and Google Photos](08-gemini-and-photos.md).
