# Start here: the goal, and what we changed

This page explains **why** this project exists and **what we built**. Read it first. Then the other chapters will be easier to understand.

## The goal: a real robot

Most toy robots are like remote-control toys with legs. You open an app. You press buttons. The robot moves. Without the app, the robot does nothing.

We wanted the opposite. **E2 should be a real robot.** That means:

- It does **not need an app or a controller**.
- You switch it on. It **gets up by itself**. It looks around. It says hello.
- Its **camera and voice chat start by themselves**. Nobody has to press anything.
- It talks with you and remembers you. It looks after its own battery.
- It is a small helper for a presenter (a person giving a talk). It stays on your desk, in a square of about 10 cm. It does not walk around.

The phone app still exists. It is a **dashboard** (a screen that shows information). It is like a window. It shows what the robot sees, hears and feels. Use it to watch the robot and to fix problems. The robot never needs it.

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

No person is needed in this picture. This is the main test of "a real robot".

## What we changed inside the robot

We did **not** write the robot's software from nothing. The factory software (the maker's programs) already moves the servos and runs the camera. A servo is a small motor that moves a joint. We kept the factory software. We put our own program next to it.

| Change | What it does | Why we did it |
|---|---|---|
| **Gemini instead of OpenAI** | The factory chat used OpenAI (another AI company). We changed it to use Google Gemini (Google's AI service). Gemini does the listening, seeing, thinking and speaking. | You pay for and manage one account. Gemini can look at a camera picture and answer. |
| **E2's own program** (`tony.service`) | A program in Python (a programming language). It starts at power-on. It decides when to speak, move, sleep and shut down. | We can change E2 without touching the factory software. |
| **Gets up by itself** | A tilt sensor tells E2 if he is lying on his front or back. Then he runs the factory "stand up" move. | A robot that falls over should not wait for a person. He tries at most 3 times in 10 minutes. |
| **Looks around, then says hello** | He looks left, right and up. He takes a picture each time. He waves. Then he says one short hello, different each time. | Like a person waking up and taking in the room. |
| **Shows when to speak** | He nods when he is ready to listen, tilts his head while working something out, looks towards your face and waves goodbye. | A talk with him feels like a talk with a person. |
| **Moves as he talks** | His head, arms and legs move a little while he speaks. He takes one little step forward and back now and then, but does not walk. A break dance at wake-up can be switched on. | A child does not stand still. |
| **Dance button** | The factory's four music dances and a few short moves. You start them from the app. They run one at a time, and you can press Stop. | A class can see him dance without voice commands. |
| **Personality and voice** | A "character sheet" (a text of instructions) tells Gemini to be a three-year-old super genius with Google as his brain: childlike to chat with, and able to explain things properly. The voice is a youthful one, told to talk like a small child. | It makes him nice to be with. |
| **Live conversation** | After a wake word, your voice goes to Gemini as you speak, and he answers in about a second. | A talk without long waits. |
| **Two wake words** | "Hello Hiwonder" (the voice module) and "Hey E2" (software on the robot). | He has a name of his own. |
| **Conversation that stays open** | A wake word is a phrase that wakes him. After it, he listens for 30 seconds. You can ask again with no wake word. | Saying a wake word every time is tiring. |
| **Better listening** | In turn by turn, the level that starts a recording follows the room's noise. A short pause does not cut you off. E2 makes quiet speech louder before sending it. | The first version missed words in a noisy room. |
| **Remembers people** | A small database (an organised store of data) keeps notes. A face-recognition model (a program that knows faces) can learn faces you allow. | He should know who he is talking to. |
| **Own Google account and Google Photos** | When you ask, he takes a picture. He uploads it to Google Photos in his own account. The permission is "add only". | Photos are not lost if the robot breaks. He cannot read or delete anything in the account. |
| **Battery: percent and minutes** | He shows an estimate (a careful guess) such as "~78 %, about 47 minutes". It is based on how long he has run since the last charge. The motors' voltage can correct it upwards. He warns at 30 % and 25 %. At 20 % he does a clean shutdown (a safe power off). | We found that the robot's battery sensor is wrong (see below). An empty battery can damage the memory card. |
| **Sees the charger cable** | He says when the cable goes in or out. While charging he gives no battery warning and does not shut down. | No false alarms on the charger. |
| **Never just silent** | With no network, or with the day's speech used up, he plays a saved sentence or two beeps. | A silent robot looks broken. |
| **Weak Wi-Fi** | He moves from a weak access point to a much stronger one of the same network. | He is often carried around. |
| **Clean shutdown, with steps** | He stops moving and says goodbye. He stops the factory software and saves files. Then he powers off. He reports each step. | If power stops while the robot writes files, the operating system (its main software) can break. |
| **Sleep mode** | After 3 quiet minutes the camera turns off. He stops making small movements. He keeps standing. To wake him, say the wake word, type a message, or press the app's Wake button. | Saves power and heat. |
| **Safe updates** | New code is copied to a new folder and checked. Then one rename puts it in place. The memory database uses safe-write settings. | A power cut during an update must not break the robot. |
| **Timers that ignore the clock** | All timers use a kind of stopwatch that cannot jump. | The robot has no clock chip (a part that keeps time without power). After a long power-off, the network corrected the time by hours. That made the battery estimate show 0 %. See [chapter 10](10-troubleshooting.md). |
| **Status feed** (port 9040) | A small web service (a program that answers over the network). It gives status, the chat history, a camera view and a few buttons. A port is a numbered entry point. | The app and any web browser can read what E2 is doing. |
| **Small patches to the factory software** | A patch is a small change to a program. We added `GetBattery`, `Shutdown`, `Reboot`, a command to move the head and arms, and a command to read the motors' voltage. The patches are kept in `robot-patches/`. | The factory software had no way to do these. |

### Why the robot's battery number cannot be trusted

The control board (the circuit board that controls the motors) reports a battery number. It read about "12.6 V" when the pack was full **and** when it was almost empty. So it does not follow the real battery.

E2 uses a **run-time estimate** instead. It counts the minutes he has run since the last charge, and saves the count, so a restart does not reset it. The app marks this estimate with "~". The motors report a voltage that does follow the pack. E2 uses it to correct the count upwards ([design.md](../design.md), Battery).

The weak point is this. The count is a guess. We have not yet measured a full run from full to empty.

## What we changed in the app

The factory app is a remote control. Ours is a dashboard. It is made for one robot. It looks best on a foldable phone (a phone that opens like a book).

### 1. The Connect screen

![The Connect screen: robot detected](img/connect-screen.png)

- A full-screen photo of the robot is the background. The text is on panels that look like glass.
- It **looks for the robot by itself**: every 2 seconds while he is not found, every 12 seconds once he is. On a phone hotspot it tries every address of the network, so you do not need to type one. It shows **when the robot last answered**, for example "Detected at 8:31 am".
- If the robot does not answer, the card turns amber (orange-yellow). It shows when the robot was last seen.
- A **Last session** card shows when the last session ended and how long it lasted. It also shows how it ended and the battery at that time.
- There is only **one robot**. There is no list to choose from.
- A small line says the app is built for Honor Magic foldable phones.

![The Connect screen: robot not detected, with the manual address box](img/connect-not-detected.png)

Discovery means the app finds the robot by itself. Some networks block it. If it fails, tap **Enter address**. Then type the robot's IP address (its number on the network).

### 2. The dashboard

![The dashboard](img/dashboard.png)

*This picture was made with the test robot from [chapter 6](06-run-without-a-robot.md), so the camera shows a fake picture and the chat is invented text.*

| Area | What it shows |
|---|---|
| **Camera** (top left) | What the robot sees, with a LIVE label. It is small on purpose, so the other panels fit. When E2 is asleep, it says so. |
| **Health** (bottom left) | A battery ring in percent and minutes. Then E2's state, Wi-Fi strength and CPU (main processor) temperature. Then Gemini calls, errors and the camera state. Then who he sees, when he was last woken, and if face recognition is ready. Tap it to open the full Health view. |
| **Gemini chat** (right) | Green **Heard** bubbles show what E2 understood from your voice. Purple **E2** bubbles show what he said. A line above them says whether he is talking in real time or turn by turn. |
| **Voice used up** (top) | A yellow line shows only while his voice is used up for the day, with the time it comes back. |
| **Charged** and **Set voltage** (in Health) | Tell E2 the pack is charged, or type the voltage from the robot's display. |
| **Dance** | Starts one dance. |
| **Character** (top) | Change how he talks and behaves. |
| **Type to E2** | Type a message instead of speaking. E2 handles it the same way as speech. |
| **Mute and Wake** | Mute stops him speaking. Wake turns the camera on after sleep. |
| **STOP** | A large bar at the bottom. You can always see it. |
| **Power menu** | Get up, Restart, Shut down, Disconnect. |

### 3. Health and history

1. Tap the health panel on the dashboard.
2. A full-screen view opens.

It has six sections: Battery, CPU and memory, Wi-Fi, Services, Gemini and Runs. The robot saves one sample (one set of readings) a minute. So the charts show earlier runs too. The app keeps a copy. You can read it when the robot is off.

![The Battery section: the chart, the 30 % and 20 % lines, and the time left for four kinds of use](img/health-battery.png)

The Battery section shows E2's estimate. It shows the lines where he warns (30 %) and shuts down (20 %). It shows how long he can run if he only sleeps, only waits, only chats, or only moves. A dashed line marks each voltage you typed. So you can compare the estimate with the display (the robot's own small screen).

