# TonyPi Pro: network interfaces the app talks to

Source: the robot's own software (V2.0, released 2026-05-30, `MACHINE_TYPE=TonyPiPro`, `MIC_TYPE=WonderEchoPro`), read from its code and checked on the real robot. The first part of this page is the factory protocol. The second part is what we added. Items marked **verify** were read from code but not run on the live robot.

None of these interfaces has authentication. Anyone on the same network can use them.

## Summary

| Purpose | Transport | Port | Notes |
|---|---|---|---|
| Discovery | UDP | 9027 | Send `LOBOT_NET_DISCOVER`, the robot replies with its type and serial |
| Control | HTTP POST, JSON-RPC 2.0 | 9030 | Any path is accepted. `POST http://<robot>:9030/` |
| Video | HTTP, MJPEG | 8080 | `multipart/x-mixed-replace; boundary=--boundarydonotcross`. Single frame: `/?action=snapshot`. **Live only while a mode is loaded; frozen last frame afterwards** (see below). |
| Wi-Fi setup | TCP, JSON | 9026 | `{"setwifi": {"ssid": "...", "passwd": "..."}}`. Writes the Wi-Fi config and restarts Wi-Fi |

The robot's own AP mode uses the SSID `HW-<first 8 chars of serial>`.

## Discovery (UDP 9027)

Send the text `LOBOT_NET_DISCOVER` to the robot (broadcast on the LAN). The reply is `TONYPIPRO_2.0:<serial>\n`, where the serial is padded with zeros to 32 characters. **Verified on the robot:** `TONYPIPRO_2.0:A1B2C3D4000000000000000000000000`. Parse it by splitting on the first `:`. On Android, hold a `WifiManager.MulticastLock` while broadcasting. Always offer manual IP entry as a fallback.

## Video behaviour (verified on the robot)

- The camera opens when a mode is loaded and closes when it is unloaded. The video is **live only while a mode is loaded**.
- On a freshly started service, before any mode has run, `/?action=snapshot` answers `503 No frame available` and the stream gives no frame.
- **After a mode has been unloaded, the server keeps serving the last frame as a frozen picture.** Verified: four snapshots a second apart were byte-for-byte identical, and the camera device was not open. The stream and snapshot still answer 200, so a frame arriving does **not** prove the camera is live.
- With a mode loaded (verified with mode 13) the snapshot is a JPEG and the stream is `multipart/x-mixed-replace; boundary=--boundarydonotcross`, with complete JPEG frames (about 25 KB each).
- The AI modes draw the robot's text answers onto the frames (overlay text), which is why the app's main screen shows the video.
- **For the app:** show the video as live only while the app itself has a mode loaded. When no mode is loaded, show an "idle" placeholder instead of the stream, and handle the 503 case too. Do not rely on the stream failing to tell you the camera is off.

## Control (JSON-RPC, port 9030)

Request: standard JSON-RPC 2.0, with positional parameters.

```json
{"jsonrpc": "2.0", "method": "RunAction", "params": ["1", 3], "id": 1}
```

Replies carry a `result` in one of three shapes (seen on the real robot): `echo` returns the bare value (`"result": "ping"`); most methods return `[ok, data]` (for example `LoadFunc` gives `[true, [13]]`); the methods added for power control return `[ok, data, methodName]`. On failure, `ok` is `false` and `data` is an error string. An unknown method gives a JSON-RPC `error` object instead. The app's client accepts all of these. Built-in test methods: `echo(s)` and `add(a, b)`. Use `echo` as a connectivity check.

### Movement (action groups)

- `RunAction(name, times)`: `name` is a string. Numbers `"0"`..`"35"` map to named actions through the robot's `ActionGroupDict`. Any other string is treated as an action file name. `times` is a count, and **`0` means loop forever**. `"0"` as the name stops the current action.
- `StopActionGroup("stopActionGroup")`: stops the running action group. The argument must be exactly that string.
- `StandUp()`: starts the fall-recovery routine (reads the IMU, then runs `stand_up_front` or `stand_up_back`).
- `SingAndDance(param)`: `"1"` to `"4"` start one of four dances with music and return at once. `"0"` stops the dance and the music, then stands the robot up.

