# 7. Put E2's brain on the robot

**Goal:** E2's own program runs on the robot. It starts by itself at power-on. After this chapter, the robot works with no phone.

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
- You have a Gemini API key ([chapter 8](08-gemini-and-photos.md)). Gemini is Google's AI. An API key is a secret code that lets a program use it.
- The robot is **standing on a flat surface with space around it**. E2 will move his head and may stand up.

## Step 1. Put the Gemini key on the robot

The key is a secret. It stays **only on the robot**, in a file that only the administrator can read. Never put it in this repository (the project's shared code folder).

```bash
ssh -i ~/.ssh/tonypi_ed25519 pi@<robot-ip>
sudo mkdir -p /etc/tonypi
echo 'GEMINI_API_KEY=PASTE_YOUR_KEY_HERE' | sudo tee /etc/tonypi/gemini.env > /dev/null
sudo chmod 600 /etc/tonypi/gemini.env
exit
```

A service is a program that runs in the background. E2's service file reads the key file at start. The factory software can use the same file. The factory chat was moved from OpenAI to Gemini. To learn how, see `docs/robot-gemini-setup.md`.

## Add our commands to the factory software (once)

Four files in [`robot-patches/`](../../robot-patches/) add commands to the factory program `/home/pi/TonyPi/RPCServer.py`. E2 needs them to move his head and body, to feel a tilt, to read the motors' voltage and to shut down.

1. Make a copy of `RPCServer.py` first.
2. Paste the files into it in this order: `get-battery.py.txt`, `power-control.py.txt`, `tony-motion.py.txt`, `servo-voltage.py.txt`. The first lines of each file say where.
3. Restart the factory service: `sudo systemctl restart tonypi.service`.

A factory update can remove them.

## Step 2. Deploy

Deploy means to copy the program to the robot and set it up. Run this from the repository folder on your laptop:

```bash
bash tools/deploy_tony.sh --host pi@<robot-ip>
```

The script does four things:

1. **Copies the code safely.** It unpacks the code into a new folder and saves it fully to disk. It checks that the code compiles (has no writing errors). Then it swaps the folders with one rename. If the power fails at any moment, the robot has the old copy or the new copy. It never has half of each. The old copy stays as `tony_app.old`.
2. **Downloads the face models once.** These files help E2 find and know faces. They are two small files from OpenCV's public model collection.
3. **Installs the service file** in the same safe way.
4. **Prints how to start E2.**

Add `--enable` to start E2 at every power-on. Add `--token <file>` to copy the Google Photos token (a sign-in file, see [chapter 8](08-gemini-and-photos.md)).

The deploy script does **not** restart E2. We did this on purpose. You choose when the robot moves.

## Step 3. Start it and watch

```bash
ssh -i ~/.ssh/tonypi_ed25519 pi@<robot-ip> "sudo systemctl restart tony.service"
ssh -i ~/.ssh/tonypi_ed25519 pi@<robot-ip> "journalctl -u tony.service -f"
```

The second command shows the log (the program's record of events). Stand clear of the robot. After about 20 seconds, E2 reads his tilt and looks left and right. Then he says a short hello. Press `Ctrl+C` to stop watching the log. (The robot keeps running.)

## Step 4. Check the status page

Open this in a browser on your laptop:

```
http://<robot-ip>:9040/status
```

You should see JSON (a text format for data). Look for these:

- `"state": "idle"`
- a battery section
- `"camera_ok": true`
- a `gemini` section with `"errors": 0`

The chat history is at `/transcript`.

## Step 5. Start at every power-on

```bash
bash tools/deploy_tony.sh --host pi@<robot-ip> --enable
```

Then do the real test:

1. Shut the robot down cleanly.
2. Lay it on its back or front on a clear surface.
3. Turn on the power switch.
4. Wait about 90 seconds.

It should get up, look around and say hello, with no phone. Answer his hello within 15 seconds and he listens, with no wake word. After that, say a wake word.

## Make him softer or louder

Tap **Volume** at the top of the app. Move the slider, or tap **Soft**, **Normal** or **Loud**. E2 says a short sentence at the new level, so you can hear it. If he is busy, he says it when he is free (up to 30 seconds). The level is the speaker itself, from 10 to 100 percent, and it is kept when E2 restarts.

## Change who he is, from the app

Tap **Character** at the top of the app. You can change:

- **Presenting mode:** quiet and short, for a talk or a customer.
- **Little steps:** now and then one step forward and one back, also when you ask him to walk or come. **Turn this off when he stands on a table.** He cannot see the edge.
- **"Hey E2":** wakes him, as well as "Hello Hiwonder". Turn it off if other talk wakes him.
- **Live voice:** answers in about a second.
- **Voice** and **pitch** (higher sounds smaller).
- **Who he is:** the text that tells Gemini how E2 talks and behaves. **Use built-in** puts the original text back.

The robot keeps the changes. They work from the next sentence, with no new install.

## "Hey E2"

The voice module knows only "Hello Hiwonder". For "Hey E2", put a small speech model on the robot once, then restart E2:

```bash
bash tools/setup_hey_e2.sh --host pi@<robot-ip>
```

It downloads about 90 MB into E2's own data folder. Without it, E2 works as before, and `/status` shows the reason under `hey_e2`.

To cut in while he is talking, say "Hello Hiwonder".

## What E2 does, and the settings that change it

You change what E2 does with **environment variables** in the service. A variable is a named setting. To set one:

1. Add a line to `robot/tony.service`, for example `Environment=TONY_SLEEP_AFTER_SECONDS=300`.
2. Deploy again.

| Variable | Default | What it does |
|---|---|---|
| `TONY_SLEEP` | `1` | `0` turns sleep mode off. |
| `TONY_SLEEP_AFTER_SECONDS` | `180` | Quiet time before sleep. |
| `TONY_FOLLOWUP_SECONDS` | `30` | How long a conversation stays open for your next question. |
| `TONY_AUTO_GETUP` | `1` | `0` means he does not get up by himself. |
| `TONY_ARMS` | `1` | `0` keeps his arms still. |
| `TONY_LEGS` | `1` | `0` keeps his legs still: no sway and no steps. |
| `TONY_HEY_E2` | `1` | `0` turns "Hey E2" off. The app's **"Hey E2"** switch does the same. |
| `TONY_ATTENTION` | `1` | `0` stops him turning his head towards your face while he listens. |
| `TONY_SEARCH` | `1` | `0` stops Gemini searching Google. Searching is free for the first 5,000 a month on a paid account, then costs money. |
| `TONY_LOCATION` | `1` | `0` stops E2 looking up which city he is in. |
| `TONY_STEPS` | `1` | `0` stops the little step forward and back. The app's **Little steps** switch does the same. |
| `TONY_SHUTDOWN_ON_EMPTY` | `1` | `0` turns off the clean shutdown at 20 %. |
| `TONY_DANCE` | `0` | `1` turns on the break dance at wake-up. In this dance he goes down to the floor. So he needs clear, flat space. |
| `TONY_VENDOR_SERVICES` | `tonypi.service,joystick.service` | Factory services that E2 stops himself at shutdown (see [chapter 10](10-troubleshooting.md)). |
| `TONY_RUN_SHUTDOWN_MINUTES` | `60` | Minutes from a full battery to the 20 % line. Measure yours, then set it. |
| `TONY_MAY_REMEMBER` | one name | Names he may learn faces for. |
| `GEMINI_TTS_GAIN` | `0.275` | Voice loudness. Raise it to be louder. |
| `ASR_SILENCE_DURATION` | `1.6` | Turn by turn only: a pause this long (in seconds) ends your turn to speak. |
| `TONY_LIVE` | `1` | `0` turns live conversation off. The app's **Live voice** switch does the same. |
| `TONY_LIVE_SILENCE_MS` | `700` | Live conversation only: a pause this long (in thousandths of a second) ends your turn. |
| `TONY_LIVE_MODEL` | `gemini-live-1` | Which Gemini model holds the live conversation. |
| `TONY_TEXT_MODEL`, `TONY_TTS_MODEL`, `TONY_TTS_VOICE` | see `config.py` | Which Gemini models and voice. |
| `TONY_TTS_STYLE`, `TONY_TTS_PITCH` | a three-year-old, `1.1` | How the voice should sound, and how much higher to play it. |

All settings are in `robot/tony/config.py`, with a comment for each.

The **personality** (how E2 talks and behaves) is a plain text file, `robot/tony/character.txt`. This is the easiest way to make the robot your own.

To let E2 know **who you are**, write a few lines about yourself in a file called `owner.txt` in the top folder of the project. `tools/deploy_tony.sh` copies it to `/home/pi/tony_data/` on the robot. Git ignores the file, so your details are never published. E2 sends these lines to Gemini as part of every conversation, so write only what you are happy to share, including with guests who ask him.

1. Open the file.
2. Change the description.
3. Deploy.
4. Restart.

## Dances from the app

Tap **Dance**, next to the message box. Then choose one. There are four dances with music (about 1 minute each) and a few short moves. They come with the robot.

- Give him clear space. The arms and legs swing widely.
- He starts only when he is not busy, is standing still, and has enough battery. If not, the app shows why.
- **STOP** ends the dance and the music.

## The break dance at wake-up

This dance is **off** unless you set `TONY_DANCE=1`. When it is on, after looking around and waving, E2 dances **while he speaks**, for about 22 seconds:

1. Fast parts with arms and legs together.
2. Floor work: down on his back and up again.

E2 builds the dance on the robot, from the robot's own action files (saved movements). He keeps it in his data folder. The recipe is in `robot/tony/choreography.py`. The factory files are not changed. They are not in this repository.

- Give him **clear, flat space**, on the floor or a large table, away from the edge.
- He starts only when he is upright and still, and the battery is 35 % or more.
- Each part runs **once**. Nothing can repeat.
- A fall stops the dance, and he does not start the floor part.
- **STOP** (in the app or by voice) ends it at once.

## How E2 looks after his battery

```mermaid
stateDiagram-v2
    [*] --> Normal: switch on (carries on from the saved record)
    Normal --> Low: 30 percent (says so once)
    Low --> Critical: 25 percent (stays still)
    Critical --> ShuttingDown: 20 percent for 3 minutes
    ShuttingDown --> [*]: says goodbye, saves, powers off
```

E2 does not shut down in the first minute after boot (start-up). The 3-minute wait gives you time to say "I am charged".

**The charger cable.** Plug it in or pull it out while E2 is standing still, and within a few seconds he says "Yum! I am charging now" or "Okay, my cable is out". He says it when asleep too, but not while presenting. While he knows he is charging, he does not warn or shut down, and he gives some run time back (a guess). He notices only the moment the cable moves. He does not see a cable that was already in when you switched him on.

**The battery record.** The robot's own battery number is wrong. So E2 counts the minutes he has **run since the last charge**. A minute asleep counts less than a minute of talking, and a minute of moving counts more. He saves this count every 30 seconds, in a file on the robot (`battery_state.json`). So a restart or a power-off does not set the estimate back to full.

The motors report a real voltage. If it says the pack is much fuller than the count, E2 raises the count. He never lowers it this way ([design.md](../design.md), Battery). You can also tell him:

- Say: "I am charged" (or "I charged you", "the battery is full").
- Or tap **Charged** under the gauge in the app.
- After charging, tell him. The voltage check is careful, so the count can stay low.
- Or tap **Set voltage** and type the number on the robot's display, for example 11.5. E2 sets his estimate from this number.

Sometimes the last run ended without a clean stop while the estimate was under 70 %. Then E2 asks at the next wake-up: "Did you charge me? Please say: I am charged." The app shows "Charge not confirmed" until you tell him. He does not ask if the motors' voltage has already raised the count.

If the estimate is still at 20 % or lower after the voltage check at switch-on, he does not wake up. He warns you, and powers off cleanly after 3 minutes unless you say "I am charged". This protects a pack that is really flat.

The estimate is still a guess: 60 minutes from full to the 20 % line. Measure your own run time and set `TONY_RUN_SHUTDOWN_MINUTES`. A new robot has no record. So after the first charge, tell him in the same way.

## The rules E2 follows about moving

- When he moves **by himself**, the moves are small: his head, his arms, and a slight sway of the legs. He does this while he talks and in short fidgets. Dances you choose in the app, and the wake-up dance if it is on, are much bigger.
- If he leans or is picked up while moving, he holds still for 30 seconds.
- He gets up **only** when the robot lies still. If you carry him, the tilt keeps changing, so he waits.
- He tries to get up at most **3 times in 10 minutes**. Then he says so and waits for help.
- He never runs a repeating action.
- To end what he is doing, tap the app's **Stop** button or say "stop".

## Roll back

If a new version works badly, go back to the old copy (this is called "roll back"):

```bash
ssh -i ~/.ssh/tonypi_ed25519 pi@<robot-ip> \
  "cd /home/pi && sudo systemctl stop tony.service && rm -rf tony_app.bad && mv tony_app tony_app.bad && mv tony_app.old tony_app && sudo systemctl start tony.service"
```

## You are done when

- `/status` shows `idle` and `errors: 0`.
- You said "Hello Hiwonder", heard a chime, asked a question, and heard an answer.
- After a power-off and power-on, E2 gets up and greets you with no phone.

Next: [8. Gemini and Google Photos](08-gemini-and-photos.md).
