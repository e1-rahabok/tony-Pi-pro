# Start here: the goal, and what we changed

This page explains **why** this project exists and **what we built**. Read it first. Then the other chapters will make sense.

## The goal: a real robot

Most toy robots are remote controls with legs. You open an app, you press buttons, the robot moves. Without the app, the robot does nothing.

We wanted the opposite. **E2 should be a real robot.** That means:

- It is **not tied to an app or a controller**.
- You switch it on. It **gets up by itself**. It looks around. It says hello.
- Its **camera and voice chat start by themselves**. Nobody has to press anything.
- It talks with you, remembers you, and looks after its own battery.
- It is a small presenter's helper. It stays on your desk, in about a 10 cm square. It does not walk around.

The phone app still exists. It is a **dashboard**: a window you can look through to see what the robot sees, hears and feels. It is useful for watching and for fixing problems. The robot never needs it.

```mermaid
flowchart LR
    subgraph Before["Before: the factory way"]
        P1[Phone app] -->|you press buttons| R1[Robot]
    end
    subgraph After["After: our way"]
        R2[Robot E2<br/>acts by itself]
        P2[Phone app<br/>optional dashboard] -.->|only watches| R2
    end
```

### What happens at power-on

![What happens when you flip the power switch](img/power-on-timeline.svg)

No human is needed in this picture. This is the main test of "a real robot".

## What we changed inside the robot

We did **not** write a robot from nothing. The factory software already moves the servos and runs the camera. We kept it, and put our own program next to it.

| Change | What it does | Why we did it |
|---|---|---|
| **Gemini instead of OpenAI** | The factory chat used OpenAI. We changed it to use Google Gemini for listening, seeing, thinking and speaking. | One account to pay and manage. Gemini can look at a camera picture and answer. |
| **E2's own program** (`tony.service`) | A Python program that starts at power-on. It decides when to speak, move, sleep and shut down. | We can change E2 without touching the factory software. |
| **Gets up by itself** | A tilt sensor tells E2 if he is lying on his front or back. He runs the factory "stand up" move. | A robot that falls over should not wait for a person. At most 3 tries in 10 minutes. |
| **Looks around, then says hello** | He looks left, right and ahead, takes a picture each time, then says one short, funny sentence about what he saw. | Like a person waking up and taking in the room. |
| **Happy dance on the spot** | The robot's own wave, squat and twist, then one step forward, back, left and right, with the head swaying. It happens while he says hello. About 18 seconds, never further than 5 cm from where he started. | He should wake up happy and show that he can move. |
| **Dance button** | The factory's four music dances and a few short moves, started from the app. One at a time, with Stop. | A class can see him dance without voice commands. |
| **Personality** | A "character sheet" tells Gemini: be a happy three-year-old with grown-up knowledge, tell clever jokes, answer the question first. | Makes him pleasant to be near. |
| **Conversation that stays open** | After the wake word, he listens for 30 seconds. You can ask again with no wake word. | Saying "Hello Hiwonder" every time is tiring. |
| **Better listening** | The microphone trigger follows the room's noise. A short pause does not cut you off. Quiet speech is made louder before it is sent. | The first version missed words in a noisy room. |
| **Remembers people** | A small database keeps notes. A face-recognition model can learn faces you allow. | He should know who he is talking to. |
| **Own Google account and Google Photos** | When asked, he takes a picture and uploads it to Google Photos in his own account. The permission is "add only". | Photos are not lost if the robot is damaged. He cannot read or delete anything in the account. |
| **Battery: percent and minutes** | He shows a run-time estimate such as "~78 %, about 47 minutes". Warnings at 30 % and 25 %. A clean shutdown at 20 %. | The robot's battery sensor was found to be wrong (see below). A flat battery can damage the memory card. |
| **Clean shutdown, with steps** | He stops moving, says goodbye, stops the factory software, saves files, then powers off. Each step is reported. | Cutting power while the robot writes files can break the operating system. |
| **Sleep mode** | After 3 quiet minutes the camera turns off and he stops fidgeting. He keeps standing. The wake word, a typed message or the app's Wake button wakes him. | Saves power and heat. |
| **Safe updates** | New code is copied to a new folder, checked, then swapped in with one rename. The memory database uses safe-write settings. | A power cut during an update must not break the robot. |
| **Timers that ignore the clock** | All timers use a stopwatch that cannot jump. | The robot has no clock chip. After a long power-off, the network fixed the time by hours. That made the battery estimate read 0 %. See [chapter 10](10-troubleshooting.md). |
| **Status feed** (port 9040) | A small web service that gives status, the chat history, a camera view and a few buttons. | The app and any browser can read what E2 is doing. |
| **Small patches to the factory software** | Added `GetBattery`, `Shutdown`, `Reboot` and a head-move call. Kept in `robot-patches/`. | The factory software had no way to do these. |

### Why the robot's battery number cannot be trusted

