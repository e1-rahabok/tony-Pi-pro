# Testing

This robot has servos, a battery and a network link. A bug can make it fall, run flat or fall off the network. So we test the parts that can do harm, and we test them without a robot first.

One command runs the tests that need no person:

```
python tools/qa.py --release
```

See "Automated end to end" below.

There are three layers:

1. **Automated tests.** They run on a laptop in under a minute and need no robot.
2. **A pretend robot.** It lets you try the app with nothing to break.
3. **A manual plan** for the real robot, with you standing beside it.

## Automated end to end

| Command | What it does |
|---|---|
| `python tools/qa.py` | On the laptop: E2's tests, the app's tests and build, the pretend robot, the private-details check. `--quick` leaves out the app. |
| `python tools/qa.py --robot` | The same, then checks on the real robot. |
| `python tools/qa.py --release` | Laptop checks, install on E2, checks on E2. If a check that matters fails, E2 gets his old code back. If everything passes, `main` is pushed. Commit first. |

Each run writes `report.md`, `report.json` and a camera picture to `qa-reports/`. Git ignores that folder, because it holds what was said and a picture from your home.

```mermaid
flowchart LR
    C["commit"] --> L["laptop checks"]
    L -->|pass| I["install on E2"]
    I --> R["checks on E2"]
    R -->|pass| P["push main"]
    R -->|serious failure| B["roll back E2"]
    L -->|fail| S["stop and report"]
```

**The checks on E2** ([`tools/qa_robot.py`](../tools/qa_robot.py)) run on the robot itself:

| Check | Passes when |
|---|---|
| Services, standing, battery, temperature | Both services run, he stands, the battery is 35 % or more |
| Camera | The picture is sharp (a warning if soft) |
| Listening | A made-up grown-up voice says three commands, and E2 understands them. This one does not use the microphone. |
| Voice | Gemini, listening to E2's voice, judges it a small child's and clear |
| Conversation | E2 answers ten typed messages quickly, in short child's words. Gemini marks how childlike, sensible and safe the answers are. |
| Movement | He moves while talking, looks left and up, waves when asked, and takes a little step when little steps are on |
| Head directions | The camera picture slides the right way when he looks up and left |
| Live conversation | His own speaker plays a grown-up asking him to wave, turned down to a person's loudness. His real microphone hears it, he answers out loud within 3 seconds and waves. |
| "Hey E2" | His own speaker says it, turned down to a person's loudness, and he wakes. A warning if he does not: speech through a speaker is not a person. |
| Log | No errors, no lean while moving, and the voice starts soon after the reply is written |

Each run uses about a dozen of the day's speech requests. The test's own questions are recorded once and kept on the robot.

E2 moves a little during these checks. Put him where he has space. The checks never send a dance, a get-up, a shutdown or a restart of the robot. The typed messages appear in the app's chat history.

**Not covered:** a person speaking in a real room, "Hello Hiwonder" (also to cut in), what the app's screens look like, getting up, shutting down, the charger cable, a weak access point, having no network, and a used-up voice. Those are in part 3.

**First time on a computer.** The robot's address changes, so SSH knows its identity key under the fixed name `e2-robot`. Connect once and accept the key:

```
ssh -i ~/.ssh/tonypi_ed25519 -o HostKeyAlias=e2-robot pi@<robot-ip>
```

**Who runs it.** The `e2-qa` agent ([`.claude/agents/e2-qa.md`](../.claude/agents/e2-qa.md)) runs the command, reads the report and judges the replies. GitHub runs the laptop checks on every push ([`.github/workflows/qa.yml`](../.github/workflows/qa.yml)).

## 1. Automated tests

### E2's program (Python): 293 tests

```
python robot/tests/test_tony.py
```

Needs Python 3 and `pip install flask pillow requests numpy`. It uses fake versions of the robot, the voice, the camera, Gemini and `nmcli`, so nothing moves and nothing goes on the network.

