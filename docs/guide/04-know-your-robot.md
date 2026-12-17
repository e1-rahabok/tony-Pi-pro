# 4. Know your robot

**Goal:** find your robot on the network, log in to it, and understand which parts of it we use.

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
| **Raspberry Pi 5** | Runs everything. Linux, two programs. |
| **Servo controller board** | The Pi tells it "move servo 3 to this angle". It also measures battery voltage, **but see the warning below**. |
| **Servos** | 16 bus servos in the body and 2 PWM servos in the head (pitch, yaw). E2 uses only the **head** for gestures by default. |
| **IMU** | Tells E2 whether the robot is upright, lying on its front, or on its back, so it can get up by itself. |
| **Camera** | What E2 "sees". Sent to Gemini and shown in the app. |
| **WonderEcho Pro voice module** | A small USB board with a microphone, a speaker output and a chip that listens for the wake word "Hello Hiwonder". When it hears it, it sends five bytes (`AA 55 03 00 FB`) down a USB serial line. It plays no sound by itself. |
| **Other sensors** | The robot also has an ultrasonic distance sensor and other accessories. **E2 does not use them.** Voice and vision are enough for a co-presenter. |

> **Battery warning.** The controller board reports a number that does **not** follow the real pack voltage: it showed the same "12.6 V" reading whether the pack was full or nearly flat. E2 therefore does not trust it, and uses a **run-time estimate** instead. See [chapter 7](07-e2-on-the-robot.md) and [chapter 10](10-troubleshooting.md).

## Find the robot on your network

The robot joins your Wi-Fi when you configure it with Hiwonder's own app (follow their manual). Its address then comes from your router and **can change**, so never hard-code it.

**Option A: discovery (what the app does).** The robot answers a broadcast message. Run:

```bash
python tools/probe_robot.py --discover
```

It sends the text `LOBOT_NET_DISCOVER` to UDP port 9027 and prints the reply, for example `TONYPIPRO_2.0:<serial number>`, with the robot's address.

**Option B: your router.** Open your router's app or web page and look at connected devices for one named like `raspberrypi` or with a Raspberry Pi hardware address.

**Option C: from the robot.** If you have a screen and keyboard on it, run `hostname -I`.

Check that you can reach it:

```bash
ping <robot-ip>
python tools/probe_robot.py <robot-ip>
```

`probe_robot.py` is read-only: it asks the robot a few harmless questions and prints the answers.

## Log in with SSH

```bash
ssh -i ~/.ssh/tonypi_ed25519 pi@<robot-ip>
```

The first time it asks whether to trust the machine. Type `yes`. You are now typing commands **on the robot**. Useful ones:

| Command | Does |
|---|---|
| `uptime -p` | how long it has been on |
| `journalctl -u tonypi.service -n 30` | last lines of the vendor service's log |
| `systemctl is-active tonypi.service` | `active` when running |
| `vcgencmd get_throttled` | `throttled=0x0` means no power problems |
| `exit` | leave |

## The ports on the robot

| Port | Who listens | What it is for | Example |
|---|---|---|---|
| **UDP 9027** | vendor | Discovery | send `LOBOT_NET_DISCOVER` |
| **HTTP 9030** | vendor | Commands, in JSON-RPC | `POST /` with `{"jsonrpc":"2.0","method":"echo","params":["hi"],"id":1}` |
| **HTTP 8080** | vendor | Camera video (MJPEG) | `http://<ip>:8080/?action=snapshot` |
| **HTTP 9040** | **E2** | Status, transcript, snapshot, video, buttons | `http://<ip>:9040/status` |
| **TCP 9026** | vendor | Sets the Wi-Fi name and password | not used by our app |
| **TCP 22** | Linux | SSH | `ssh pi@<ip>` |

**None of these has a password.** Anyone on the same Wi-Fi can use them. This was accepted for a home network. Do not expose the robot to the internet and think twice before using it on a hotel or conference network (see [chapter 11](11-safety-and-limits.md)).

Try the status door once E2 is installed ([chapter 7](07-e2-on-the-robot.md)) by opening `http://<robot-ip>:9040/status` in a browser. It is a page of JSON: battery, camera, what E2 is doing.

## Facts we learned about the vendor software

These cost time to discover. They save you time.

1. **The camera is only live while a "mode" is loaded.** After a mode is unloaded, port 8080 keeps serving the **last frame frozen**, and it still answers "200 OK". A frame arriving does not prove the camera is on. (This is why E2 owns the camera and the app reads from E2.)
2. **`GetRunningFunc` lies.** It always answers "none". The app has to remember which mode it loaded.
3. **A heartbeat keeps a mode alive.** If the app stops calling `Heartbeat` for 7 seconds, the robot unloads the mode. That does **not** stop a running action, so **never send an action that repeats forever** (`times=0`).
4. **Stand up** is done by `stand_up_front` or `stand_up_back`, chosen from the tilt sensor. You can run these action groups yourself with the vendor's `RunAction`.
5. **Modes** 13 to 18 are the AI modes (chat, action, ball kick, tracking, scene description, weather). E2 replaces them with its own program, but the vendor's chat mode is a useful first test of the robot's microphone and speaker.
6. **The head** is two PWM servos: ID 1 is pitch and ID 2 is yaw, and a pulse of 1500 is centred. Hiwonder staff's forum answers say the same.

## The Hiwonder community

Hiwonder runs a support forum at <https://forum.hiwonder.com>. It is young (its oldest topics date from April 2026) and has no TonyPi section. Its **Technical Support** category holds almost everything, and a staff or AI assistant usually answers first. Helpful for us:

- **WonderEcho voice box** troubleshooting (the wake phrase and the serial bytes above), and a thread asking for custom English wake-word firmware that had no resolution when we read it.
- **TonyPi head stuck**: confirms the head's two PWM servos and their centre.
- **Factory images and source code** are shared privately. You reply to the thread with your forum account and staff send a download link by private message.

Treat the forum's automated answers as hints to verify, not facts.

## Safety before you move anything

> **Put the robot on its stand, feet off the ground, for any test that could make it move.** Keep the Stop button within reach. Never loop an action forever. Keep it away from table edges. Switch it off with the app's **Shut down**, or over SSH with `sudo poweroff`, not by flipping the switch while it is running (see [chapter 11](11-safety-and-limits.md)).

## You are done when

- You know your robot's address and can `ping` it.
- `python tools/probe_robot.py <robot-ip>` prints answers.
- You can log in with SSH.

Next: [5. Build and install the app](05-build-the-app.md).