Action numbers: 0 stand, 1 go forward, 2 back, 3 move left, 4 move right, 5 push-ups, 6 sit-ups, 7 turn left, 8 turn right, 9 wave, 10 bow, 11 squat, 12 celebrate, 13 left kick, 14 right kick, 15 Wing Chun, 16 left hook, 17 right hook, 18 left side kick, 19 right side kick, 20 stand up from front fall, 21 stand up from back fall, 22 twist, 23 stand (slow), 24 march in place, 25 bow, 35 weightlifting.

The `ActionGroups/` folder holds many more files (dances, ball catching, stairs). Names can be sent directly.

### Servos

`SetPWMServo`, `SetBusServoPulse`, `GetBusServosPulse`, `UnloadBusServo`, `StopBusServo`, `SetBusServoDeviation`, `GetBusServosDeviation`, `SaveBusServosDeviation`. Head servos: ID 1 is pitch, ID 2 is yaw, centre pulse 1500. **Verify** parameter order before use. Wrong deviation values can damage the calibration.

### Functions (modes)

`LoadFunc(id)`, then `StartFunc()`, `StopFunc()`, `FinishFunc()`, `UnloadFunc()`.

| ID | Function |
|---|---|
| 1 | Remote control |
| 2 | Auto kick ball |
| 3 | Gesture control |
| 4 | Visual line following |
| 5 | Colour tracking (pan-tilt) |
| 6 | Face detection |
| 7 | AprilTag detection |
| 8 | Transport |
| 9 | LAB colour threshold adjustment |
| 10 | Hurdles |
| 11 | Stairs |
| 12 | Colour block classification |
| 13 | Large-model chat |
| 14 | Large-model action |
| 15 | Large-model ball kick |
| 16 | Large-model tracking |
| 17 | Large-model scene description |
| 18 | Large-model weather |

IDs 13..18 are the AI agent modes. They run the voice and vision stack, which use Google Gemini (see [robot-gemini-setup.md](robot-gemini-setup.md)).

### Heartbeat

`Heartbeat()` extends a deadline by 7 seconds. If the deadline passes while a function is loaded, the robot unloads it automatically. The app must call `Heartbeat` regularly (every 2 to 3 seconds) while a function is active. This does **not** stop a running action group, so a looping `RunAction` keeps going after the phone disconnects.

### Which mode is loaded?

`GetRunningFunc()` is **not usable for this**: the robot's code returns a fixed `[True, [0]]` regardless of what is loaded (verified while mode 13 was running). The app must remember the mode itself. `LoadFunc(id)` returns `[True, [id]]` on success and `UnloadFunc()` returns `[True, [0]]`.

### Colour calibration

`SetLABValue`, `GetLABValue`, `SaveLABValue`, `HaveLABAdjust`, `SetPoint`, `SetThreshold`, `GetRGBValue`.

### Keys and network (not for the app)

`SetAPIKey`, `SetLLMKey`, `SetVLLMKey`, `GetAPIKey`, `NetWorkTest`. These read and write API keys in the robot's config. `GetAPIKey` returns keys to any caller. **The app should not use or expose these.**

## Power control (our addition)

Two methods are added to the robot's `RPCServer.py`. They are not in the factory code, so a factory update could remove them. The patch is kept as text in [`robot-patches/power-control.py.txt`](../robot-patches/power-control.py.txt). The edited file has a backup on the robot at `/home/pi/RPCServer.py.bak-2026-12-15`.

| Method | Arguments | Does |
|---|---|---|
| `Shutdown` | `"CONFIRM"`, optional `dry_run` (bool) | Halts the Raspberry Pi cleanly |
| `Reboot` | `"CONFIRM"`, optional `dry_run` (bool) | Restarts it |

