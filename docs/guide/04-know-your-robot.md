# 4. Know your robot

**Goal:** find your robot on the network and log in to it. Also learn which of its parts we use.

## The hardware, from the outside in

```mermaid
flowchart TB
    subgraph Body["TonyPi Pro body"]
        PI["Raspberry Pi 5<br/>the computer"]
        CTRL["Servo controller board<br/>moves the joints, reads battery"]
        SERVO["Servos<br/>16 body + 2 head"]
        IMU["IMU<br/>tilt sensor"]
        CAM["USB camera<br/>on the head"]
        VOICE["WonderEcho Pro<br/>mic + speaker + wake word"]
        BATT["Battery pack<br/>11.1 V"]
    end
    PI --- CTRL --- SERVO
    CTRL --- IMU
    PI --- CAM
    PI --- VOICE
    BATT --> CTRL --> PI
```

| Part | What E2 uses it for |
|---|---|
| **Raspberry Pi 5** | A small computer. It runs everything: Linux and two programs. |
| **Servo controller board** | A servo is a small motor that turns to a set angle. The Pi tells the board "move servo 3 to this angle". The board also measures battery voltage, **but see the warning below**. |
| **Servos** | 16 bus servos in the body (they share one data wire). 2 PWM servos in the head (controlled by pulses): pitch (up and down) and yaw (left and right). E2 moves the head, arms and legs a little. `TONY_ARMS=0` or `TONY_LEGS=0` turns a part off. |
| **IMU** | A tilt sensor. It tells E2 if the robot is upright, on its front, or on its back. Then E2 can get up by itself. |
| **Camera** | What E2 "sees". Sent to Gemini and shown in the app. |
| **WonderEcho Pro voice module** | A small USB board. It has a microphone, a speaker output and a chip. The chip listens for the wake word "Hello Hiwonder" (the words that start a talk). When it hears them, it sends five bytes (`AA 55 03 00 FB`) down a USB serial line. It plays no sound by itself. |
| **Other sensors** | The robot also has an ultrasonic sensor (it measures distance with sound) and other extra parts. **E2 does not use them.** Voice and vision are enough for a co-presenter (a helper in a talk). |

> **Battery warning.** The controller board reports a number that does **not** follow the real pack voltage. It showed the same "12.6 V" reading when the pack was full and when it was nearly flat. So E2 does not trust this number. It uses a **run-time estimate** instead (a guess from how long it has run since the last charge). The **motors** also report the voltage they get, and that number does follow the pack and the charger cable. E2 reads it to correct the estimate and to see the cable. See [chapter 7](07-e2-on-the-robot.md) and [chapter 10](10-troubleshooting.md).

## Find the robot on your network

Set up the robot with Hiwonder's own app, and follow their manual. The robot then joins your Wi-Fi. Your router gives it an IP address (its number on the network). This address **can change**, so never hard-code it (never write it fixed into code).

**Option A: discovery (what the app does).** Discovery means finding the robot automatically. The robot answers a broadcast message (a message sent to every device on the network). Run:

```bash
python tools/probe_robot.py --discover
```

It sends the text `LOBOT_NET_DISCOVER` to UDP port 9027. UDP is a simple way to send short messages. A port is a numbered door on a computer. The script prints the robot's address and its reply, for example `TONYPIPRO_2.0:<serial number>`.

**Option B: your router.**

1. Open your router's app or web page.
2. Look at the list of devices on the network.
3. Find a name like `raspberrypi`, or a Raspberry Pi hardware address.

**Option C: from the robot.** If the robot has a screen and keyboard, run `hostname -I`.

Check that you can reach it:

```bash
ping <robot-ip>
python tools/probe_robot.py <robot-ip>
```

`probe_robot.py` is read-only. It asks the robot a few harmless questions and prints the answers. It changes nothing.

## Log in with SSH

SSH is a safe way to type commands on another computer.

```bash
ssh -i ~/.ssh/tonypi_ed25519 pi@<robot-ip>
```

The first time, it asks if you trust the machine. Type `yes`. You are now typing commands **on the robot**. These commands are useful:

