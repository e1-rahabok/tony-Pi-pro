# 10. When things go wrong

**Goal:** find your problem in the list, learn the cause, and fix it.

Every row below is a problem we really had. Where we know the cause, we say so. Where we only have a good guess, we say that too.

## How to look for the cause

```mermaid
flowchart TD
    A[Something is wrong] --> B{Does the robot<br/>answer a ping?}
    B -->|No| C[Power, battery, Wi-Fi.<br/>See section 1]
    B -->|Yes| D{Does the status<br/>page open?<br/>robot-ip:9040/status}
    D -->|No| E[E2 is not running.<br/>See section 2]
    D -->|Yes| F{Does he answer<br/>a spoken question?}
    F -->|No| G[Voice problem.<br/>See section 3]
    F -->|Yes| H[Look at the app.<br/>See section 4]
```

Three commands help in most cases:

```bash
ping <robot-ip>
ssh -i ~/.ssh/tonypi_ed25519 pi@<robot-ip> "journalctl -u tony.service -n 40 --no-pager"
ssh -i ~/.ssh/tonypi_ed25519 pi@<robot-ip> "vcgencmd get_throttled"     # 0x0 = power is fine
```

## 1. The robot is not reachable

| Symptom | Cause | Fix |
|---|---|---|
| No answer to ping, no lights | The battery is flat or the switch is off. | Charge it with the robot **switched off**. Then switch on. |
| Switched on, but not on your Wi-Fi, though the lights are on | The robot joined a network but got **no IPv4 address** (the Wi-Fi step "address given" failed), or the factory `wifi.service` forced a fresh join that the router refused. | Plug in a network cable and find the robot with discovery. Open the app's **Wi-Fi** screen: it names the first step that failed. See [chapter 13](13-venue-wifi.md) and [the Wi-Fi investigation](../wifi-investigation.md). |
| Pings answer, but **30 to 70 % are lost**, and connections time out | Wi-Fi trouble. We found the robot's Wi-Fi driver cannot answer an "802.11v transition" request that a mesh router sends. The robot then drops for a few seconds and joins again. | In your router's settings, turn off **802.11v / band steering / Smart Connect** for this network, or give the robot its own network name. A network cable is the most reliable link. |
| It worked, then the address changed | The router gave it a new IP address. | Find it again with `python tools/probe_robot.py --discover`. Better: reserve a fixed address for it in your router. |
| `Host key verification failed` on SSH | The address now belongs to another device, or the robot's key changed. | Check with discovery that it is the robot. Then run SSH once with `-o StrictHostKeyChecking=accept-new`, or remove the old line with `ssh-keygen -R <ip>`. |
| `Connection refused` on SSH right after switch-on | The robot is still starting. | Wait 60 seconds. |

The robot's **display voltage** can be low while the app shows a high percentage. The app shows an estimate. It counts run time since the last charge. It is only as good as the last time someone said "I am charged" or typed the display voltage. See section 5.

## 2. E2 is not running

| Symptom | Cause | Fix |
|---|---|---|
| `/status` does not open | The service is stopped or crashed. | `sudo systemctl status tony.service` and `journalctl -u tony.service -n 80`. Restart with `sudo systemctl restart tony.service`. |
| After a deploy nothing changed | The deploy does not restart E2. | Restart it. |
| It starts, then the log shows a Python error | A missing library or a typo in a changed file. | Read the last lines of the log. Roll back ([chapter 7](07-e2-on-the-robot.md)). |
| The app says "robot connected, but E2's own software is not running" | The factory software answers, but port 9040 does not. | Same as the first row. |

## 3. Voice problems

| Symptom | Cause | Fix |
|---|---|---|
| Nothing happens when you say "Hello Hiwonder" | The voice module did not send its signal, or E2 is muted or asleep. | Check `/status` for `muted` and `asleep`. Say the wake word closer, in a quiet moment. |
| You hear a chime, but he never answers | The recording stopped before you spoke. In a noisy room his own chime or the room noise can end the recording early. | Speak right after the chime. We changed E2 to adapt to the noise level, keep a half second before the trigger, and ignore very short noises. If it still fails, a small USB microphone nearer your mouth helps more than any software change. |
| He only caught part of your sentence ("2 3" instead of "1 2 3 4 5") | The first word was lost, or a one-second pause ended your turn. | Fixed by a longer pause allowance (1.6 s) and a half-second pre-roll. Tune `ASR_SILENCE_DURATION`. |
| The chat shows an amber "did not catch anything" | He recorded, but could not find speech. | Normal in noise. The note shows the sound level he measured, so you can tell quiet speech from noise. |
| He speaks, but the voice is very loud or very quiet | Gemini's voice level differs from the factory prompts. | Change `GEMINI_TTS_GAIN` (default 0.275). |
| He stays silent, and the log says quota or 429 | The free Gemini tier ran out. | Turn on billing for the key's project ([chapter 8](08-gemini-and-photos.md)). |
| It worked, then Gemini errors started | The internet is down, or the key is wrong. | Test the internet from the robot: `ping 8.8.8.8`. Check the key file. |
| Typing works, speech does not | The microphone module or its USB serial line. | `ls /dev/ttyUSB0` and `arecord -l`. Plug the module in again. |