- **Guard:** the first argument must be exactly the word `CONFIRM`. Anything else, or no argument, is refused with `[false, "refused: first argument must be the word CONFIRM", name]`. The app still asks for confirmation on screen.
- **`dry_run`:** `["CONFIRM", true]` returns the command it would run and does nothing.
- **Reply:** `[true, "robot will shut down in about 2 seconds", "Shutdown"]`, sent before the action. After about 1 second the robot stops any looping action and unloads the running mode. After another second it runs `sudo -n shutdown -h now` (or `-r`). It starts no servo movement.
- **After `Shutdown`** the Pi is halted but the battery stays connected. The robot **cannot be started again from the app or the network**. Only the power switch starts it.
- **After `Reboot`** the robot is back in about a minute.
- A second call while one is in progress is refused (`already in progress`).
- Tested: the refusals and both dry runs. The real `Shutdown` and `Reboot` RPC calls have not been run. When E2 runs, the app uses E2's own shutdown instead (below), which has run on the real robot.

## Small moves (our addition)

Three methods are added by [`robot-patches/tony-motion.py.txt`](../robot-patches/tony-motion.py.txt). The limits are inside them, so a mistake in E2's program cannot command a large or fast movement.

| Method | Arguments | Does |
|---|---|---|
| `TonyPose` | `{"arms": {...}, "legs": {...}, "head": {"pitch", "yaw"}, "ms": 600}` | Moves to a small offset from the standing pose. It never walks |
| `TonyNeutral` | `ms`, `head_only` | Goes back to the standing pose |
| `TonyImu` | none | The body tilt: `[ax, ay, az, gx, gy, gz]` |

## Battery

`GetBattery` is added by [`robot-patches/get-battery.py.txt`](../robot-patches/get-battery.py.txt). It returns `[true, <number>, "GetBattery"]`, or `[false, "no reading yet", "GetBattery"]`.

**The number does not follow the real battery** (see [issues](issues.md), B1). It is in raw board units, about 3045 per volt at a full pack, and it stays high when the pack is nearly empty. The app does not show a percentage from it. While E2 runs, the percentage is E2's own run-time estimate (see [design.md](design.md), Battery).

## Motor voltage (our addition)

`TonyVolts` is added by [`robot-patches/servo-voltage.py.txt`](../robot-patches/servo-voltage.py.txt). It takes an optional motor number (1 by default) and returns `[true, <millivolts>, "TonyVolts"]`, or `[false, <reason>, "TonyVolts"]`. It reads one motor and never moves it. The file on the robot has a backup beside it, `RPCServer.py.bak-volts`.

The motors are fed from the battery, so this number follows the pack and the charger cable, which `GetBattery` does not. It drops while the motors work. E2 reads it while he is still, to see the cable and to correct his battery count upwards (see [design.md](design.md), Battery).

## Typed messages

The factory chat agent only takes speech. Typed text goes through E2 instead (`POST /ask`, below), so the factory agent is not changed.

## Gaps in the factory protocol

- No IMU readout, temperature method or working battery level.
- No authentication or encryption on any port.
- No event stream. All state is polled.

## E2 status feed (port 9040)

E2 serves a small web API next to the factory ports. Like them it has no authentication.

**Read**

