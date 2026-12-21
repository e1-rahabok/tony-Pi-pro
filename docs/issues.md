# Known issues with the TonyPi Pro

This list is for anyone who owns a TonyPi Pro (Raspberry Pi 5). It comes from real use of one robot, with real measurements. It has three groups:

1. **Bugs.** Something is broken or gives a wrong answer.
2. **Outdated.** Nothing is broken, but the software is old and should be updated.
3. **Missing.** A feature that a robot like this should have when it is new, to be safer, more reliable or easier to use.

The last column says what this project did about it. "Fixed here" means our own code handles it. "Workaround" means the problem is still there and we go around it. "Open" means nothing is done yet.

Versions are read from the robot itself.

---

## 1. Bugs (broken or wrong)

| # | What is wrong | How we found it | What it causes | What we did |
|---|---|---|---|---|
| B1 | **The battery number is wrong.** The controller board's battery reading (`GetBattery`) does not follow the real battery. It showed about 12.6 V when the display on the robot showed 10.4 V and the pack was nearly empty. | Compared the board number with the robot's own display, at a full pack and again at a nearly flat one. | You cannot trust it. The robot can run flat without any warning. | **Workaround.** E2 does not use the number. It uses a run-time estimate (minutes run since the last charge, saved on the robot, 60 minutes to the 20 % line) and shows a "~" to say it is a guess. The motors' voltage can correct it upwards ([design.md](design.md), Battery). See M2 and M23. |
| B2 | **`GetRunningFunc` always answers the same.** It returns `[True, [0]]`, even when a mode is loaded. | Called it before and after loading a mode. | Software cannot learn which mode is running. | **Workaround.** E2 keeps track of its own state. |
| B3 | **Shutdown is slow and not clean.** Two factory services (`tonypi.service`, then `joystick.service`) ignore the normal stop signal. systemd waits 90 seconds for each one. | A shutdown log shows `joystick.service: State 'stop-sigterm' timed out. Killing.` after 88.9 seconds. | If power is lost in those 90 seconds, files can be damaged. A user who switches off by the switch cannot tell when it is safe. | **Fixed here.** E2 stops those services itself, then saves files, then powers off. `joystick.service` is turned off because it is not used. |
| B4 | **The factory `wifi.service` deletes every saved Wi-Fi network at each boot.** It runs `rm /etc/NetworkManager/system-connections/*`, then joins only the one network in its own config file. | Read `hiwonder-toolbox/wifi.py`. Its log shows "Connected to Home_Wifi_Name" at every boot, and only one saved network exists. | A robot cannot remember the Wi-Fi of a hotel, an office and a home. It forgets all but one at every power-on. | **Fixed here, opt-in.** `tools/deploy_tony.sh --disable-vendor-wifi` turns the service off, only if a saved network exists. It is off on our robot. The same service also cut a working link at boot and left the robot off the network. See [guide chapter 13](guide/13-venue-wifi.md) and [the Wi-Fi investigation](wifi-investigation.md). |
| B5 | **`RunAction` silently ignores a new action while one is still running.** It gives no error and no queue. | Read the code in `RPCServer.py`: it starts a new action only if the old one has finished, and otherwise does nothing. We did not see a skipped action on the robot, so this comes from reading the code. | Chained moves can be skipped without any message. | **Workaround.** E2 waits the full time of each action file before the next one. |
| B6 | **The Wi-Fi link drops for a few seconds.** The driver cannot answer a "BSS transition" request (an 802.11v steering message) from the mesh router. The log says `Unknown Frame: category 0xa, action 0x8`. | About 300 disconnect lines in one day on a strong signal (-44 dBm, 5 GHz). The drops match the time of those frames. | Video freezes, the app loses the robot, SSH stops for a few seconds. | **Open.** See also [the Wi-Fi investigation](wifi-investigation.md): the mesh also refuses quick re-joins, and the robot sometimes joins a node and gets no IPv4 address. Best fix is on the router: switch off 802.11v and band steering, or give the robot its own network name. A driver and firmware update may help (see O1), but we have not proven it. A steering message that arrives before the robot has an address can also break the join: the robot then gets no address, further joins fail, and he ends up on a weak access point (seen once; the cause is likely, not proven). E2 now moves off a weak access point by himself. |
| B7 | **The small `WonderEcho Pro` voice module cannot learn a second wake word.** Only "Hello Hiwonder" works on the factory English firmware. | Heard the module's wake message for "Hello Hiwonder". No way to teach "Hi E2" was found. E2 hears "Hey E2" in software instead (`robot/tony/wakephrase.py`). The forum has an unanswered request. | The robot cannot be called by a name of your choice. | **Workaround.** "Hey E2" is heard in software on the Pi. To cut in while he talks you still need "Hello Hiwonder". |
| B8 | **The robot can be "connected" to Wi-Fi with no IPv4 address.** NetworkManager accepts IPv6 alone, and the factory service checks only the network name. | Real boots and a controlled test. One node gave an address in 4 to 10 seconds every time. A second, weaker node gave none, or one after 73 seconds. | The robot is on but nobody can reach it. Nothing retries. | **Fixed here, partly.** A missing IPv4 address now counts as a failed join (`ipv4.may-fail no`, 20-second limit), and E2's Wi-Fi watchdog joins again and names the failed step. Why the second node gave no address is not proven. See [the Wi-Fi investigation](wifi-investigation.md). |
| B9 | **Wi-Fi errors point to the wrong cause.** NetworkManager said `ssid-not-found` when the network was in the scan list. The factory log says "Connected" when only the name is active. | Boot logs. See [the decoder](decoder.md). | A person looks for a missing network when the real problem is a slow or refused join. | **Fixed here.** [decoder.md](decoder.md) says what the messages mean. E2 and the app report the five named Wi-Fi steps (see the [glossary](glossary.md)). |
| B10 | **Dance 2 does not end standing up.** Its last pose is far from the stand pose, so the factory script runs `stand` after it. | We measured the action files. | Anything that plays the file alone leaves the robot in an odd pose. | **Fixed here.** E2 ends every music dance with the factory stop command, which stands him up. |

