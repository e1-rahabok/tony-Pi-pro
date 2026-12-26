# Words we use on purpose

Some English words mean many things. "Connected" can mean five different things on this robot. That makes problems hard to find. So we use **one word for one thing**, and we name each step of a process. When something fails, we say **which step** failed.

Rule: if a word is in the "Do not use alone" column, use the exact words from the second column instead.

## 1. Words we avoid, and what to say instead

| Do not use alone | Say instead |
|---|---|
| connected | **joined** (Wi-Fi), **address given** (IPv4), **gateway reached**, **internet reached**, **control open** (the app talks to the robot), **E2 answering** |
| online / up / ready | Name the step that works: for example "address given" or "E2 answering" |
| sleeping | **asleep** (camera off, still standing) |
| idle | **waiting** (awake, waits for the wake word) |
| stopped | **Stop pressed** (motion halted), **shut down** (software closing, then power off), **off** (no power, no answer) |
| full / low (battery) | A number with its kind: **estimate**, **display**, or **confirmed**. See section 5. |
| heard | **woken** (module sent the wake signal), **recorded**, **transcribed** (Gemini returned text) |

## 2. Wi-Fi: five steps, in order

A robot can pass step 1 and fail step 3. Always say the last step that **worked**.

| Step | Word | Meaning | How we check |
|---|---|---|---|
| 1 | **Seen** | The network name shows in a scan. | Scan list |
| 2 | **Joined** | The robot passed the password check and is linked to one access point. | The Wi-Fi manager says the link is up |
| 3 | **Address given** | The router gave the robot an IPv4 address. | The robot has an IPv4 address on its Wi-Fi |
| 4 | **Gateway reached** | The robot can talk to the router. | A reply from the router's address |
| 5 | **Internet reached** | The robot can reach the internet (needed for Gemini). | A reply from a public server |

Example sentence: "Joined, no address given." That is what we found in the [Wi-Fi investigation](wifi-investigation.md).

## 3. Phone app to E2: four steps

| Step | Word | Meaning |
|---|---|---|
| 1 | **Found** | The robot answered the app's search on the network. |
| 2 | **Control open** | The app opened its control session and sends its heartbeat. |
| 3 | **E2 answering** | E2's own service answers its status feed. (The factory software can run without E2.) |
| 4 | **Video showing** | Pictures from the camera arrive in the app. |

"Control open but E2 not answering" means: the factory software runs, E2 does not.

## 4. The robot's states (one word each)

| State | Meaning |
|---|---|
| **starting** | E2 just started. |
| **getting up** | He is standing up after a fall or at power-on. |
| **waking** | The wake-up look around, wave and hello. |
| **waiting** | Awake. Waits for the wake word. |
| **listening** | A conversation is open. He waits for your voice. |
| **thinking** | He waits for Gemini. |
| **speaking** | He is talking. |
| **dancing** | He is running a dance. |
| **asleep** | After 3 quiet minutes. Camera off. Still standing. The wake word wakes him. |
| **muted** | His voice is off. He still listens and acts. |
| **shutting down** | Logged steps, then power off. |

Motion words: **Stop pressed** halts a move only. **Shut down** closes the software and powers off. **Off** means no power and no answer.

## 5. Battery: three kinds of number

| Kind | Meaning | Trust |
|---|---|---|
| **display** | The voltage shown on the robot's own screen. | Best. A person reads it. |
| **estimate** | E2's run-time count from the last charge (shown with "~"). | A guess. |
| **confirmed** | A person said "I am charged" or typed the voltage. | The start of a record. |

The controller board's own number is **not used** (issue B1 in [issues.md](issues.md)).

## 6. Voice: five steps

These steps are for **turn by turn**. In a live conversation there is no separate recording: sound goes to Gemini as you speak.

| Step | Word | Meaning |
|---|---|---|
| 1 | **Woken** | The voice module sent its wake signal (or E2 heard "Hey E2"), and E2 played a chime. |
| 2 | **Recorded** | E2 captured sound after the beep. |
| 3 | **Transcribed** | Gemini returned the words you said. |
| 4 | **Answered** | Gemini returned a reply. |
| 5 | **Spoken** | The reply played on the speaker. |

"Woken, not recorded" and "recorded, not transcribed" point to very different causes.

## 7. Camera and Gemini

| Thing | Steps |
|---|---|
| Camera | **opened**, then **frames arriving**, then **face seen** |
| Gemini | **internet reached**, then **key accepted**, then **answered**. A **blocked** state means the quota ran out. |

## 8. Talking and power

| Word | Meaning |
|---|---|
| **live conversation** or **real time** | Your voice goes to Gemini as you speak. The answer starts about a second after you stop. |
| **turn by turn** | E2 records until you pause, sends it, then plays the answer. Typed messages work this way. |
| **cut in** | Stop him while he talks, by saying "Hello Hiwonder". |
| **wake word** | A phrase that wakes him. There are two: "Hello Hiwonder" and "Hey E2". Right after his wake-up hello, a reply needs no wake word for 15 seconds. |
| **voice used up** | Both speech models reached their daily limit. He cannot make new sentences. |
| **saved sentence** | A sentence kept on the robot as sound, so he can say it without new speech. |
| **weak access point** | -70 dBm or weaker (-68 dBm or weaker in the first 2 minutes after joining it). |
| **motor voltage** | The voltage one motor gets from the battery. It follows the pack and the charger cable. |
| **charging** | E2 saw the charger cable go in and has not seen it come out. |
| **presenting mode** | Short and quiet, for a talk. |
| **demo mode** | The app with made-up data and no robot. |
| **saved history** | The copy of E2's history on the phone, for reading while he is off. |

## 9. Where these words are used

- The app's Wi-Fi screen shows the five Wi-Fi steps with a tick, a cross or a dot (not checked yet), and a one-line summary of the first step that failed.
- E2's Wi-Fi watchdog checks the five steps, names the failed one once in the log, and acts on it (see [design.md](design.md), Network).
- The app says "Control open to …" when the link to E2 works, and "E2 is not answering" when the robot answers but E2's own program does not.
- The robot's state is shown as "waiting" (not "idle") and "asleep" (not "sleeping").
