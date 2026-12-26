# 6. Try it without a robot

**Goal:** see the whole app work with a pretend robot on your laptop. Nothing can move, and nothing can break.

**Only want to look at the app, or show it to someone?** Turn on **Demo mode** on the Connect screen. It needs no laptop and no robot. The rest of this chapter is for testing the app's connection too.

This is the safest way to learn the app. We also made every dashboard screenshot in this guide this way. The dashboard is the app's main screen.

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

A terminal is a window where you type commands. The repository folder is the project folder. Open two terminals in it.

Terminal 1, the factory software:

```bash
python tools/fake_robot.py --bind 127.0.0.1 --battery-raw 36500
```

Terminal 2, E2:

```bash
python tools/fake_e2.py
```

`fake_robot.py` follows the real protocol (the rules for messages). It covers:

- discovery (finding the robot on the network)
- commands and video
- a 7-second heartbeat deadline (a heartbeat is a repeated "still here" signal)
- battery and power calls

`fake_e2.py` gives a made-up status, a made-up chat and a moving test picture. **Neither program moves anything.**

## Step 2. Point the phone at your laptop

`adb` is a tool that lets your computer control your phone. The address `127.0.0.1` means "this device". `adb reverse` makes the phone's `127.0.0.1` reach the laptop.

```bash
adb reverse tcp:9030 tcp:9030
adb reverse tcp:8080 tcp:8080
adb reverse tcp:9040 tcp:9040
```

(Use `adb -s <serial> reverse ...` if you have more than one device.)

## Step 3. Connect

1. Open the app. It may say "E2 not detected". That is right, because discovery does not work through `adb reverse`.
2. Tap **Enter address**. Type `127.0.0.1`. Tap **Go**.
3. The dashboard opens with a test picture, a made-up chat, and health numbers.

![The dashboard with the pretend robot](img/dashboard.png)

Try these:

| Do this | Expect |
|---|---|
| Type a message in **Type to E2** and tap Send | It shows as a green "Heard" bubble. |
| Tap **Mute** | The state changes. |
| Tap **Power**, then **Shut down robot**, then **Shut down** | The steps appear one by one. Then the app waits until the pretend robot stops answering. Then it says the robot should be off. |

![The shutdown steps](img/shutdown-progress.png)

## Step 4. Clean up

When you finish, stop what you started:

1. Press `Ctrl+C` in both terminals. (The fake E2 also stops by itself after a pretend shutdown.)
2. Remove the links from `adb reverse`. Run `adb reverse --remove-all`, or remove each port. A port is a numbered door on a computer.

## Run the robot-side tests

E2's own program has tests. They need no robot and no internet.

```bash
python -m pip install flask requests numpy pillow
python robot/tests/test_tony.py
```

You should see `OK`. The tests check:

- the battery estimate
- what happens when the clock jumps by 3 hours
- the get-up rules
- the shutdown steps
- sleep and wake
- and more

## Use an emulator instead of a phone

An emulator is a virtual phone. Android Studio has them.

1. Create one in **Device Manager**.
2. Choose a foldable or a tablet shape to check layouts ([chapter 9](09-customise-for-your-phone.md)).

`adb reverse` works for an emulator too. Our emulator was slow to start. Its system services sometimes stopped. So a real phone is the better test.

## You are done when

- You saw the dashboard with the pretend robot.
- You ran a pretend shutdown.
- All robot tests print `OK`.

Next: [7. Put E2's brain on the robot](07-e2-on-the-robot.md).