---

## Security (found by reading the factory code)

These are about the factory software, not E2's program. We found them by reading it on the robot. We did **not** try to break in, so the first two are not proven. See [security.md](security.md) for what to do.

| # | What is wrong | What it could cause | What we did |
|---|---|---|---|
| S1 | **A factory service changes the Wi-Fi settings for anyone.** `remote.service` listens on port 9026, asks for no login, and runs with full system rights (`root`). It does not check what it receives safely before it uses it. | Someone on the same network could take control of the whole robot, or make it forget its Wi-Fi. | **Open.** Left on by the owner's choice. [Why it matters](security.md#three-factory-services-and-why-they-matter). Report it to Hiwonder. |
| S2 | **The group-control services have no login.** `multi_control_server` (port 7788) passes on messages from anyone. `multi_control_client` runs the actions that a fixed local address sends it, with the repeat count it is given. Both run as `root`. | Someone who controls that address can move the robot, also in a loop that does not end. | **Open.** Left on by the owner's choice. [Why it matters](security.md#three-factory-services-and-why-they-matter). |
| S3 | **Network names and passwords are put into shell commands without protection** in the factory Wi-Fi script. | A network name or password with special characters can run commands. | **Fixed here** in effect: the factory Wi-Fi service is off, and E2 passes these values to `nmcli` without a shell. |
| S4 | **The control, camera and discovery ports have no login** (9030, 8080, 9027). Discovery also gives out the serial number. | Anyone on the same network can move the robot and watch the camera. | **Open.** See M8. |
| S5 | **One button press sequence deletes all saved Wi-Fi.** `button_scan.service` runs as `root` and removes the Wi-Fi settings on a long press. | A curious hand can take the robot off your network. | **Open.** Know which button you press. |
| S6 | **Logins are generous.** SSH accepts passwords, and the user `pi` can become `root` without a password. | A weak or unchanged password gives away the whole robot. | **Open.** Change the password and use an SSH key. |

---

## 2. Outdated (works, but behind)

These versions were read from the robot. "Available" means the robot's own package list offers it. We did **not** update any of them, because an update can break the factory software, and we have no SD-card image to go back to yet (see M7).

