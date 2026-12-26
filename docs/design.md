# How E2 and the app are designed

This page describes how the system works. For the reasons behind the goal, read [guide chapter 0](guide/00-goal-and-changes.md). For the words used here, see the [glossary](glossary.md).

## The goal

E2 is a real robot. You switch it on and it acts by itself. It gets up, looks around, says something short and funny, and starts to listen. It needs no phone, no controller and no person.

The robot is a small humanoid with a Raspberry Pi 5. It is a co-presenter that sits beside its owner at work. It stays on one spot, about 5 cm from where it started. It moves like a relaxed child. It does not walk away.

The Android app is **optional**. It is a dashboard for watching and for fixing problems. The robot has no screen and no command line, so the app is the way to see what it sees, hears and does.

## The parts

```mermaid
flowchart LR
    subgraph Robot["Robot (Raspberry Pi 5)"]
        V["Factory software<br/>tonypi.service<br/>servos, camera, actions"]
        E["E2 service<br/>tony.service<br/>wake-up, voice, memory,<br/>motion, battery, Wi-Fi"]
        M["Voice module<br/>microphone, speaker,<br/>wake word"]
        E -->|"local calls"| V
        M --> E
    end
    G["Google Gemini<br/>listening, thinking,<br/>speaking, seeing"]
    P["Google Photos<br/>E2's own account"]
    A["Android app<br/>(optional dashboard)"]
    E <-->|internet| G
    E -->|"add photos only"| P
    A <-->|"Wi-Fi, port 9040<br/>and the factory ports"| E
```

- The **factory software** moves the servos. We add a few commands to it ([`robot-patches/`](../robot-patches/)) and do not copy its code into this repository. E2 opens the camera himself.
- The **E2 service** is our own Python program ([`robot/tony/`](../robot/tony/)). It starts at power-on and does everything the robot does by itself.
- The **app** only reads from E2, and sends a few commands (stop, mute, wake, get up, dance, shut down, type a message, battery charged or voltage, delete history, character settings, Wi-Fi settings).

## What E2 does, from power-on

```mermaid
stateDiagram-v2
    [*] --> starting
    starting --> getting_up: lies down
    starting --> greeting: standing
    getting_up --> greeting
    greeting: greeting (looks, waves, speaks)
    greeting --> waiting
    waiting --> listening: wake word, or speech within 15 seconds of his hello
    listening --> thinking
    thinking --> speaking
    speaking --> listening: follow-up within 30 s
    speaking --> waiting: quiet for 30 s
    waiting --> asleep: quiet for 3 min
    asleep --> waiting: wake word, typed message or app button
    waiting --> shutting_down: battery at 20 % or Shutdown pressed
    shutting_down --> [*]
```

1. **Starts alone.** `tony.service` starts at boot. It first waits until the factory software answers (about 25 seconds after power-on), and no longer than 60 seconds (`robot/tony/wait_for_factory.py`).
2. **Gets up.** E2 reads the tilt sensor. If the robot lies on its front or back, it runs the factory get-up action for that side. It tries at most 3 times in 10 minutes, and only when the robot lies still. It never tries while you carry the robot.
3. **Looks around.** It turns its head left, right and up and takes a picture each time, then waves.
4. **Greets.** Gemini writes the hello while he waves, so the wave does not delay it. It says one short hello about what it saw, its feelings or a question, different from its last few hellos, and moves as it speaks. It greets you by name if it knows your face. A break dance can be added with `TONY_DANCE=1` (`robot/tony/choreography.py`).
5. **Waits and listens.** It wakes on "Hello Hiwonder" (the voice module) or "Hey E2" (software on the robot). E2 then holds a live conversation (see "Conversation" below). It ends after 30 quiet seconds.
6. **Sleeps.** After 3 quiet minutes the camera goes off and the fidgets stop. The robot keeps standing. The wake word, a typed message or the app's Wake button wakes it.
7. **Shuts down in steps.** See "Battery" below.

## Rules E2 follows

### Conversation