The control board reports a battery number. It read about "12.6 V" when the pack was full **and** when it was almost empty. So it does not follow the real battery. E2 uses a **run-time estimate** instead: it assumes a full battery at switch-on and counts down over 60 minutes to the 20 % line. The app marks this estimate with "~". The weak point: after a restart, the estimate starts again at 100 %, so it can be too high. The proper fix is to measure a full discharge once. This is still to do.

## What we changed in the app

The factory app is a remote control. Ours is a dashboard. It is written for one robot, and it looks best on a foldable phone.

### 1. The Connect screen

![The Connect screen: robot detected](img/connect-screen.png)

- A full-screen photo of the robot is the background. The text sits on glass-like panels.
- It **looks for the robot by itself** every 12 seconds and shows **when it last answered**, for example "Detected at 8:31 am".
- If the robot does not answer, the card turns amber and shows when it was last seen.
- A **Last session** card shows when the last session ended, how long it lasted, how it ended, and the battery then.
- There is only **one robot**. There is no list to choose from.
- A small line says the app is built for Honor Magic foldable phones.

![The Connect screen: robot not detected, with the manual address box](img/connect-not-detected.png)

If automatic discovery fails (some networks block it), tap **Enter address** and type the robot's IP address.

### 2. The dashboard

![The dashboard](img/dashboard.png)

*This picture was made with the test robot from [chapter 6](06-run-without-a-robot.md), so the camera shows a fake picture and the chat is made-up text.*

| Area | What it shows |
|---|---|
| **Camera** (top left) | What the robot sees, with a LIVE badge. It is small on purpose, so the other panels fit. When E2 sleeps, it says so. |
| **Health** (bottom left) | A battery ring in percent and minutes. Then E2's state, Wi-Fi strength, CPU temperature, Gemini calls and errors, and the camera state. Then who he sees, when he was last woken, and whether face recognition is ready. Tap it to open the full Health view. |
| **Gemini chat** (right) | Green **Heard** bubbles show what E2 understood from your voice. Purple **E2** bubbles show what he said. This is how you check that he really understood you. |
| **Type to E2** | Type a message instead of speaking. It follows the same path as speech. |
| **Mute and Wake** | Mute stops him speaking. Wake turns the camera on after sleep. |
| **STOP** | A large bar at the bottom that is always visible. |
| **Power menu** | Get up, Restart, Shut down, Disconnect. |

### 3. Health and history

Tap the health panel on the dashboard. A full-screen view opens with six sections: Battery, CPU and memory, Wi-Fi, Services, Gemini and Runs. The robot saves one sample a minute, so the charts cover earlier runs too, and the app keeps a copy you can read when the robot is off.

![The Battery section: the chart, the 30 % and 20 % lines, and the time left for four kinds of use](img/health-battery.png)

The Battery section shows E2's estimate, the lines where he warns (30 %) and shuts down (20 %), and how long he can run if he only sleeps, only waits, only chats, or only moves. A dashed line marks each voltage you typed, so you can see how the estimate and the display compare.

![The Services section: 19 named services in three groups, and the others that run](img/health-services.png)

The Services section lists the factory software, E2, the network services and the sound server. It also names the other services that run on the robot.

*These two pictures are from the real robot.*

### 4. A shutdown you can trust

The app does **not** only send "shut down" and then claim the robot is off. It shows what the robot reports, step by step, and waits until the robot **stops answering**. Only then does it say "should be off".

![Confirm before shutting down](img/shutdown-confirm.png)

![Shutdown steps, then waiting for the robot to go quiet](img/shutdown-progress.png)

The last step cannot be proven. A robot that is off cannot say "I am off". The words "should be off" are chosen on purpose.

### 5. Other app changes

- **Honest battery:** shows "~78 %" with the "~" because it is an estimate.
- **Foldable friendly:** folding or unfolding does not restart the screen or drop the connection. The keyboard does not close the text box.
- **Safe by default:** the app stops any mode it started when the screen locks or the app leaves the screen.
- **Android 17 permission:** the app asks for "local network" access, which newer Android needs to talk to a device in your home.
- **Dark theme** with a violet and cyan colour scheme.

## What we did **not** do

- E2's own arm moves are off. The head and the short wake-up dance (factory wave, squat and twist, plus four single steps) have run on the real robot. Left and right step lengths are a measurement made with the factory app, and were not re-measured through E2.
- Streaming, real-time voice (no pauses) is not built. A reply takes about 5 to 7 seconds.
- A second custom wake word ("Hi E2") is not working. The voice module only knows "Hello Hiwonder".
- Wi-Fi for a new place (hotel, office) is built: saved networks in an order, a Wi-Fi screen in the app, and a watchdog on the robot ([chapter 13](13-venue-wifi.md)). The seeking, the repair and the phone-hotspot join have not been tested on a real failure.

Next: [1. The big picture](01-big-picture.md).