| # | Part | Installed | Available | Why it matters |
|---|---|---|---|---|
| O1 | Linux kernel (`linux-image-rpi-2712`) | 6.6.74 | 6.12.119 | Newer drivers. May fix the Wi-Fi drops (B6), but not proven. |
| O2 | Wi-Fi firmware (`firmware-brcm80211`) | 20230625 | 20240709 | Same as above. |
| O3 | Operating system | Debian 12 "bookworm" (Raspberry Pi OS), now called "oldstable" | Debian 13 | Security fixes will slow down over time. |
| O4 | `openssh-server` | 9.2p1-2+deb12u4 | 9.2p1-2+deb12u10 | **Security fixes waiting.** The robot has a login over the network. |
| O5 | `libc6` | 2.36-9+rpt2+deb12u9 | 2.36-9+rpt2+deb12u15 | **Security fixes waiting.** |
| O6 | `network-manager` | 1.42.4-1+rpt1 | 1.42.4-1+rpt1+deb12u1 | Bug and security fixes. |
| O7 | `raspberrypi-sys-mods` | 20241202 | 20250930 | Raspberry Pi system settings. |
| O8 | Python libraries on the robot | Python 3.11.2, Flask 2.2.2, NumPy 1.23.5, OpenCV 4.9.0.80, MediaPipe 0.10.9, requests 2.31.0, onnxruntime 1.23.2 | Newer releases exist | Most come with the factory image. We did not change them, because the factory software depends on them. |
| O9 | Hiwonder's own software | V2.0 (2026-05-30) | Unknown | We do not know if a newer one exists. We asked Hiwonder. |
| O10 | **The Wi-Fi radio is old technology.** The chip is a Broadcom/Cypress BCM4345/6 (CYW43455) on the Raspberry Pi 5 board. Its firmware is dated 29 Aug 2023 (version 7.45.265). | Wi-Fi 5 (802.11ac), 2.4 and 5 GHz only. | Wi-Fi 6 (2019), Wi-Fi 6E (adds 6 GHz) and Wi-Fi 7 (2024) | The robot cannot join a Wi-Fi 7 or 6 GHz-only network, and it copes badly with mesh steering (B6, B8). A USB Wi-Fi 6 adapter is an option, but we have not tried it. |

How to update safely: take a full SD-card image first (see [guide chapter 11](guide/11-safety-and-limits.md)), update one part at a time, and check that the robot still gets up, sees, speaks and answers the app after each part.

---

## 3. Missing (should be there from the start)

