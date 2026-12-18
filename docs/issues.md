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
| B1 | **The battery number is wrong.** The controller board's battery reading (`GetBattery`) does not follow the real battery. It showed about 12.6 V when the display on the robot showed 10.4 V and the pack was nearly empty. | Compared the board number with the robot's own display, at a full pack and again at a nearly flat one. | You cannot trust it. The robot can run flat without any warning. | **Workaround.** E2 does not use the number. It uses a run-time estimate (minutes since switch-on, 60 minutes to the 20 % line) and shows a "~" to say it is a guess. See B8 and M2. |
| B2 | **`GetRunningFunc` always answers the same.** It returns `[True, [0]]`, even when a mode is loaded. | Called it before and after loading a mode. | Software cannot learn which mode is running. | **Workaround.** E2 keeps track of its own state. |
| B3 | **Shutdown is slow and not clean.** Two factory services (`tonypi.service`, then `joystick.service`) ignore the normal stop signal. systemd waits 90 seconds for each one. | A shutdown log shows `joystick.service: State 'stop-sigterm' timed out. Killing.` after 88.9 seconds. | If power is lost in those 90 seconds, files can be damaged. A user who switches off by the switch cannot tell when it is safe. | **Fixed here.** E2 stops those services itself, then saves files, then powers off. `joystick.service` is turned off because it is not used. |
| B4 | **The factory `wifi.service` deletes every saved Wi-Fi network at each boot.** It runs `rm /etc/NetworkManager/system-connections/*`, then joins only the one network in its own config file. | Read `hiwonder-toolbox/wifi.py`. Its log shows "Connected to Home_Wifi_Name" at every boot, and only one saved network exists. | A robot cannot remember the Wi-Fi of a hotel, an office and a home. It forgets all but one at every power-on. | **Fixed here, opt-in.** `tools/deploy_tony.sh --disable-vendor-wifi` turns the service off, only if a saved network exists. It is off on our robot. The same service also cut a working link at boot and left the robot off the network. See [guide chapter 13](guide/13-venue-wifi.md) and [the Wi-Fi investigation](wifi-investigation.md). |
| B5 | **`RunAction` silently ignores a new action while one is still running.** It gives no error and no queue. | Read the code in `RPCServer.py`: it starts a new action only if the old one has finished, and otherwise does nothing. We did not see a skipped action on the robot, so this comes from reading the code. | Chained moves can be skipped without any message. | **Workaround.** E2 waits the full time of each action file before the next one. |
| B6 | **The Wi-Fi link drops for a few seconds.** The driver cannot answer a "BSS transition" request (an 802.11v steering message) from the mesh router. The log says `Unknown Frame: category 0xa, action 0x8`. | About 300 disconnect lines in one day on a strong signal (-44 dBm, 5 GHz). The drops match the time of those frames. | Video freezes, the app loses the robot, SSH stops for a few seconds. | **Open.** See also [the Wi-Fi investigation](wifi-investigation.md): the mesh also refuses quick re-joins, and the robot sometimes joins a node and gets no IPv4 address. Best fix is on the router: switch off 802.11v and band steering, or give the robot its own network name. A driver and firmware update may help (see O1), but we have not proven it. |
| B7 | **The small `WonderEcho Pro` voice module cannot learn a second wake word.** Only "Hello Hiwonder" works on the factory English firmware. | Heard the module's wake message for "Hello Hiwonder". No way to teach "Hi E2" was found. The forum has an unanswered request. | The robot cannot be called by a name of your choice. | **Open.** Options: keep "Hello Hiwonder", use a software wake word on the Pi, or a wake button in the app. |
| B8 | **The robot can be "connected" to Wi-Fi with no IPv4 address.** NetworkManager accepts IPv6 alone, and the factory service checks only the network name. | Real boots and a controlled test. One node gave an address in 4 to 10 seconds every time. A second, weaker node gave none, or one after 73 seconds. | The robot is on but nobody can reach it. Nothing retries. | **Fixed here, partly.** A missing IPv4 address now counts as a failed join (`ipv4.may-fail no`, 20-second limit), and E2's Wi-Fi watchdog joins again and names the failed step. Why the second node gave no address is not proven. See [the Wi-Fi investigation](wifi-investigation.md). |
| B9 | **Wi-Fi errors point to the wrong cause.** NetworkManager said `ssid-not-found` when the network was in the scan list. The factory log says "Connected" when only the name is active. | Boot logs. See [the decoder](decoder.md). | A person looks for a missing network when the real problem is a slow or refused join. | **Fixed here.** [decoder.md](decoder.md) says what the messages mean. E2 and the app report the five named Wi-Fi steps (see the [glossary](glossary.md)). |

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
| O10 | **The Wi-Fi radio is old technology.** The chip is a Broadcom/Cypress BCM4345/6 (CYW43455) on the Raspberry Pi 5 board. Its firmware is dated 29 Aug 2023 (version 7.45.265). | Wi-Fi 5 (802.11ac), 2.4 and 5 GHz only. | Wi-Fi 6 (2019), Wi-Fi 6E (adds 6 GHz) and Wi-Fi 7 (2024) | The robot cannot join a Wi-Fi 7 or 6 GHz-only network, and it copes badly with mesh steering (B6, B10). A USB Wi-Fi 6 adapter is an option, but we have not tried it. |