| Route | Returns |
|---|---|
| `GET /status` | State, battery (`percent`, `level`, `source`, `minutes_left` (empty while charging), `charging`, `motor_volts`, `run_minutes`, `confirmed`, `needs_check`, and `estimates`: minutes left if E2 only did one kind of thing, as `asleep`, `waiting`, `active` or `moving`), health, what E2 heard and said, motion (`posture`, `fallen`), the dances (`dance`: `now`, `list`), the "Hey E2" listener (`hey_e2`: `on`, `problem`), Gemini calls and errors (and `voice_back_at`: when a used-up voice returns), how he is talking (`talk_mode`, `real_time`), shutdown steps |
| `GET /transcript?n=` | The last `n` lines of heard, said, state and battery events |
| `GET /history?metric=&range=&points=` | A chart series from the saved history: `{metric, range, since, until, min, max, points: [[time, value], ...], markers}`. `metric` is `pct`, `run_min`, `minutes_left`, `cpu_pct`, `load1`, `temp_c`, `mem_pct`, `disk_free_mb`, `wifi_dbm`, `gemini_calls` or `gemini_errors`. `range` is `session`, `24h`, `7d` or `30d`. `min` and `max` are the exact lowest and highest values, not averages. 400 for an unknown metric or range, 503 if history is off |
| `GET /sessions?n=` | The latest runs, newest first: start, end, how it ended, battery at both ends, length, lines of chat, Gemini calls and errors, highest CPU temperature, and whether it is still running |
| `GET /sessions/<id>/chat` | What E2 heard and said in one run |
| `GET /services` | 19 named services in three groups (`e2`: E2 and the factory software, `network`: network, clock and remote access, `sound`): running or not, since when, restarts, and whether they start at boot. Also `others`: the names of the other services that run, the system numbers, and the history file's size |
| `GET /events` | Server-sent events |
| `GET /sharpness` | `{"sharpness": 212.5}`: how sharp the middle of the camera picture is (higher is sharper), or `null` without a picture. Also wakes him, so the camera stays on while the lens is turned. The app's Focus button polls it four times a second |
| `GET /snapshot.jpg`, `GET /video` | One camera picture, or an MJPEG stream |
| `GET /wifi` | The network in use, signal, address, saved networks with their kind, the last switch, and `link`: the five Wi-Fi steps and a summary |
| `GET /wifi/scan` | Nearby networks (takes about 6 seconds) |
| `GET /settings` | The switches (`presenting`, `live`, `steps`, `hey_e2`), `voice`, `pitch`, `volume` (the speaker level now, with `volume_min` and `volume_max`), `style`, the list of `voices`, and the `character` text |

**Commands**

| Route | Body | Does |
|---|---|---|
| `POST /stop` | none | Stops speaking and moving |
| `POST /mute` | `{"muted": true}` | Mutes or unmutes the voice |
| `POST /wake` | none | Wakes E2 from sleep |
| `POST /listen` | none | Starts a conversation, like a wake word. 409 if E2 is busy |
| `GET /bluetooth` | `adapter`, `saved`, `phone` (the name only), `active`, `pairing_seconds`, `connecting`, `note` |
| `POST /bluetooth/pair` · `/bluetooth/stop` · `/bluetooth/connect` · `/bluetooth/forget` | Opens the 2-minute pairing window, ends it, starts joining the phone (it takes up to 45 seconds, so read `GET /bluetooth`), or forgets the phone. Each answers with the same fields as `GET /bluetooth` |
| `POST /settings` | any of the names in `GET /settings` | Changes them. `pitch` is 0.8 to 1.4. `volume` is a whole number from 10 to 100. `character` is up to 4000 characters. 400 for a bad value |
| `POST /dance` | `{"name": "wave"}` | Runs one dance once. The names are in `dance.list` in `/status`. Answers `ok: false` with a reason when E2 will not. `POST /stop` ends it |
| `POST /ask` | `{"text": "..."}` | A typed message, up to 300 characters, handled like speech. 409 if E2 is busy, 400 if empty |
| `POST /getup` | none | Starts a get-up and returns at once (see below) |
| `POST /shutdown` | none | Starts the logged shutdown. The steps appear in `/status` |
| `POST /battery/charged` | none | Says the pack was fully charged. The run time goes to 0 |
| `POST /battery/volts` | `{"volts": 11.7}` | Gives the display voltage, 9.0 to 12.7. The estimate is set from it |
| `POST /history/clear` | none | Deletes all saved history on the robot. The current run starts again |
| `POST /wifi/add` | `{"ssid", "password", "kind"}` | Saves a network. `kind` is `home`, `phone` or `other`. Does not switch to it |
| `POST /wifi/kind` | `{"ssid", "kind"}` | Changes what a saved network is for |
| `POST /wifi/use` | `{"ssid"}` | Switches in the background, and goes back if it fails |
| `POST /wifi/forget` | `{"ssid"}` | Forgets a saved network. Refused for the one in use and for the last one |

A password is passed to `nmcli` and is never logged or sent back.

### Get-up

`POST /getup` runs the factory `stand_up_front` or `stand_up_back` once with `RunAction`, chosen from the tilt sensor, then checks that the robot is upright. It refuses `side` and `other` postures, because the arms could be pinned. It makes at most 3 tries in 10 minutes. E2 also runs it by himself at power-on and after a fall that lasts 5 seconds.