| # | What is missing | Why a robot needs it | What we did |
|---|---|---|---|
| M1 | **Clean shutdown at low battery.** The factory software keeps running until the power dies. | The files can be damaged when the power cuts in the middle of a write. | **Fixed here.** E2 warns at about 30 %, goes still at 25 % and powers off cleanly at 20 %, after saying so. |
| M2 | **Battery in percent and minutes.** The factory shows volts, and the volts are wrong (B1). | A person wants to know how long is left, not a voltage. | **Workaround.** E2 gives a percent and minutes, marked "~" because it is an estimate. A real fuel gauge (hardware) is still missing. |
| M3 | **A real-time clock.** The robot forgets the time when the power is off. | Logs, timers and greetings depend on the time. | **Workaround.** E2 uses only the monotonic clock for timers. The time of day comes from the network. |
| M4 | **Getting up by itself.** The factory robot waits for a button in the app. | A real robot should stand up when it is switched on, or after a fall, with no human. | **Fixed here.** E2 reads the tilt sensor, picks the right factory get-up action, and makes up to 3 tries in 10 minutes. |
| M5 | **A safe way to change Wi-Fi at a new place.** | A robot is carried between a home, a hotel and an office. | **Fixed here, partly tested.** The app has a Wi-Fi screen with the five steps. Saved networks have a kind (home, phone hotspot, other) and are never deleted by mistake. A watchdog scans every 10 seconds and joins the best saved network in range, and joins again when there is no address. The phone hotspot is the way in at a new place. The saved networks and the watchdog's reporting run on the robot. Seeking has run on the robot, including a real drop. The repair and the phone-hotspot join are tested on a laptop only. See [guide chapter 13](guide/13-venue-wifi.md). |
| M6 | **Power-loss-safe updates.** | A cut during an update should never leave half a program. | **Fixed here** for our own code: files go to a new folder, are flushed to disk, then swapped in one step. The old copy is kept. |
| M7 | **A recovery image and a backup tool.** | A damaged SD card should be fixed in minutes. | **Open.** We asked Hiwonder for a factory image. You can take your own image with Raspberry Pi Imager. |
| M8 | **A password on the control port.** The ports on the robot have no login. | Anyone on the same Wi-Fi can move or shut down the robot. | **Open.** Accepted for a home network. It is not safe for a public Wi-Fi. At a venue, use the robot's hotspot or a phone hotspot. |
| M9 | **A watchdog for actions.** A loop with `times=0` runs forever if the phone drops. | The robot should stop if its controller disappears. | **Fixed here.** The app sends a heartbeat and has a Stop button. E2 never sends `times=0`. |
| M10 | **Voice chat without long pauses.** A reply takes 5 to 7 seconds. | A natural talk needs a fast reply. | **Fixed here, partly.** Live conversation answers in about a second. To cut in you must still say "Hello Hiwonder". |
| M11 | **A good microphone for a noisy room.** | The small module is far from the mouth and weak in a noisy room. | **Workaround.** Our software adapts to the room noise and keeps the first half second of speech. A small USB microphone near the speaker is the likely real fix. |
| M12 | **Source code and documents.** | To understand and extend the robot. | **Open.** Requested from Hiwonder. We never copy their code into this repository. |
| M13 | **A way to see what the robot hears and says.** | To trust it and fix problems. | **Fixed here.** E2's status feed shows what he heard, what he said and why he did not hear. |
| M14 | **Power saving when idle.** | The battery lasts about an hour. | **Fixed here, partly.** After 3 quiet minutes the camera goes off. The servos still hold the robot up, so the saving is small. |
| M15 | **Messages a person can read.** The Raspberry Pi, Linux and the factory software report codes such as `reason=3`, `status_code=16`, `exit code 4` and an empty `ERROR:multi_control_client:`. | A person cannot tell what is wrong, and a wrong guess costs hours. | **Fixed here, partly.** [decoder.md](decoder.md) translates the codes we met. [glossary.md](glossary.md) names the steps. E2's status feed already says what he heard and why not. E2 and the app name the five Wi-Fi steps. |
| M16 | **A lean system.** The robot runs about 13 services that a robot does not need: printing (`cups`, `cups-browsed`), a mobile-modem manager (`ModemManager`), a desktop (`lightdm`, `colord`, `udisks2`, `accounts-daemon`), a container runtime (`containerd`) and others. A desktop remote-control service (`wayvnc`, port 5900) also runs. | They use memory, CPU and some battery. Each open port is more to defend: the printing service listens on port 631 and the remote desktop on 5900 (see [security.md](security.md)). | **Open.** The app lists them (Health, Services). We have switched none off, because they belong to the factory image and we ask before changing anything outside E2's folder. |
| M17 | **A charge indicator and a charge limit.** The charger gives no sign that the pack is full, so you cannot tell when charging will finish. It also has no setting to stop at about 90 %. | A lithium pack lasts longer when it is not kept at 100 %. A person should not have to guess when to unplug. | **Open** for a full sign and a charge limit. E2 sees the cable go in or out (M23) and reads the motor voltage, but he does not know when the pack is full. To measure the real charging time, note the time and the display voltage when you plug in and when you unplug. A mains timer plug can limit the charge time, but we have not tested one. |
| M23 | **A way to know that a charger is connected.** Nothing the program can read on the Raspberry Pi shows it: the Pi's own 5 V supply looks the same, and the board's battery number reads about 12.6 V with the cable in and with it out. The motors do show it: each reports its supply voltage, which jumps by about 0.3 V as the cable goes in or out. The maker's program has no command for this reading. | Software counts the battery down, warns and can shut down a robot that is on its charger. | **Fixed here in part:** we added the command `TonyVolts`, and E2 watches for the jump. The level alone does not show the cable, so one already in at switch-on is not seen, and "full" is not known. The level does correct the battery count upwards. |
| M18 | **Dances in the app.** The factory has four dances with music, started only by voice or by its own app. | A dance is the best way to show a class what the robot can do. | **Fixed here.** The app has a Dance button. E2 runs one dance once, only when he stands still, is idle and has enough battery. Stop ends it, and so does a fall. |
| M19 | **A log that does not hold secrets.** The factory Wi-Fi settings service prints the Wi-Fi password into the system log. | Anyone who can read the log learns the password. | **Open.** Turning the service off (S1) stops it. |
| M20 | **A power switch you can reach.** The sensor cables lie over the power switch and hide it. | A person must find the switch quickly, to turn the robot on, and to turn it off when something goes wrong. Moving the cables by hand also risks pulling a connector. | **Open.** It is how the hardware is put together, so software cannot fix it. The switch belongs in a place that cables cannot cover. Shut the robot down from the app first, then move the cables gently to reach the switch. |
| M21 | **A camera good enough for photos and video.** The camera is a basic 640×480 camera with no focus setting in software. The picture is soft, also after the lens is cleaned. | E2 misjudges what he sees, and his photos are not worth keeping. If photos or video are your main purpose, do not buy. | **Open.** It is the hardware. The camera has no focus control in software (checked with `v4l2-ctl`). The focus is the lens barrel, which can be knocked or turned, for example when it is cleaned. The app's Focus button (and `tools/focus_meter.py`) shows a live sharpness number while you turn it. |
| M22 | **Modern, strong Wi-Fi.** The Raspberry Pi 5 has Wi-Fi 5 (from 2013) with one small antenna. In a home test the access point heard him at about -75 dBm (a faint signal) while he heard it at about -63 dBm. | Away from an access point he stops answering, because he needs the internet to hear, think and talk. | **Open.** It is the hardware. Keep him near an access point. A USB Wi-Fi adapter with a better antenna might help; we have not tried one. |