How to update safely: take a full SD-card image first (see [guide chapter 11](guide/11-safety-and-limits.md)), update one part at a time, and check that the robot still gets up, sees, speaks and answers the app after each part.

---

## 3. Missing (should be there from the start)

| # | What is missing | Why a robot needs it | What we did |
|---|---|---|---|
| M1 | **Clean shutdown at low battery.** The factory software keeps running until the power dies. | The files can be damaged when the power cuts in the middle of a write. | **Fixed here.** E2 warns at about 30 %, goes still at 25 % and powers off cleanly at 20 %, after saying so. |
| M2 | **Battery in percent and minutes.** The factory shows volts, and the volts are wrong (B1). | A person wants to know how long is left, not a voltage. | **Workaround.** E2 gives a percent and minutes, marked "~" because it is an estimate. A real fuel gauge (hardware) is still missing. |
| M3 | **A real-time clock.** The robot forgets the time when the power is off. | Logs, timers and greetings depend on the time. | **Workaround.** E2 uses only the monotonic clock for timers. The time of day comes from the network. |
| M4 | **Getting up by itself.** The factory robot waits for a button in the app. | A real robot should stand up when it is switched on, or after a fall, with no human. | **Fixed here.** E2 reads the tilt sensor, picks the right factory get-up action, and makes up to 3 tries in 10 minutes. |
| M5 | **A safe way to change Wi-Fi at a new place.** | A robot is carried between a home, a hotel and an office. | **Fixed here, partly tested.** The app has a Wi-Fi screen with the five steps. Saved networks have a kind (home, phone hotspot, other) and are never deleted by mistake. A watchdog scans every 10 seconds and joins the best saved network in range, and joins again when there is no address. The phone hotspot is the way in at a new place. The saved networks and the watchdog's reporting run on the robot. The seeking and the repair are tested on a laptop only. See [guide chapter 13](guide/13-venue-wifi.md). |
| M6 | **Power-loss-safe updates.** | A cut during an update should never leave half a program. | **Fixed here** for our own code: files go to a new folder, are flushed to disk, then swapped in one step. The old copy is kept. |
| M7 | **A recovery image and a backup tool.** | A damaged SD card should be fixed in minutes. | **Open.** We asked Hiwonder for a factory image. You can take your own image with Raspberry Pi Imager. |
| M8 | **A password on the control port.** The ports on the robot have no login. | Anyone on the same Wi-Fi can move or shut down the robot. | **Open.** Accepted for a home network. It is not safe for a public Wi-Fi. At a venue, use the robot's hotspot or a phone hotspot. |
| M9 | **A watchdog for actions.** A loop with `times=0` runs forever if the phone drops. | The robot should stop if its controller disappears. | **Fixed here.** The app sends a heartbeat and has a Stop button. E2 never sends `times=0`. |
| M10 | **Voice chat without long pauses.** A reply takes 5 to 7 seconds. | A natural talk needs a fast reply. | **Open.** Needs a streaming voice, and a way to stop the robot hearing itself. |
| M11 | **A good microphone for a noisy room.** | The small module is far from the mouth and weak in a noisy room. | **Workaround.** Our software adapts to the room noise and keeps the first half second of speech. A small USB microphone near the speaker is the likely real fix. |
| M12 | **Source code and documents.** | To understand and extend the robot. | **Open.** Requested from Hiwonder. We never copy their code into this repository. |
| M13 | **A way to see what the robot hears and says.** | To trust it and fix problems. | **Fixed here.** E2's status feed shows what he heard, what he said and why he did not hear. |
| M14 | **Power saving when idle.** | The battery lasts about an hour. | **Fixed here, partly.** After 3 quiet minutes the camera goes off. The servos still hold the robot up, so the saving is small. |
| M15 | **Messages a person can read.** The Raspberry Pi, Linux and the factory software report codes such as `reason=3`, `status_code=16`, `exit code 4` and an empty `ERROR:multi_control_client:`. | A person cannot tell what is wrong, and a wrong guess costs hours. | **Fixed here, partly.** [decoder.md](decoder.md) translates the codes we met. [glossary.md](glossary.md) names the steps. E2's status feed already says what he heard and why not. Wi-Fi steps in the app and in E2 are the next job. |
| M16 | **A lean system.** The robot runs about 13 services that a robot does not need: printing (`cups`, `cups-browsed`), a mobile-modem manager (`ModemManager`), a desktop (`lightdm`, `colord`, `udisks2`, `accounts-daemon`), a container runtime (`containerd`) and others. A desktop remote-control service (`wayvnc`, port 5900) also runs. | They use memory, CPU and some battery. Each open port is more to defend: the printing service listens on port 631 and the remote desktop on 5900 (see [security.md](security.md)). | **Open.** The app lists them (Health, Services). We have switched none off, because they belong to the factory image and we ask before changing anything outside E2's folder. |
| M17 | **A charge indicator and a charge limit.** The charger gives no sign that the pack is full, so you cannot tell when charging will finish. It also has no setting to stop at about 90 %. | A lithium pack lasts longer when it is not kept at 100 %. A person should not have to guess when to unplug. | **Open.** Nothing in the robot or in E2 reads the charge state. The battery count and the display voltage are the only guides. To measure the real charging time, note the time and the display voltage when you plug in and when you unplug. A mains timer plug can limit the charge time, but we have not tested one. |

---

## How to add to this list

Write one row. Say what is wrong, how you know, what it causes and what you did. Do not guess. If you did not measure it, say "not measured".