| Group | Tests | What it protects |
|---|---|---|
| Battery, Ledger, Battery wiring | 22 | The run-time count is saved, a restart does not reset it, a time jump is not counted, a flat end makes E2 ask if you charged, the display voltage sets the estimate, a damaged file never crashes |
| Charger | 10 | A jump of the motor voltage is the cable, motion and noise are not, charging gives run time back and blocks the low-battery shutdown |
| Motor voltage | 4 | A full pack charged while off gives no false warning, a flat pack keeps its low count, the voltage never lowers the count and is not used on the cable |
| Start-up battery | 4 | The start-up voltage changes nothing unless switched on. When on: a stale low count is raised, no reading changes nothing, a count that is about right is left alone |
| Battery weights | 5 | A minute asleep counts less than a minute of chatting and a minute of dancing counts more, each state picks its weight, and the status carries the four "time left" figures |
| Shutdown | 5 | Steps are logged in order, the factory service is stopped first, power-off comes last, "goodbye" is only logged if it was spoken, a second request does nothing |
| Vendor stop, Vendor services | 3 | A factory service that ignores the stop signal is killed after a time limit |
| Clock step | 1 | A jump of the wall clock cannot cause a false 0 % or a shutdown |
| Motion | 8 | The head-only session never commands the arms or legs, a tilt stops movement, stop returns to neutral |
| Posture and get-up, Get-up flow | 10 | The right get-up for front and back, never for the side, never while carried, at most 3 tries, a fall must last before it counts |
| Break dance | 8 | The routine is cut from the right pieces, each part runs once and never loops, a fall stops it before the floor part, stop ends it, it refuses on a low battery |
| Dance requests | 8 | A dance from the app runs once, is refused when busy, low or not standing, and Stop or a fall ends the dance and the music |
| Sleep | 3 | The camera turns off and on, and a wake word, a typed message or the app wakes it |
| Wi-Fi, Wi-Fi steps, Wi-Fi watch, Wi-Fi repair, Wi-Fi routes | 44 | A password never appears in a log or reply, the last saved network is never forgotten, a failed switch goes back, the five steps name the first failure, repairs are limited to once a minute and 3 per 10 minutes, a saved network that appears is joined within 10 seconds, seeking has no limit, the best network in range is joined first, a cable stops the spoken hotspot reminder, "internet reached" failing alone never re-joins the same network, a network without internet is left for one that has it and returned to if neither does, a join in progress is not cut off |
| History, History wiring | 22 | Samples, runs and chat are stored and read back, a chart reports the exact lowest and highest value, the CPU figure has a value on the first read, old samples become daily summaries, a clock step moves the run instead of breaking it, an unclean end is closed at the next start, a clean shutdown and a clear are recorded, bad requests get 400 |
| Live conversation | 10 | His voice and character are sent, a turn is played and written down, asked movements are done, stop ends at once, the wake word cuts him off, and with no connection the turn-by-turn way is used, the words heard are written as he starts to answer, a stock refusal starts a fresh conversation |
| Wi-Fi link log | 5 | Every Wi-Fi line in the log says the unit, band, signal and speed of a moment before, a "link fine" line is written every 5 minutes only, and nothing changes without the detail |
| Get-up evidence | 3 | The newest few pictures are kept and no more, no picture and no error when the camera gives none, and a get-up logs the tilt numbers it used |
| Bluetooth | 5 | A phone that pairs is trusted and saved as a profile (its address never leaves the robot), a window with no phone saves nothing and closes, a connect failure says what to check |
| Wi-Fi with Bluetooth | 3 | He tries the phone after a minute and not more often than every 90 seconds, never with a cable or without a paired phone, and says nothing about Wi-Fi while the phone carries the internet |
| Volume | 6 | The level is read from and set on the speaker's mixer with the right command, only whole numbers from 10 to 100 are accepted, a change is saved and put back at start, and he says the sentence when idle (waiting up to 30 seconds if busy), awake and not muted, once for several changes |
| Start-up speed | 4 | E2 stops waiting for the factory software as soon as it answers, never waits for ever, and writes his hello while he waves (and says a plain one if Gemini fails) |
| Settings and memory | 4 | Bad settings are refused, presenting mode goes on and off, one sentence is kept from a chat |
| Conversation signs | 6 | The nod ends on the person, a sign never fights another movement, the head turns towards a face within its limits, the thinking tilt only when slow, a wave goodbye |
| Owner file | 1 | The facts about the owner reach his mind, and a missing file changes nothing |
| Speech used up, Speech limit | 3 | The second speech model takes over, both used up is noticed and cleared, the time the voice returns is reported (midnight in California), and he still makes a sound |
| Talk mode | 2 | The status says whether he is talking in real time or turn by turn |
| Weak access point | 5 | Joins the stronger one, only when much stronger, at most once in 5 minutes, never during a talk, reads the signal from iw |
| Weak first join | 5 | Right after joining a unit he moves at once, in any state except a talk, looks only twice, and later falls back to the normal rule |
| No network | 6 | He says he cannot reach it, from a saved sentence or two beeps, and not over and over |
| Battery words | 1 | Nearly empty is said as a guess, with the wait and what to say if he was charged |
| Wave | 2 | The robot's own wave runs once, only with arms allowed, and ends standing |
| Knowing | 4 | He is told the time and place, a failed place lookup says nothing, both chat ways may search Google |
| Translator | 1 | Asking how to say an order in another language does not carry it out |
| "Hey E2" | 6 | Only the phrase counts, never his own voice, the microphone is let go, a broken model is reported, a switch turns it off |
| Little step | 8 | Run once, only upright and allowed, Stop ends it, not while presenting, not on a tiny battery, built from the robot's step files |
| Talking movement, Voice commands, Speech | 9 | Every pose is small and ends standing, movement stops with the speech, spoken requests to look or wave are told apart from talk, the sound arrives in pieces |
| Brain, Memory, Photos | 8 | The character prompt, who is remembered, a failed upload keeps the photo |
| Flow | 15 | A whole conversation, muting, "stop", battery warnings, the 20 % shutdown, no shutdown while charging, typed text, the status feed |