- **Live voice** (`robot/tony/live.py`, the Gemini Live API). What the microphone hears goes to Gemini as it happens, with a camera picture every 2 seconds. The answer plays as it arrives, about a second after you stop. Gemini can search Google, and can ask E2 to look, wave, step, take a photo, remember a fact, change presenting mode or end the chat.
- **The app's chat** shows what he heard as he starts to answer, and his words when he has finished. A line above it says whether he is talking in real time or turn by turn.
- **Stock refusals.** Gemini sometimes answers "I'm just a language model" and then repeats it. E2 cuts that off, starts a fresh session and asks the same thing again.
- **Signs a person would give** (head only, plus one wave): a small **nod** when he has finished and is listening; a **head tilt** when the answer takes more than a second; **eye contact**, turning his head towards the face he sees while he listens, in real-time and turn-by-turn talk (`TONY_ATTENTION=0` turns it off). When he is called and sees no face, he first looks a little left and right for one, then looks back if there is none. His face detection needs a sharp picture, so a lens that is out of focus stops it; and a **wave** when you say goodbye (not while presenting). His head turns only a little, and the camera is soft, so eye contact works only when your face is near the middle of his view.
- **Cutting in.** E2's microphone hears his own speaker far louder than a person, so while he talks Gemini is sent silence. Say "Hello Hiwonder" to stop him and speak.
- **If live voice cannot connect**, or `TONY_LIVE=0`, he works turn by turn: record until a pause, send, answer. Typed messages always work this way.
- **Memory of chats.** After a conversation, one short sentence about it is saved on the robot, and the last five go into the next one. Nobody but Iwan is named in it.
- **Facts about the owner.** A few lines can be kept in `owner.txt` on the robot. They go to Gemini with every conversation.
- **Longest conversation.** A live conversation ends after 10 minutes at most.
- **Presenting mode** ("presenting mode" or "show time"; "playtime" ends it): one short sentence, no jokes unless asked, only his head moves, no fidgets, and the conversation closes after 10 quiet seconds.
- **Bluetooth from the phone** (`robot/tony/bluetooth.py`): for places with no Wi-Fi he knows. The owner pairs the phone once from the app (a 2-minute window, only when asked). The pairing stays in Linux (BlueZ), and the network side is a saved NetworkManager profile, with a low route cost so traffic uses the phone when it is up. The Wi-Fi watch (`wifi.py`) tries it only when no saved Wi-Fi works for 60 seconds and no cable is plugged in, then every 90 seconds. While it carries the internet he does not report Wi-Fi trouble, he still joins a saved Wi-Fi network that appears, and he closes the link when Wi-Fi works again. The phone's Bluetooth address stays on the robot.
- **Volume** (`robot/tony/volume.py`): the level of E2's speaker, 10 to 100 percent. It is the sound card's own mixer control, so it changes his voice, live voice and every sound at once. It is saved in the settings and set again when E2 starts. After a change from the app he says a short sentence. If he is busy (a talk or a dance), he waits until he is idle, for up to 30 seconds. Several changes in a row give one sentence. He says nothing when he is asleep or muted.
- **Settings** (`robot/tony/settings.py`): character text, voice, pitch, volume, live voice and presenting mode can be changed with `POST /settings` without a new install. The app's **Character** screen does this, and the chat shows E2's errors as small lines.

### Speaking

