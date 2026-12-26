# What this project added

The TonyPi Pro comes with a factory app and software. They work, but the robot waits for a person with a controller. This project makes it behave like a real robot: it wakes up, looks around, talks and looks after itself, with no phone and no person.

The goal is in [guide chapter 0](guide/00-goal-and-changes.md). This page is the full list of what we added. For problems we found in the factory software, see [issues.md](issues.md).

**How to read the "Status" column:** *Works on the robot* means we ran it on the real robot and watched it. *Tested on a laptop only* means the code has tests but has not run on the robot yet.

## Inside the robot (the "E2" service)

E2 is our own program on the robot. It is in [`robot/tony/`](../robot/tony/). It runs next to the factory software and does not replace it.

| Area | What E2 does | Why it matters | Status |
|---|---|---|---|
| **Starts alone** | Starts at power-on. No app needed. | The robot is a robot, not a toy that waits for a phone. | Works on the robot |
| **Gets up** | Reads the tilt sensor. If the robot lies down, it picks the right factory get-up action. Up to 3 tries in 10 minutes. It never tries while you carry it. | The robot recovers from a fall by itself. | Works on the robot |
| **Wake-up** | He looks left, right and up, takes pictures, waves, and says hello, different each time. A break dance can be switched on. | A friendly start that shows what the robot can do. | Works on the robot |
| **Live conversation** | After a wake word, your voice goes to Google Gemini as you speak, and he answers in about a second. A follow-up needs no new wake word for 30 seconds. Typed messages, and speech when live voice cannot connect, work turn by turn. | Real conversation, not fixed answers. | Works on the robot |
| **Two wake words** | "Hello Hiwonder" and "Hey E2". "Hello Hiwonder" also cuts in while he talks. | A name of your own. | Works on the robot |
| **Signs of a conversation** | A nod, a head tilt while he thinks, eye contact and a goodbye wave. | You see when to talk. | Built and tested on a laptop |
| **Never just silent** | With no network, or with the day's speech used up, he plays a saved sentence or two beeps. A second speech model takes over from a full one. | A silent robot looks broken. | Built and tested on a laptop |
| **Knows the time and place; translator; facts about the owner; presenting mode** | Small things that make him a co-presenter. | | Built and tested on a laptop |
| **Sees** | Every message goes to Gemini with the current camera picture, so he can talk about what is in front of him. | A co-presenter that notices the room. | Works on the robot |
| **Character and voice** | Speaks, sounds and jokes like a happy three-year-old: a youthful voice, "Hee hee!" laughs, tiny sentences, play-acting. His voice starts about a second after the reply is written. | A personality you can live with. | Works on the robot |
| **Sleep mode** | After 3 quiet minutes the camera goes off. A wake word, a typed message or the app button wakes it. | Saves a little power and privacy. | Sleep was seen on the robot; waking was not checked again |
| **Battery in % and minutes** | A run-time estimate, marked "~", that is **saved in a file and survives restarts**. A person can set it: say "I am charged", tap Charged in the app, or give the display voltage. The motors' voltage can correct it upwards. Warns at about 30 %, goes still at 25 % and powers off cleanly at 20 %. | The factory battery number is wrong (see [issues](issues.md)). A restart once reset the estimate and the pack ran flat. | Works on the robot. The estimate is a guess until we measure a full run |
| **Charger cable** | Sees the cable go in or out and says so. While charging he gives no battery warning, does not shut down and gives run time back. | No false warnings on the charger. | Works on the robot |
| **Clean shutdown** | Stops motion, says goodbye, stops the factory services itself, saves files, then powers off. Each step is logged and shown in the app. | Protects the files. The factory shutdown can take 90 seconds. | Ran to the end twice on the robot |
| **Safe clocks** | All timers use the monotonic clock. | The robot has no clock chip, and a time jump once looked like a flat battery. | Works on the robot |
| **Photos** | Takes a picture when asked and uploads it to its own Google Photos account, with a token that can only add pictures. | Memories of the day, with no risk to your own library. | Works on the robot |
| **Face memory** | Can learn a face and greet the person by name. | A more personal robot. | Built; no face has been enrolled yet |
| **Typed messages** | Accepts text from the app and handles it like speech. | Works in a noisy room. | Works on the robot |
| **Status feed** | One web page of data (`/status`, `/transcript`, `/video`) shows state, battery, health, what it heard and said, and the camera. | The app and a browser can watch the robot. | Works on the robot |
| **Moves like a child** | Head, arms and a small leg sway move while he talks and in short fidgets. He looks, and waves, when asked. Now and then one little step forward and back. Every move is limited again inside the robot, and a tilt stops it. | He does not stand still, and a bug cannot make a big, fast move. | Works on the robot, on the floor |
| **Safe updates** | Our deploy script copies the code to a new folder, flushes it to disk and swaps it in one step. The old copy stays. | A power cut cannot leave half a program. | Works on the robot |
| **History** | Saves a sample every minute (battery, CPU, heat, memory, disk, Wi-Fi signal, Gemini counts), every line heard and said, and each run with how it ended. Keeps 30 days of samples and 90 days of chat. Serves it to the app. | The battery run time is a guess today. A few real discharge curves will replace it. It also shows when the Wi-Fi dropped. | Runs on the robot. The app shows its charts with real data |
| **Venue Wi-Fi** | Saves many networks, each with a kind (home 100, phone hotspot 50, other 10) that sets the order. Switches with a way back. A watchdog checks the five Wi-Fi steps, names the failed one, scans every 10 seconds for a saved network and joins the best one in range (the phone hotspot included), and joins again when there is no address. Moves off a weak access point to a much stronger one of the same network. Every saved network retries without limit. | A robot that travels between a home, a hotel and an office. | Saved networks, priorities and the watchdog's reporting run on the robot (the factory Wi-Fi service is off). Seeking has run on the robot, including a real drop. The repair and the phone-hotspot join have not |