![The Services section: 19 named services in three groups, and the others that run](img/health-services.png)

A service is a program that runs in the background. The Services section lists the factory software, E2, the network services and the sound server. It also names the other services that run on the robot.

*These two pictures are from the real robot.*

### 4. A shutdown you can trust

The app does **not** just send "shut down" and then say the robot is off. It shows what the robot reports, step by step. It waits until the robot **stops answering**. Only then does it say "should be off".

![Confirm before shutting down](img/shutdown-confirm.png)

![Shutdown steps, then waiting for the robot to go quiet](img/shutdown-progress.png)

The last step cannot be proved. A robot that is off cannot say "I am off". So we chose the words "should be off" on purpose.

### 5. Other app changes

- **Honest battery:** it shows "~78 %". The "~" is there because it is an estimate.
- **Foldable friendly:** when you fold or unfold the phone, the screen does not restart. The app does not lose its link to the robot. The keyboard does not close the text box.
- **Safe by default:** the app stops any mode it started when the screen locks. It also stops it when the app leaves the screen.
- **Android 17 permission:** the app asks for "local network" access. Newer Android needs this to talk to a device in your home.
- **Dark theme** with violet (purple) and cyan (blue-green) colours.

## What we did **not** do

- E2 does not walk across a room. The head, arm and leg moves have run on the real robot, on the floor, with a person near.
- You cannot just talk over him. While he talks he does not hear you. Say "Hello Hiwonder" to cut in.
- The voice module (the robot's listening part) only knows "Hello Hiwonder". "Hey E2" is heard by software on the robot instead, and it can miss or mishear.
- Wi-Fi for a new place (hotel, office) is built ([chapter 13](13-venue-wifi.md)). It has saved networks in an order and a Wi-Fi screen in the app. It has a watchdog (a program that checks for problems) on the robot. Seeking has run on the robot, including a real drop. The repair and the phone-hotspot join have not.

Next: [1. The big picture](01-big-picture.md).
