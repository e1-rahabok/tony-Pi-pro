# 10. When things go wrong

**Goal:** find your problem in the list, learn the cause, and fix it.

We really had every problem in these tables. Where we know the cause, we say so. Where we only have a good guess, we say that too.

## How to look for the cause

A **ping** is a short test message that asks a device to reply. The **status page** is a web page where E2 reports how he is doing.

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

Three commands help in most cases. **SSH** lets you type commands on the robot from your computer. A **log** is the list of messages a program writes.

```bash
ping <robot-ip>
ssh -i ~/.ssh/tonypi_ed25519 pi@<robot-ip> "journalctl -u tony.service -n 40 --no-pager"
ssh -i ~/.ssh/tonypi_ed25519 pi@<robot-ip> "vcgencmd get_throttled"     # 0x0 = power is fine
```

## 1. The robot is not reachable

An **IP address** is a device's number on the network.

| Symptom | Cause | Fix |
|---|---|---|
| No answer to ping, no lights | The battery is flat (empty) or the switch is off. | Charge it with the robot **switched off**. Then switch it on. |
| The lights are on, but the robot is not on your Wi-Fi | The robot joined a network but got **no IPv4 address** (the Wi-Fi step "address given" failed). Or the factory `wifi.service` forced a new join that the router refused. | Plug in a network cable. Find the robot with discovery (a search on the network). Open the app's **Wi-Fi** screen. It names the first step that failed. See [chapter 13](13-venue-wifi.md) and [the Wi-Fi investigation](../wifi-investigation.md). |
| Pings answer, but **30 to 70 % are lost**, and connections time out | Wi-Fi trouble. The robot's Wi-Fi driver (the software for the Wi-Fi chip) cannot answer an "802.11v transition" request from a mesh router. A mesh router is a set of boxes that share one network. The robot then drops for a few seconds and joins again. | In your router's settings, turn off **802.11v / band steering / Smart Connect** for this network. Or give the robot its own network name. A network cable is the most reliable link. |
| It worked, then the address changed | The router gave it a new IP address. | Find it again with `python tools/probe_robot.py --discover`. Better: reserve a fixed address for it in your router. |
| `Host key verification failed` on SSH | The address now belongs to another device, or the robot's key changed. | Use discovery to check that it is the robot. Then run SSH once with `-o StrictHostKeyChecking=accept-new`. Or remove the old line with `ssh-keygen -R <ip>`. |
| `Connection refused` on SSH right after switch-on | The robot is still starting. | Wait 60 seconds. |

The app can show a high percentage while the voltage on the robot's **own screen** is low. The app shows an estimate. It counts run time since the last charge. It is only as good as the last time someone said "I am charged" or typed the display voltage. See section 5.

## 2. E2 is not running

A **service** is a program that runs in the background. To **deploy** means to copy your program to the robot.

| Symptom | Cause | Fix |
|---|---|---|
| `/status` does not open | The service is stopped or crashed. | Run `sudo systemctl status tony.service` and `journalctl -u tony.service -n 80`. Restart with `sudo systemctl restart tony.service`. |
| After a deploy nothing changed | The deploy does not restart E2. | Restart it. |
| It starts, then the log shows a Python error | A library (a package of code) is missing, or a changed file has a typing mistake. | Read the last lines of the log. Roll back, which means go back to the old version ([chapter 7](07-e2-on-the-robot.md)). |
| The app says "E2 is not answering. The robot answers, but E2's own software does not." | The factory software answers, but port 9040 does not. | Same as the first row. |

## 3. Voice problems

The **wake word** is the phrase that makes E2 start to listen.

| Symptom | Cause | Fix |
|---|---|---|
| Nothing happens when you say "Hello Hiwonder" | The voice module (the part that hears the wake word) did not send its signal. Or E2 is muted or asleep. | Check `/status` for `muted` and `asleep`. Say the wake word closer, in a quiet moment. |
| The camera picture is blurred all over, and cleaning did not help | The lens is out of focus. The camera has no focus setting in software. The focus is the lens barrel, which a knock or cleaning can turn. | Tap **Focus** on the app's camera picture. Turn the barrel a little at a time and stop at the highest number. |
| You hear a chime (a short sound), but he never answers | The recording stopped before you spoke. In a noisy room, his own chime or the room noise can end the recording early. | Speak right after the chime. We changed E2 to adapt to the noise level. He also keeps a half second before the trigger (the moment your voice is detected), and ignores very short noises. If it still fails, use a small USB microphone nearer your mouth. It helps more than any software change. |
| He only caught part of your sentence ("2 3" instead of "1 2 3 4 5") | The first word was lost, or a one-second pause ended your turn (turn by turn). | Fixed. He now allows a longer pause (1.6 s) and keeps a half second before you start. You can tune `ASR_SILENCE_DURATION`. |
| The chat shows an amber (yellow-orange) "did not catch anything" | He recorded, but could not find speech. | This is normal in noise. The note shows the sound level he measured. So you can tell quiet speech from noise. |
| He speaks, but the voice is very loud or very quiet | Gemini's voice level is different from the factory prompts (the robot's built-in spoken messages). | Change `GEMINI_TTS_GAIN` (default 0.275). |
| He makes no new sentences, and the app shows a yellow line | The daily speech limit of both speech models is used up. | Wait for the time in the line. Live conversation still works. On the free tier (level), turn on billing ([chapter 8](08-gemini-and-photos.md)). |
| He says his Google credit has run out, and the app shows a red banner (HTTP 402) | The Gemini credit is gone. | Add credit ([gemini.md](../gemini.md)). |
| He says he cannot reach the network or the internet, or gives two sad beeps | No network, or a weak signal. | Move him nearer to an access point, or switch on your phone hotspot ([chapter 13](13-venue-wifi.md)). |
| The chat line says turn by turn after "Hey E2" | Live conversation is off, or did not connect. | Check the **Live voice** switch on the **Character** screen, and the Wi-Fi. |
| "Hey E2" does not wake him | The switch is off, or the speech model is missing. | Look at `hey_e2` in `/status`. See [chapter 7](07-e2-on-the-robot.md). |
| It worked, then Gemini errors started | The internet is down, or the key is wrong. | Test the internet from the robot: `ping 8.8.8.8`. Check the key file. |
| Typing works, speech does not | The problem is in the microphone module or its USB serial line. | Run `ls /dev/ttyUSB0` and `arecord -l`. Plug the module in again. |