- He speaks at wake-up, after the wake word, and when asked. He does not interrupt.
- **A reply to his hello needs no wake word.** After the wake-up hello he listens for 15 seconds (`TONY_GREETING_REPLY_SECONDS`, 0 turns it off). Until someone speaks, only the loudness of the room is watched. Nothing is recorded or sent. Then the chat goes on turn by turn, and he knows what he just said. If nobody answers he says nothing and waits for the wake word.
- **Speech he cannot make out.** In turn-by-turn talk, if something was said but no words came out, he asks once: "Sorry, I did not catch that. Can you say it again?" A second failure ends the chat. Silence is not asked about. The speech-to-text request tells Gemini to write the names Iwan, E2, E1 and Hiwonder when a word sounds like one.
- His character is a three-year-old **super genius with Google as his brain**. When chatting he sounds like a child: tiny sentences, small words, simple jokes, play-acting. When asked a real question, or to explain something, he answers it correctly in simple words, always short (two or three sentences, then "Want more?"), searching Google first when that helps (`TONY_SEARCH=0` turns searching off). He never mocks people. The text is in [`robot/tony/character.txt`](../robot/tony/character.txt), so you can change it without changing code.
- **His voice** is Gemini's youthful voice "Leda", told to speak like a three-year-old and raised a little in pitch (`TONY_TTS_VOICE`, `TONY_TTS_STYLE`, `TONY_TTS_PITCH`). Google refuses to design a child's voice from a description. He laughs in real sounds ("Hee hee!"): the live voice reads sound marks such as "giggle" out as words, so he writes none. The sound plays as it arrives, so it starts about a second after the reply is written.
- **Translator.** He says things in other languages, tells you in English what was said, and can interpret between two people until you ask him to stop.
- **He knows the time and place.** Gemini is told the date, the time, and where he is. He has no GPS, so the place comes from the internet address of his network (`robot/tony/where.py`): right to the city, less on a phone hotspot. `TONY_LOCATION=0` turns it off.
- **Waving** uses the robot's own wave, run once, which lifts his hand right up. Nothing else moves his body while it runs.
- **His eyes** are always on: each spoken or typed message goes to Gemini with the current camera picture, so no special words are needed to make him look.
- **Spoken commands.** Turn by turn, E2 acts on these himself: stop, be quiet, you can talk, take a photo (or screenshot), look left, right, up or down, wave, take a step, remember, I am charged, presenting mode, names and face learning. In a live conversation he acts himself on stop, be quiet, you can talk, I am charged, presenting mode, names and face learning. Photos, looks, waves, steps and notes to remember are asked for by Gemini.
- The word "stop" ends a conversation at once. "Be quiet" mutes him. Mute silences the voice until you unmute.
- **Daily voice limit.** Google limits how many sentences each speech model makes in a day. When the first model is full, E2 uses a second one. When both are full, he plays a saved sentence or two beeps, and the app shows a yellow line with the time his voice comes back. Live conversation still works. See [gemini.md](gemini.md).
- There are two wake words. The voice module knows only "Hello Hiwonder" and cannot learn another. "Hey E2" is heard by a small speech model (vosk) on the Pi (`robot/tony/wakephrase.py`). It uses about 3% of one processor core. The microphone is open for it only while E2 waits, and nothing is recorded or sent. It ignores his own voice, so **to cut in while he talks, use "Hello Hiwonder"**. It can miss a quiet "Hey E2", and talk that sounds like it can wake him: the app has a switch to turn it off.

### Moving