## 4. App problems

| Symptom | Cause | Fix |
|---|---|---|
| "E2 not detected" but the robot is on | Phone and robot are on different Wi-Fi networks (for example 2.4 GHz and 5 GHz names that are separate), or discovery is blocked. | Join the same network. Or tap **Enter address** and type the IP. Allow the **Local network** permission. |
| The keyboard opens and closes at once | A layout that changes when the keyboard opens makes the text box lose focus. | The app keeps the same layout while the keyboard is open. Keep it that way if you change the layout code. |
| The camera pane is black | The camera is off (asleep) or no mode is loaded. | Tap **Wake**, or send a message. |
| The app says "should be off" but the robot has a light on | The app says it only after the robot stops answering. The robot can still have power for a few seconds. | Wait 30 seconds. The robot's own light shows whether it has power. |
| A "Heard" line arrives a few seconds late | The line appears only after Gemini has turned your speech into text. That takes a few seconds. | Normal. It is not a fault in the phone. |

## 5. Battery problems

| Symptom | Cause | Fix |
|---|---|---|
| The app shows a high percentage and the robot's display says 11.5 V | The estimate counts run time since the last charge. It does not measure. It may not know the pack was not fully charged. | In the app, tap **Set voltage** and type the display reading. E2 sets the estimate from it. After a full charge, tap **Charged** or say "I am charged". |
| The robot's own battery number is odd | The control board's number does not follow the pack. It read about "12.6 V" for both a full and a nearly empty pack. | Trust the robot's display, not that number. |
| **E2 said "My battery is 0 percent" and began to shut down, while the display read 11+ V** | The robot has **no clock chip**. After a long power-off it starts with the old time, and the network then corrects it by hours. Our timers used the wall clock, so "time since start" jumped by 2 hours 40 minutes and the estimate fell to 0 %. | Fixed: all timers now use a stopwatch that cannot jump (`time.monotonic()`), and there is a test that simulates a 3-hour jump. If you write your own timers on a clockless board, do the same. |
| **Shutdown took 90 seconds** instead of 15 | Two factory services (`tonypi.service` and `joystick.service`, the gamepad control) ignore the normal stop signal. systemd waits 90 seconds for each before it forces them. The log shows `joystick.service: State 'stop-sigterm' timed out. Killing.` | E2 stops both himself first and kills them after 10 seconds. If you do not use a gamepad, disable it: `sudo systemctl disable --now joystick.service`. The first stop can take 90 seconds, because the service ignores the stop signal. To keep the service and fix a normal `poweroff`, give it a shorter wait. Create `/etc/systemd/system/joystick.service.d/fast-stop.conf` with `[Service]` and `TimeoutStopSec=5`. Then run `sudo systemctl daemon-reload`. |
| The robot shut down, and parts of the system log are missing | Power was cut while it was still shutting down. systemd waits up to 90 seconds for the factory service, which ignores the normal stop signal. | E2 now stops the factory service itself, and kills it after 10 seconds if needed, before it powers off. Shutdown takes about 15 seconds. Switch off the power only after the lights go out. |

## 6. Phone and laptop problems

| Symptom | Cause | Fix |
|---|---|---|
| `adb devices` is empty | USB mode is "Charging only", or debugging got stuck. | [Chapter 3](03-prepare-your-phone.md): change the USB mode, toggle USB debugging, revoke authorisations, `adb kill-server`, or use wireless debugging. |
| `adb pair` says "failed" | The code expired (it lasts about a minute), or you used the wrong port. | Use the **pairing** port from the pairing screen, not the main screen's port. |
| `adb shell input tap` says "Invalid arguments for display ID" | `-d` for `input` wants a small logical display number, not the long display id used for `screencap`. | Leave `-d` out of the `input` command. |
| Screenshots will not open | A warning line was written before the PNG. | Delete the first line of the file in a text editor. |
| Gradle: `SDK location not found` | No `local.properties`. | [Chapter 2](02-prepare-your-computer.md), step 5. |
| Google sign-in shows "Google hasn't verified this app" | Normal for your own app. | Click **Continue** (under Advanced if needed). |
| Google Photos upload says storage is full | The robot's Google account is out of its 15 GB. | Free some space in that account. |

## 7. If you need to ask for help

Write down these four things first:

1. What you did, step by step.
2. What you expected.
3. What happened instead, with the exact text of any error.
4. The last 40 lines of the log: `journalctl -u tony.service -n 40 --no-pager`.

Remove keys and passwords before you share anything.

Next: [11. Safety and what we have not verified](11-safety-and-limits.md).