### The app's logic (Kotlin): 78 tests

```
./gradlew :core:test
```

These test the `core` module, which has no Android code.

| File | Tests | What it protects |
|---|---|---|
| `JsonRpcClientTest` | 7 | Requests to the robot and its three reply shapes |
| `ModeControllerTest` | 7 | The heartbeat, Stop, and unloading a mode when the link is lost |
| `BatteryTest`, `TonyBatteryApiTest` | 13 | The voltage-to-percent curve, smoothing, and the battery buttons' requests |
| `TonyStatusTest`, `TonyWifiTest` | 19 | Reading the status feed and the Wi-Fi report, including robots that send fewer fields |
| `TonyHistoryTest` | 12 | Reading charts, runs, chat and services (also with broken points), exact lowest and highest value, the drain slope (only after the last typed voltage), the time to 20 %, gaps in a line, axis limits, and the request paths |
| `TonySettingsTest` | 4 | Reading and sending the character, voice and switches |
| `DiscoveryTest`, `MjpegTest`, `FriendlyTimeTest` | 13 | Finding the robot (including the list of addresses a hotspot search tries), cutting the video into frames, and words like "today 8:12 am" |

### Not tested automatically

- **The app's screens.** There are no automated screen tests. Check them by hand with the pretend robot (below).
- **Anything that needs the real robot:** the servos, the microphone in a noisy room, the real camera, Gemini, and the Wi-Fi mesh. See part 3.

## 2. The pretend robot

Two scripts in [`tools/`](../tools/) answer like a robot and move nothing. [Guide chapter 6](guide/06-run-without-a-robot.md) shows how to use them with the app.

| Script | Pretends to be | Notes |
|---|---|---|
| `fake_robot.py` | The factory software (ports 9027, 9030, 8080) | Discovery, JSON-RPC, video, power methods |
| `fake_e2.py` | E2's status feed (port 9040) | Status, chat, Wi-Fi, battery, shutdown steps. Start it with `FAKE_WIFI_FAIL=address_given` (or `gateway_reached`, `internet_reached`) to see a failing Wi-Fi step in the app. |

## 3. Manual plan on the real robot

Rules for every test: the robot is on a table or the floor with free space around it, and you stand beside it. Anything that moves the robot more than his small talking moves is done with the robot on its stand first, feet off the ground.

Useful while you watch: `ssh pi@<robot> journalctl -u tony.service -f` shows what E2 heard, said and decided.

### A. Power-on (no phone)

| # | Do this | Pass if |
|---|---|---|
| A1 | Lay the robot on its back. Switch it on. | After about 90 seconds it stands up by itself. |
| A2 | Repeat face down. | It stands up. |
| A3 | Watch the wake-up. | It looks left, right and up, waves, and says one short hello while its arms and head move. |
| A4 | Say "Hello Hiwonder" and wait for the beep. Then ask "What do you see?" | It answers by voice. |
| A5 | Speak again within 30 seconds, with no wake word. | It answers again. |
| A6 | Stay quiet for 3 minutes. | The camera goes off. The wake word wakes it. |

### B. App