## In the Android app

The app is optional. It is a dashboard. It is made for one phone, the Honor Magic V3 foldable, and says so on the first screen.

| Screen or part | What it does | Status |
|---|---|---|
| **Connect screen** | A full-screen photo of the robot with glass panels on top. It scans for the robot every 12 seconds and says "E2 is on this network, detected at 8:31 am" or "not detected, last seen …". It also shows how the last session ended and how long it lasted. | Works on the phone (checked with a pretend robot) |
| **Dashboard** | Three things: the live camera, a health gauge (battery in % and minutes, Wi-Fi, CPU heat) and a chat that shows what E2 heard and what it said. | Works on the real robot |
| **Type to E2** | A text box that keeps the keyboard open (an early bug closed it). | Works on the real robot |
| **Real time or turn by turn** | A line above the chat says how he is talking, so you know how long to wait. | Built and tested on a laptop |
| **Voice used up** | A yellow line shows when his voice comes back. | Built and tested on a laptop |
| **Charged and Set voltage** | Tell E2 the pack is charged, or type the voltage from the robot's display. | Works on the phone |
| **Dance button** | Starts one dance. | Built and tested on a laptop |
| **Character screen** | Presenting mode, little steps, "Hey E2", live voice, voice, pitch and who he is. | Built and tested on a laptop |
| **Last session** | Keeps E2's last battery figure. | Built and tested on a laptop |
| **Power and Get up** | Get up from a fall. Power opens a confirm screen, then shows the real shutdown steps one by one and says "should be off" only after the robot stops answering. | Works on a pretend robot; the real shutdown ran from the app once |
| **Mute and Wake** | Mute the voice. Wake E2 from sleep. | Works on the robot |
| **Wi-Fi screen** | Shows the five Wi-Fi steps with a tick, a cross or a dot, and a one-line summary. Lists saved networks with a kind chip (home, phone hotspot, other; tap to change), scans for nearby ones and adds a new one with a password. | Works on the phone (checked with a pretend robot) |
| **Health screen** | Tap the health panel to open six sections with charts: Battery, CPU and memory, Wi-Fi, Services, Gemini and Runs. The Battery chart has the 30 % and 20 % lines and the drain per hour. Services lists 19 named services in three groups, and names the other services that run. Runs lists earlier runs and their chat. A saved copy on the phone can be read when E2 is off. A button deletes the history. | Works on the phone with real data from the robot, live and as a saved copy |
| **Demo mode** | A switch on the Connect screen shows the whole app with made-up data and no robot. | Built, not yet tried on the phone |
| **Saved history card** | The Connect screen says when the saved copy was last updated. The copy holds the chat of every run in the list. | Built, not yet tried on the phone |
| **Shows what is true** | The app never says "off" because it sent a command. It says it only after the robot stops answering. The battery shows "~" when it is an estimate. | Works |
| **Built for a foldable** | Two columns when the screen is wide, one when narrow. Reads the fold posture. | Unfolded screen checked; half-fold not checked |

## Safety rules

- The robot never loops an action. The count is never `0`.
- Stop works from the app, by voice and by the heartbeat.
- A real shutdown needs you at the robot for the first test.
- Secrets (keys, tokens, passwords) are never in the repository.
- The Google account the robot uses is its own. Your personal account is never touched.

## Documentation

- A step-by-step guide in simple English, from zero, with diagrams and real screenshots: [guide/](guide/README.md).
- Known issues, with versions: [issues.md](issues.md).
- A draft post to ask Hiwonder for the source code: [forum-post-draft.md](forum-post-draft.md).
- How E2 and the app are designed: [design.md](design.md).
- The automated tests and the manual test plan: [testing.md](testing.md).
- What E2 does not do well yet, and what comes next: [roadmap.md](roadmap.md).

## Not done yet

- **A better microphone.** The module is weak in a noisy room. A small USB microphone near the mouth is the likely fix.
- **Router change.** Switch off 802.11v and band steering for the robot, or give it its own 2.4 GHz network name. Only the router's owner can do this.
- **Wi-Fi repair.** Seeking has run on the robot, including a real drop. The repair and the join to a phone hotspot have not been tested on a real failure.
- **Battery weights.** Only the asleep weight is measured. The awake weights are guesses. See [roadmap.md](roadmap.md).
- **A copy of the SD card.** Take an image once E2 runs well, so a damaged card can be restored.
- **Faces.** Face memory is built, but no face has been enrolled.