---

## Mistakes in our own program

Written so that others who build on this robot do not repeat them.

| # | What went wrong | How to avoid it | State |
|---|---|---|---|
| E1 | **A guess was said as fact.** The battery count is only running time, but E2 said "My battery is nearly empty" and shut down 60 seconds later, with the charger cable in. | Say that it is a guess, say what to do if it is wrong, and leave time to answer. | **Fixed here:** he says "I think", asks you to say "I am charged", and waits 3 minutes. He also sees the cable go in or out (M23). |
| E2 | **Silent with no network.** He heard the wake word, nothing got through, and he closed the conversation without a word. He looked frozen. | Everything that needs the internet needs an answer for "no internet" that is saved on the robot. | **Fixed here:** a saved sentence, or two beeps. |
| E3 | **A restart moves him with the cable in.** Starting E2's program makes him get up, look around and wave, also while he is charging. | Check before a restart. Copying new files does not need one. | **Open.** |
| E4 | **The wave did not lift his arm.** Our own small arm movement was too little to see. | Look at a new movement on the real robot before you call it done. The factory's `wave` action works. | **Fixed here.** |
| E5 | **He said the word "giggle".** Sound marks in the text are read out by some speech models. | Write the sound as words ("Hee hee!") and remove marks before speaking. | **Fixed here.** |
| E6 | **One refusal kept repeating.** After "I am just a language model", each next answer copied it from the conversation. | Spot the stock sentence and start the conversation again without it. | **Fixed here.** |
| E7 | **Silent when the day's speech was used up.** Each Google speech model makes only so many sentences a day. With both full, he said nothing at all: no greeting, no warning. Testing and restarts used them up. | Treat "no more today" like "no network": a saved sentence or beeps. Cache test audio. | **Fixed here.** Live conversation has its own limit and still works. |
| E8 | **He says he will wave, and sometimes does not.** In live conversation the words and the movement are asked for separately. Seen once in a test; the same test passed when run again. | Check the movement itself in the test, not only the words. | **Open.** |
| E9 | **"Walk over here" gets "Okay! Watch me!"** He cannot walk to you, so the words promise too much. An automated judge flagged the reply. | Answer a request he cannot do by saying what he can do. | **Open.** |
| E10 | **He noticed the cable but said nothing.** He is usually asleep when someone plugs him in, and he was told to stay silent then. | Test a new sign in the state he is really in, not only awake. | **Fixed here:** he says it asleep too. |
| E11 | **The app gave the wrong advice about his voice.** It said Gemini was over its quota and to check the billing page, when the daily speech limit was used up. Paying does not lift that limit. | Say which limit it is and when it ends, from what the program knows. | **Fixed here:** the app shows that his voice is used up and when it comes back. |
| E12 | **The app showed "Battery then: not read" after a session.** The record kept only the maker's battery reading, which is not used while E2 runs. | When a value has two sources, record the one that is on screen. | **Fixed here:** the record keeps E2's last battery figure. |
| E13 | **He said "my battery is getting low" just after switch-on, with a full pack.** Only the running-time count was used, although the motors report a real voltage. | Once a real measurement exists, use it for the warnings, not only for the cable. | **Fixed here:** the motors' voltage corrects the count upwards. |
| E14 | **The app called a robot-to-robot service "Game-pad control".** The factory's own description of the service says game pad, but it passes commands between robots ([security.md](security.md)). | Name a service from what it does, not from its description line. | **Fixed here:** the Health view says control of several robots. |

---

## How to add to this list

Write one row. Say what is wrong, how you know, what it causes and what you did. Do not guess. If you did not measure it, say "not measured".