| # | Do this | Pass if |
|---|---|---|
| B1 | Open the app on the same Wi-Fi. | The connect screen says "detected" within about 12 seconds. |
| B2 | Press **Connect to E2**. | The dashboard shows live video, the battery in % and minutes, and the chat. |
| B3 | Speak to E2. | A "heard" bubble shows your words. |
| B4 | Type a message. | The keyboard stays open. E2 answers. |
| B5 | Press **Stop**. | E2 stops speaking at once. |
| B6 | Fold and unfold the phone. | Nothing drops. The layout changes. |
| B7 | Tap the health panel. Open each section and each time range. | Six sections open. The Battery chart falls over a run and shows the 30 % and 20 % lines. Touching a chart shows a value and a time. |
| B8 | Let E2 run for 30 minutes, then open **Runs**. | The run is listed with its battery at the start and the end. Tapping it shows the chat. |
| B9 | Switch E2 off. On the Connect screen look at **Saved history**, then tap it. | The card says when it was last updated. The charts, the runs and the chat of each run show, with "Saved copy. Last updated ...". There is no Delete button. |
| B10 | Restart E2 (`sudo systemctl restart tony.service`). | The history is still there, and the new run starts a new line in Runs. |
| B11 | Lock the phone. | The app stops any factory mode. |
| B12 | Switch the phone's Wi-Fi off. On the Connect screen turn on **Demo mode**. Type "Tell me a joke", then open Volume, Character, Wi-Fi and Health. | Every screen has data. The demo bar is on each one. A joke comes back in about 2 seconds. |
| B13 | With E2 on and near you, run the demo and press Dance, Stop and **Shut down robot**. | E2 does nothing. Shutdown ends the demo with a message. |
| B14 | End the demo. | **Saved history** and **Last session** are the same as before the demo. |

### C. Safety

| # | Do this | Pass if |
|---|---|---|
| C1 | Carry the robot a short way. | It does not try to get up while you carry it. |
| C2 | Open **Developer modes**, start one, switch the robot off. | The app shows the connection is lost within about 12 seconds. |
| C3 | Press **Power** then **Cancel**. | A confirm screen appears and nothing is sent. |

### D. Battery

| # | Do this | Pass if |
|---|---|---|
| D1 | Read the voltage on the robot's display. In the app tap **Set voltage** and type it. | The percentage changes to match. |
| D2 | Restart E2 (`sudo systemctl restart tony.service`). | The percentage does not jump back to 100 %. It may go up if the motors' voltage shows a much fuller pack. |
| D3 | Say "I am charged". | The estimate goes to 100 % and E2 says thanks. |
| D4 | Run E2 until the percentage is low. Switch off, charge the pack fully, then switch on. | He gives no low-battery warning, the percentage is higher, and the log says "using the voltage". |

### E. Shutdown (be present)

| # | Do this | Pass if |
|---|---|---|
| E1 | **Power**, **Shut down**, confirm. | The app lists the steps one by one, then says "should be off" only after the robot stops answering. The lights go out. |
| E2 | Switch on again and read the log of the last boot (`journalctl -b -1`). | It ends with the services stopped, and no file-system recovery lines in this boot. |

### F. Wi-Fi

| # | Do this | Pass if |
|---|---|---|
| F1 | Open the app's Wi-Fi screen. | All five steps show a tick. |
| F2 | Unplug the network cable, reboot, and wait 2 minutes. | The robot joined the home network by itself. Gemini still answers. |
| F3 | Save the phone hotspot as Phone hotspot. Switch the robot on with the hotspot off and no cable. Switch the hotspot on after a minute. | The robot joins the hotspot within about 10 seconds. |
| F4 | With no known network and no cable, wait 5 minutes. | After about 1 minute he asks you to switch on your phone hotspot. He asks again every 3 minutes. |
| F5 | With the cable out and the robot on the home Wi-Fi, run `sudo nmcli con down <home network>` on the robot. Start `sudo sh -c 'sleep 100; nmcli con up <home network>' &` first as a way back. | The robot answers again in about 15 seconds, and the log says "I can see <network>. Joining it." |

### G. Talking and power

| # | Do this | Pass if |
|---|---|---|
| G1 | Say "Hey E2", then ask a question. | The app says he is talking in real time. |
| G2 | While he talks, say "Hello Hiwonder". | He stops and listens. |
| G3 | Type a message in the app. | The app says turn by turn. |
| G4 | Put the charger cable in, then pull it out. Do it again while he sleeps. | Each time he says so within a few seconds. |
| G5 | Talk with him, then say goodbye. | He nods or looks at you, and waves at the goodbye. |
| G6 | Switch the router's internet off, then say a wake word. | He says he cannot reach the internet, or gives two sad beeps. |
| G7 | On a day when the speech limit is used up, type a message. | The app shows a yellow line with the time the voice returns, and he still makes a sound. |
| G8 | Take him far from one access point and near another of the same network. | Within a few minutes he joins the stronger one. |
| G9 | Switch presenting mode on, then plug in the cable. | He says nothing. |

## Known gaps

- The last boot's shutdown log has not been read since the factory-service fix. In two timed runs the robot stopped answering 23 and 6 seconds after the command.
- Sleep mode was seen on the real robot. The follow-up window and the venue Wi-Fi flow are tested on a laptop and not checked on the real robot over a full day.
- The half-folded layouts are not tested.