| Command | Does |
|---|---|
| `uptime -p` | how long it has been on |
| `journalctl -u tonypi.service -n 30` | last lines of the vendor service's log. A service is a program that runs in the background. A log is its record of events. The vendor is Hiwonder, the maker. |
| `systemctl is-active tonypi.service` | `active` when running |
| `vcgencmd get_throttled` | `throttled=0x0` means no power problems |
| `exit` | leave |

## The ports on the robot

| Port | Who listens | What it is for | Example |
|---|---|---|---|
| **UDP 9027** | vendor | Discovery | send `LOBOT_NET_DISCOVER` |
| **HTTP 9030** | vendor | Commands, in JSON-RPC. HTTP is the protocol of web pages. JSON is a text format for data. JSON-RPC sends commands as JSON. | `POST /` with `{"jsonrpc":"2.0","method":"echo","params":["hi"],"id":1}` |
| **HTTP 8080** | vendor | Camera video (MJPEG: a stream of pictures) | `http://<ip>:8080/?action=snapshot` |
| **HTTP 9040** | **E2** | Status, transcript, snapshot, video, buttons | `http://<ip>:9040/status` |
| **TCP 9026** | vendor | Sets the Wi-Fi name and password | not used by our app |
| **TCP 22** | Linux | SSH | `ssh pi@<ip>` |

**None of these has a password.** Anyone on the same Wi-Fi can use them. This was accepted for a home network. Do not let people on the internet reach the robot. Think carefully before you use it on a hotel or conference network (see [chapter 11](11-safety-and-limits.md)).

Try the status page after E2 is installed ([chapter 7](07-e2-on-the-robot.md)). Open `http://<robot-ip>:9040/status` in a browser. It is a page of JSON. It shows the battery, the camera and what E2 is doing.

## Facts we learned about the vendor software

It took us time to find these facts. They will save you time.

1. **The camera is only live while a "mode" is loaded.** A mode is one of the factory functions. After a mode is unloaded, port 8080 keeps sending the **last frame frozen** (the last picture, not moving). It still answers "200 OK" (the web code for success). So a new frame does not prove the camera is on. (This is why E2 owns the camera, and the app reads from E2.)
2. **`GetRunningFunc` lies.** It always answers "none". The app must remember which mode it loaded.
3. **A heartbeat keeps a mode alive.** A heartbeat is a signal that the app sends again and again. If the app stops calling `Heartbeat` for 7 seconds, the robot unloads the mode. That does **not** stop a running action. So **never send an action that repeats forever** (`times=0`).
4. **Stand up** uses `stand_up_front` or `stand_up_back`. The tilt sensor decides which one. These are action groups (saved sets of movements). You can run them yourself with the vendor's `RunAction`.
5. **Modes** 13 to 18 are the AI modes (chat, action, ball kick, tracking, scene description, weather). E2 replaces them with its own program. But the vendor's chat mode is a good first test of the robot's microphone and speaker.
6. **The head** is two PWM servos. ID 1 is pitch and ID 2 is yaw. A pulse of 1500 is the centre. Hiwonder staff say the same in their forum answers.

## The Hiwonder community

Hiwonder runs a support forum (a website for questions) at <https://forum.hiwonder.com>. It is young: its oldest topics date from April 2026. It has no TonyPi section. Almost everything is in its **Technical Support** category. A staff member or an AI assistant usually answers first. These topics help us:

- **WonderEcho voice box** problem solving (the wake phrase and the serial bytes above).
- A thread that asks for custom English wake-word firmware (the program inside the chip). It had no solution when we read it.
- **TonyPi head stuck**: it confirms the head's two PWM servos and their centre.
- **Factory images and source code** are shared privately. An image is a full copy of the robot's software. Reply to the thread with your forum account. Staff then send a download link by private message.

The forum's automatic answers are only hints. Check them before you believe them.

## Safety before you move anything

> **Put the robot on its stand, feet off the ground, for any test that could make it move.** Keep the Stop button within reach. Never loop an action forever. Keep it away from table edges. To switch it off, use the app's **Shut down**, or `sudo poweroff` over SSH. Do not use the power switch while it is running (see [chapter 11](11-safety-and-limits.md)).

## You are done when

- You know your robot's address and can `ping` it.
- `python tools/probe_robot.py <robot-ip>` prints answers.
- You can log in with SSH.

Next: [5. Build and install the app](05-build-the-app.md).
