# 6. Try it without a robot

**Goal:** see the whole app working, with a pretend robot on your laptop. Nothing can move, and nothing can break.

This is the safest way to learn the app. It is also how every screenshot of the dashboard in this guide was made.

```mermaid
flowchart LR
    subgraph Laptop
        FR["fake_robot.py<br/>pretends to be the vendor software<br/>ports 9030 and 8080"]
        FE["fake_e2.py<br/>pretends to be E2<br/>port 9040"]
    end
    ADB["adb reverse<br/>makes the phone's 127.0.0.1<br/>point at the laptop"]
    PHONE["Phone: the app<br/>talks to 127.0.0.1"]
    PHONE --> ADB --> FR
    ADB --> FE
```

## What you need

- Chapters 2, 3 and 5 done.
- Python packages: `python -m pip install flask pillow`

## Step 1. Start the two pretend programs

Open two terminals in the repository folder.

Terminal 1, the factory software:

```bash
python tools/fake_robot.py --bind 127.0.0.1 --battery-raw 36500
```

Terminal 2, E2:

```bash
python tools/fake_e2.py
```

`fake_robot.py` follows the real protocol: discovery, commands, video, a 7-second heartbeat deadline, battery and power calls. `fake_e2.py` gives made-up status, a made-up chat and a moving test picture. **Neither moves anything.**

## Step 2. Point the phone at your laptop

`adb reverse` makes the phone's own address `127.0.0.1` reach the laptop.

```bash
adb reverse tcp:9030 tcp:9030
adb reverse tcp:8080 tcp:8080
adb reverse tcp:9040 tcp:9040
```

(Use `adb -s <serial> reverse ...` if you have several devices.)

## Step 3. Connect

1. Open the app. If it says "E2 not detected", that is right. Discovery does not work through `adb reverse`.
2. Tap **Enter address**. Type `127.0.0.1`. Tap **Go**.
3. The dashboard opens with a test picture, a made-up chat, and health numbers.

![The dashboard, connected to the pretend robot](img/dashboard.png)

Try these:

| Do this | Expect |
|---|---|
| Type a message in **Type to E2** and tap Send | It shows as a green "Heard" bubble. |
| Tap **Mute** | The state changes. |
| **Power**, **Shut down robot**, **Shut down** | The steps appear one by one. Then the app waits for the fake to go quiet. Then it says it should be off. |

![The shutdown steps](img/shutdown-progress.png)

## Step 4. Clean up

When you are done, stop what you started:

1. Press `Ctrl+C` in both terminals (the fake E2 also exits after a pretend shutdown).
2. Remove the forwarding: `adb reverse --remove-all` (or remove each port).

## Run the robot-side tests

E2's own program has its own tests. They need no robot and no internet.

```bash
python -m pip install flask
python robot/tests/test_tony.py
```

You should see `OK`. They cover the battery estimate, the 3-hour clock-jump case, get-up rules, shutdown steps, sleep and wake, and more.

## Use an emulator instead of a phone

Android Studio has virtual phones. Create one in **Device Manager**. Choose a foldable or a tablet shape to check layouts ([chapter 9](09-customise-for-your-phone.md)). `adb reverse` works for an emulator too. Our emulator was slow to start and its system services sometimes stopped, so a real phone is the better test.

## You are done when

- You saw the dashboard with the pretend robot.
- You ran a pretend shutdown.
- All robot tests print `OK`.

Next: [7. Put E2's brain on the robot](07-e2-on-the-robot.md).