## 4. App problems

| Symptom | Cause | Fix |
|---|---|---|
| "E2 not detected" but the robot is on | The phone and robot are on different Wi-Fi networks, or discovery is blocked. For example, 2.4 GHz and 5 GHz can have separate network names. | Join the same network. Or tap **Enter address** and type the IP. Allow the **Local network** permission. |
| The keyboard opens and closes at once | The layout changes when the keyboard opens, so the text box loses focus (stops taking your typing). | The app keeps the same layout while the keyboard is open. Keep it that way if you change the layout code. |
| The camera pane (the picture area) is black | The camera is off (asleep), or no mode is loaded. | Tap **Wake**, or send a message. |
| The app says "should be off" but the robot has a light on | The app says this only after the robot stops answering. The robot can still have power for a few seconds. | Wait 30 seconds. The robot's own light shows whether it has power. |
| A "Heard" line arrives a few seconds late | The line appears only after Gemini turns your speech into text. That takes a few seconds. | This is normal. It is not a fault in the phone. |

## 5. Battery problems

The **pack** is the robot's battery.

| Symptom | Cause | Fix |
|---|---|---|
| The app shows a high percentage and the robot's display says 11.5 V | The estimate counts run time since the last charge. It may not know that the pack was not fully charged. The motor voltage only raises it. | In the app, tap **Set voltage** and type the display reading. E2 sets the estimate from it. After a full charge, tap **Charged** or say "I am charged". |
| The robot's own battery number is odd | The control board's number does not follow the pack. It read about "12.6 V" for both a full and a nearly empty pack. | Trust the robot's display, not that number. |
| **E2 said "My battery is 0 percent" and began to shut down, while the display read 11+ V** | The robot has **no clock chip** (a part that keeps the time when power is off). After a long power-off, it starts with the old time. The network then corrects it by hours. Our timers used that clock. So "time since start" jumped by 2 hours 40 minutes, and the estimate fell to 0 %. | Fixed. All timers now use a stopwatch that cannot jump (`time.monotonic()`). A test copies a 3-hour jump. If you write your own timers on a board with no clock chip, do the same. |
| **Shutdown took 90 seconds** instead of 15 | Two factory services ignore the normal stop signal: `tonypi.service` and `joystick.service` (the gamepad control). `systemd` (the Linux program that manages services) waits 90 seconds for each before it forces them. The log shows `joystick.service: State 'stop-sigterm' timed out. Killing.` | E2 stops both first, and kills them (forces them to stop) after 10 seconds. If you do not use a gamepad, disable it: `sudo systemctl disable --now joystick.service`. The first stop can take 90 seconds, because the service ignores the stop signal. To keep the service and fix a normal `poweroff`, give it a shorter wait. Create `/etc/systemd/system/joystick.service.d/fast-stop.conf` with `[Service]` and `TimeoutStopSec=5`. Then run `sudo systemctl daemon-reload`. |
| The robot shut down, and parts of the system log are missing | The power was cut while it was still shutting down. `systemd` waits up to 90 seconds for the factory service, which ignores the normal stop signal. | E2 now stops the factory service himself before he powers off. If needed, he kills it after 10 seconds. Shutdown takes about 15 seconds. Switch off the power only after the lights go out. |

## 6. Phone and laptop problems

`adb` is a tool that controls your phone from the computer. **Gradle** is the tool that builds the app.

| Symptom | Cause | Fix |
|---|---|---|
| `adb devices` is empty | USB mode is "Charging only", or debugging got stuck. | See [Chapter 3](03-prepare-your-phone.md). Change the USB mode, turn USB debugging off and on, revoke (cancel) authorisations, run `adb kill-server`, or use wireless debugging. |
| `adb pair` says "failed" | The code expired (it lasts about a minute), or you used the wrong port. | Use the **pairing** port from the pairing screen, not the main screen's port. |
| `adb shell input tap` says "Invalid arguments for display ID" | For `input`, `-d` wants a small logical display number. It does not want the long display id that `screencap` uses. | Leave `-d` out of the `input` command. |
| Screenshots will not open | A warning line was written before the PNG picture data. | Delete the first line of the file in a text editor. |
| Gradle: `SDK location not found` | There is no `local.properties` file. | See [Chapter 2](02-prepare-your-computer.md), step 5. |
| Google sign-in shows "Google hasn't verified this app" | This is normal for your own app. | Click **Continue** (under Advanced if needed). |
| Google Photos upload says storage is full | The robot's Google account has used all of its 15 GB. | Free some space in that account. |

## 7. If you need to ask for help

Write down these four things first:

1. What you did, step by step.
2. What you expected.
3. What happened instead, with the exact text of any error.
4. The last 40 lines of the log: `journalctl -u tony.service -n 40 --no-pager`.

Remove keys and passwords before you share anything.

Next: [11. Safety and what we have not verified](11-safety-and-limits.md).