- He does not walk. While he speaks, his head, arms and a small side-to-side leg sway move with him. Now and then (at most every 30 seconds) he takes **one little step forward and one back**, run once from the robot's own step files with his arms swinging. He also does it when asked to walk or come. He cannot see the edge of a table: the **Little steps** switch on the app turns it off. No steps while presenting or below 25% battery. Between conversations he fidgets every 10 to 25 seconds. `TONY_ARMS=0` or `TONY_LEGS=0` turns a part off.
- Every movement is limited again inside the robot code. A tilt, including being picked up, stops it for 30 seconds. Movement with speech also ends after 30 seconds at most.
- **No action ever loops.** The repeat count is never `0`, because a looping action keeps going if the connection drops.
- The wake-up dance goes down to the floor, so he needs clear, flat space. A fall stops it, and the floor part starts only if he is still on his feet.
- **Dances you ask for** (the app's Dance button) are the factory's four dances with music and a few short moves. They swing the arms and legs widely, so give him clear space. E2 starts one only when he is idle, standing still and the battery is high enough. It runs once. While it runs he does not listen for the wake word, because of the music. Stop ends it, and so does a fall.

### Battery

- The factory battery number is wrong (see [issues](issues.md), B1), so E2 does not use it. It counts the minutes he has **run since the last charge** and saves that count in a file, so a restart does not reset it.
- A person can set it to full or to the real voltage: say "I am charged", tap **Charged** in the app, or type the voltage from the robot's display (**Set voltage**).
- **The motors' voltage corrects the count upwards.** The motors report the voltage they get (`TonyVolts`). E2 reads it while he is still: at start-up, before he moves or warns, and later at rest when he is not charging. If it says the pack is at least 15 points fuller than the count, he takes the voltage, less a 0.3 V safety margin. He never lowers the count this way. So a pack charged while he was switched off does not give a false low-battery warning. When he takes the voltage, he no longer asks if you charged him. Between readings the count is still an estimate.
- The **board's** voltage does not change the count. The board can read much higher than the robot's display (12.6 V against 11.9 V). A switch, `TONY_BATTERY_ANCHOR=1`, lets E2 use it at start-up. It is off.
- It is shown as a percentage, with "~" because it is an estimate. The pack runs down at different speeds, so each minute is counted by what E2 is doing: asleep 0.25, waiting 0.7, chatting and watching 1.0, moving (dancing, getting up) 1.7. One full pack is 60 minutes of chatting. The asleep weight is measured from display readings taken while E2 slept (about 20 % an hour). The other three are guesses until they are measured. They can be changed with `TONY_BATTERY_WEIGHT_*`.
- Because no single time is right, E2 reports four "time left" figures: if he only slept, only waited, only chatted, or only moved a lot. The Health view in the app shows all four. The health panel shows three (idle, chatting, moving).
- Giving the display voltage corrects the estimate. Read the display while he sleeps or waits. With the motors working the voltage sags and reads low, and the app's voltage curve is for a resting pack.
- **He sees the charger cable when it moves.** The motor voltage jumps up about 0.3 V when the cable goes in and down when it comes out. E2 compares steady readings taken while he is still and quiet. On the cable he says so (asleep too, but not while presenting), gives no battery warning, does not shut down, and gives run time back to the count, half a minute per minute (a guess). If the voltage falls 0.25 V below its best, he stops counting himself as charging. A restart of E2's program remembers the cable for 10 minutes.
- The level alone does not show the cable. A cable that was already in at switch-on is not seen until it moves. So his warnings still begin with "I think", and at the low levels he asks you to say "I am charged".
- At about 30 % he says so once. At 25 % he stops moving and fidgeting. At 20 % he warns, waits 3 minutes for that answer, then says goodbye and shuts down. Each shutdown step is logged: motion stopped, goodbye said, factory services stopped, files saved, power-off command sent.
- If the last run ended without a clean stop while the count was under 70 %, he asks at the next wake-up if you charged him, unless the motors' voltage has already raised the count. If the count is still at 20 % or lower at start-up, he does not wake up. He warns, and shuts down after 3 minutes unless you say "I am charged".

### Power loss

The pack can run flat or the switch can be flipped at any time. So:

- A deploy copies the new code to a new folder, flushes it to disk, and swaps folders in one step. The robot always has a complete program.
- The memory database runs in WAL mode with full sync. Photos are written to a temporary file, flushed, then renamed.
- E2 never updates the operating system.

### Network

- The robot keeps many saved networks. NetworkManager joins the highest in range: **home** (100), **phone hotspot** (50), **other places** (10).
- E2 checks five steps: seen, joined, address given, gateway reached, internet reached. A failed step is named once in the log and in the app.
- Not joined: every 10 seconds E2 scans and joins the best saved network in range, with no limit. The phone hotspot is a saved network, so he joins it as soon as it is on. Each saved network is set to retry without limit. When a join fails, he says why in the log and gives the other saved networks in range their turn before he tries that one again.
- Joined but no address, or the router does not answer, for 40 seconds: E2 joins again. At most once a minute and 3 times in 10 minutes.
- Joined to a network that does not work, and no network cable: E2 tries the other saved networks in range, best first. This happens after 30 seconds with no internet, or 60 seconds with no address or router. He stays on one that reaches the internet. Otherwise he goes back, and leaves that network alone for 3 minutes. He stays on the network that works until it stops working or he restarts.
- While NetworkManager is joining, E2 does not start a second join.
- E2 never makes a network of his own. If he still cannot work after 60 seconds and no network cable is plugged in, he says that he is awake but cannot reach the network, and asks for the phone hotspot. He says it again every 3 minutes (only once while presenting).
- **Weak access point.** At -70 dBm or weaker, with another access point of the same network at least 10 dB stronger, he joins that one. Only while idle and not presenting, at most once in 5 minutes.
- **Weak first join.** In the first 2 minutes after he joins a unit (at power-on, or after any new join), the rule is faster. At -68 dBm or weaker on two looks in a row (5 seconds apart, because one reading can be a dip), he looks for a unit that is at least 10 dB stronger, in any state except a talk or a presentation, and joins it. He looks twice at most for each unit. This moves him before his hello, so the first words of the day go over a good link.
- **Never just silent.** He also says it at once when you say his wake word, or when he cannot make a sentence, and the network is the reason. The sentences are sounds saved on the robot. With none saved yet, he gives two sad beeps.
- Speech is made on the internet, so E2 saves these sentences on the robot while the internet works. He can then say them offline.
- When he is on the phone hotspot and it gives no internet, he says exactly that, and asks you to check mobile data and data roaming.
- "Internet reached" is true when any one of three public addresses answers, because some networks block one of them.
- "Internet reached" failing alone never makes E2 join the same network again. A hotel may need a web-page login.

### History

- E2 keeps its own history in one file on the robot (`history.db`), so runs without a phone are recorded too.
- Every 10 seconds, while E2 is on Wi-Fi, he looks at his radio link: which mesh unit (the end of its address), the band, the signal in dBm and the speed. Each `[wifi]` line in the log ends with the last look, and a `[wifi] link fine` line is written every 5 minutes. This lets a drop be compared with the signal and the unit before it.
- Once a minute it saves the battery, CPU use and heat, memory, free disk, Wi-Fi signal and the Gemini counts. The Gemini counts do not include live conversation. It also saves every line it hears and says, and the start and end of each run with how it ended.
- Samples are kept 30 days, then become one summary per day. Chat and events are kept 90 days.
- The file holds conversations. It stays on the robot and is never put in the repository. **Delete the history** in the app, or `POST /history/clear`, removes it.
- A clock jump moves the current run's rows instead of breaking the charts.

### Privacy and accounts

- E2 has its own Google account. It uploads photos with a token that can only add pictures. Your own account and library are never touched.
- A camera picture goes to Gemini with each message. Faces are recognised on the robot, and no photo is sent to Gemini to find out who someone is.
- No password, key or token is stored in this repository. The Gemini key lives only on the robot.

## The app

### Screens

| Screen | What it shows |
|---|---|
| **Connect** | A full-screen photo of the robot with panels on top. It looks for E2 every 2 seconds while he is not found, and every 12 seconds once he is. The first pass broadcasts. The second pass also sends a direct message to every address of the network, which gets through a phone hotspot where a broadcast is dropped. It says when he was detected. It also shows how the last session ended. Two cards work with no robot: **Saved history**, with the time it was last updated, and **Demo mode**. |
| **Demo mode** | The dashboard and every screen behind it, with made-up data and no robot. See "Demo mode" below. |
| **Dashboard** | Three parts: the live camera (small, 4:3), a health panel (battery in % and minutes, state, Wi-Fi, CPU heat, Gemini calls, camera, **Charged** and **Set voltage**), and the Gemini chat with what E2 heard and said. The chat has a line that says real time or turn by turn, **Mute** and **Wake**, a **Dance** button and a box to type to E2. A yellow line at the top shows while his voice is used up. |
| **Bluetooth card** (on the Wi-Fi screen) | **Pair my phone** opens the 2-minute window and tells what to tap on the phone. After that: the phone's name, whether he is online through it, **Connect now** and **Forget**. |
| **Volume** | A button at the top of the dashboard. A window with a slider (10 to 100 percent) and three quick buttons: Soft, Normal and Loud. Each change is sent when you let go, and E2 says a short sentence at the new level. On a narrow screen the buttons are tighter and the "Control open" pill is a dot. |
| **Character** | Presenting mode, little steps, "Hey E2", live voice, voice, pitch and the text that describes who he is. |
| **Wi-Fi** | The five steps with a tick, cross or dot. The network in use. Saved networks with a kind (home, phone hotspot, other). Nearby networks, and a form to add one. |
| **Health** | Opens when you tap the health panel. Six sections: Battery, CPU and memory, Wi-Fi, Services, Gemini and Runs. Charts for this run, 24 hours, 7 days or 30 days, with touch to read a value. The Battery section shows the drain per hour and the time left for four kinds of use (asleep, idle, chatting, moving a lot). The Services section lists the factory software, E2, the network and clock services and the sound server, and names the other services that run. Runs is a table of earlier runs, newest first, with a heading for each day: start time, how long, battery, chat lines, Gemini, highest CPU temperature and how it ended. Tap a run to read its chat. The app keeps a saved copy, so you can read it when E2 is off (**Saved history** on the Connect screen). See "Saved history" below. |
| **Power** | Shutdown and restart, each behind a confirm screen. The app shows E2's real shutdown steps one by one. |

### Safety

- A large **Stop** is always on screen.
- The app stops and unloads a factory mode when the connection is lost, when the app leaves the screen, or when **every** display is off. Folding the phone turns one display off and the other on, so one display going off does not stop anything.
- While a factory mode is loaded, the app sends `Heartbeat` every 2 to 3 seconds. The robot unloads the mode if the heartbeat stops. This does not stop an action that is already running, which is why actions never loop.
- The factory modes (chat, scene, action, tracking) are behind **Developer modes**. They refuse to start while E2 runs, because E2 already does their job.
- The app never says "off" because it sent a command. It says "should be off" only after the robot has stayed silent for 8 seconds. It says the shutdown did not happen if the robot still answers after 2.5 minutes.
- A real shutdown can only be started again by the power switch. The app says so.
- Ports on the robot have no password. This is accepted for a home network.

### Saved history

- While the app is connected, it saves the run list and every chat in it once a minute, and all charts and the services every 10 minutes. The first save is right after it connects.
- The copy is in the app's own storage on the phone. Android removes it with the app. **Delete the history** in the app removes the copy too.
- With no connection, the view shows "Last updated" with the time. The buttons that change E2 are not there: the Delete button and the way to the Wi-Fi screen.
- The copy holds what E2 had at the last save. What he did after that shows only when the app connects again.

### Demo mode

- For showing the app to someone with no robot. Turn on **Demo mode** on the Connect screen. It also works with no Wi-Fi and without the local network permission.
- A pretend E2 inside the app (`DemoE2` in `:core`) answers in place of the robot, in the same format. So the demo uses the real screens. Its replies to typed messages are fixed sentences, not Gemini.
- While it runs, no command and no request leaves the phone. A real robot on the same network does not notice it.
- A bar at the top says "Demo mode: sample data, no robot" on every screen. The camera shows a drawn picture marked "Sample picture", never "LIVE".
- It saves nothing. The real saved history, last session and address stay as they are.
- The switch in the bar ends it. Shutdown and Restart end it too, and say what they do with a real E2.

### Built for a foldable

The app is made for one phone, the Honor Magic V3. It does not lock the orientation and it is resizable.

| State | Layout |
|---|---|
| Folded (outer screen) | One column. Camera and health side by side, chat below. |
| Unfolded (inner screen) | Camera and health on the left, chat on the right. |
| Half-folded | The two panes split at the hinge. Nothing sits across the crease. |
| Short landscape window | All three parts across. |

The connection, the video and any loaded mode live in a component that outlives the screen. A fold or a rotation does not drop them.

### Phone networking

- A phone hotspot may have no internet, and Android may switch away from a network without it. The app binds its traffic to the Wi-Fi network where it found the robot.
- Android 17 needs the **local network** permission (`ACCESS_LOCAL_NETWORK`). The app asks for it at start.
- Discovery is a UDP broadcast to port 9027. If it fails, you can type the robot's address.

## Limits

- One robot, one user. He talks in English, and translates when asked.
- The app is installed from a file (sideloaded). It is not in a store.
- E2 needs the internet for Gemini and for Photos.
- The robot's Wi-Fi chip is Wi-Fi 5. It cannot join a Wi-Fi 7 or 6 GHz-only network (see [issues](issues.md), O10).
