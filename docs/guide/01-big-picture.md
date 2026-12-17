# 1. The big picture

**Goal of this chapter:** by the end you can explain, in your own words, what each part does and why there are three computers involved. No installing yet.

## The idea in one paragraph

A TonyPi Pro is a small humanoid robot with a Raspberry Pi 5 as its brain, a camera for an eye, and a microphone and speaker module. Out of the box it is controlled by Hiwonder's phone app. We wanted something different: a robot that behaves like a **cheerful three-year-old with a grown-up's knowledge**. It wakes up on its own, looks around, talks, remembers people, and needs no phone. The "grown-up knowledge" comes from **Google Gemini**, an AI service in the cloud. The robot only has to listen, send what it hears and sees to Gemini, and speak and act on the answer.

The phone app is a **dashboard** on the side. It is useful for watching and troubleshooting, because the robot has no screen. It is never required.

## The three computers

```mermaid
flowchart LR
    subgraph Phone["1. Your phone"]
        APP[Android app<br/>dashboard]
    end
    subgraph Robot["2. The robot (Raspberry Pi 5)"]
        VENDOR[Vendor software<br/>servos, camera]
        E2[E2's program<br/>voice, memory, motion rules]
        MIC[Mic + speaker module]
    end
    subgraph Cloud["3. Google cloud"]
        GEM[Gemini<br/>hear, see, think, speak]
        PH[Google Photos]
    end
    APP <-- "Wi-Fi: video, status, commands" --> E2
    APP <-- "Wi-Fi: vendor commands" --> VENDOR
    E2 --> VENDOR
    MIC --> E2
    E2 <-- "internet" --> GEM
    E2 -- "photos" --> PH
```

| Computer | What it is | What it does |
|---|---|---|
| **Phone** | Any Android phone | Shows the dashboard. You can switch it off and the robot carries on. |
| **Robot** | A Raspberry Pi 5 computer inside the robot's body, running Linux (Raspberry Pi OS) | Moves the 18 servo motors, runs the camera, listens, speaks. Runs two programs: the vendor's, and E2's. |
| **Cloud** | Google's servers | Does the heavy thinking. The robot cannot do this itself: a Raspberry Pi is far too small to run a large AI model. |

Your **laptop** is a fourth computer, but only while you are building and installing. After that it can be switched off.

## What happens when you talk to E2

```mermaid
sequenceDiagram
    participant You
    participant Mod as Voice module
    participant E2 as E2 (Pi)
    participant G as Gemini
    You->>Mod: "Hello Hiwonder"
    Mod->>E2: wake signal (5 bytes over USB serial)
    E2->>You: chime
    You->>E2: "What do you see?" (microphone)
    E2->>G: your audio + a camera picture
    G->>E2: written answer
    E2->>G: ask for the answer as speech
    G->>E2: audio
    E2->>You: speaks (speaker)
    E2->>E2: noted in memory, shown in the app's chat
```

A reply takes about 5 to 7 seconds. Most of that is the recording waiting for you to finish speaking, then three round trips to Google. You speak, then you wait, then it answers. It is not a live phone call.

## The two programs on the robot

```mermaid
flowchart TB
    subgraph Pi["Raspberry Pi 5"]
        V["tonypi.service<br/>(Hiwonder's)<br/>ports 9030 and 8080"]
        T["tony.service<br/>(ours: E2)<br/>port 9040"]
        S[(servos)]
        C[(camera)]
    end
    T -- "asks to move" --> V
    V --> S
    V --> C
    T -- "reads camera frames" --> C
```

- **Hiwonder's program** (`tonypi.service`) is the factory software. It knows how to move the servos and run actions such as "stand up" or "wave". We do **not** copy or change its source. We call it like a library, over a local network door, and we added two small patches (battery, power) that are kept in `robot-patches/`.
- **E2's program** (`tony.service`, written in Python, in `robot/tony/`) is ours. It decides *when* to move, speak, sleep and shut down. It starts by itself at power-on.

A **service** is a program that Linux starts automatically and restarts if it crashes.

## Why this split?

| Decision | Reason |
|---|---|
| Robot works without the phone | In real use (a presenter's desk companion) the phone is not in your hand. |
| AI in the cloud | A Pi 5 cannot run a model this good. The cloud is billed by use, which stays small for light use (see [chapter 8](08-gemini-and-photos.md)). |
| Our own service next to the vendor's | We can update E2 without touching the factory software, and roll back easily. |
| App only watches | If the phone dies, nothing breaks. Safety logic (battery, fall detection) lives on the robot. |

## Glossary

Read this once. Every term below is used later.

| Term | Plain meaning |
|---|---|
| **Android app / APK** | An app for Android phones. An APK is the installable file. |
| **Kotlin** | The programming language Android apps are written in (here). |
| **Jetpack Compose** | Google's toolkit for drawing Android screens with code. |
| **Gradle** | The tool that turns the source code into an APK. You run `./gradlew`. |
| **Android Studio** | Google's free program for Android development. We mainly use what it installs (the SDK and a Java runtime). |
| **SDK** | The Android "toolbox" of libraries and tools needed to build apps. |
| **adb** | "Android Debug Bridge". A command that talks to your phone from your laptop, to install apps and take screenshots. |
| **Developer options / USB debugging** | A hidden phone setting that lets your laptop control the phone. |
| **Raspberry Pi** | A credit-card-sized Linux computer. The robot has a Pi 5. |
| **Linux / Raspberry Pi OS** | The operating system on the robot. |
| **SSH** | A way to type commands on the robot from your laptop over the network, securely. |
| **systemd / service** | Linux's way of starting programs at boot. A "service" is such a program. |
| **IP address** | A number such as `192.168.1.40` that names a device on your Wi-Fi. It can change. |
| **Port** | A number that names one network entry point on a device. Port `9030` belongs to one program. |
| **HTTP** | The web's language. Browsers and our app both use it. |
| **JSON-RPC** | A way to call a function on another computer by sending a small JSON message. The robot's vendor service speaks this. |
| **MJPEG** | A video stream made of many JPEG pictures, one after another. It is easy to show. |
| **UDP broadcast** | A message sent to every device on the Wi-Fi at once, asking "who is there?". The app uses it to find the robot. |
| **mDNS / discovery** | Finding a device without knowing its address. |
| **Servo** | A small motor that moves a joint to an exact angle. The robot has many. |
| **IMU** | A tilt and motion sensor. The robot uses it to know if it is upright or lying down. |
| **Wake word** | A phrase ("Hello Hiwonder") the voice module listens for all the time. |
| **ASR** | Automatic speech recognition: speech to text. |
| **TTS** | Text to speech. |
| **LLM** | Large language model: an AI that reads and writes text. Gemini is one. |
| **API key** | A password that lets a program use a cloud service and charges your account. Keep it secret. |
| **OAuth** | A safe way to let a program use your Google account without giving it your password. |
| **Token** | What OAuth gives the program instead of a password. It can be revoked. |
| **Fake robot** | A small script that pretends to be the robot so you can test the app. |
| **Monotonic clock** | A stopwatch that cannot jump when the wall-clock time is corrected. Important: see [chapter 10](10-troubleshooting.md). |

## You are done when

- You can draw the three computers and say what each does.
- You can explain why the app is optional.
- You know what "service", "port" and "SSH" mean.

Next: [2. Prepare your computer](02-prepare-your-computer.md).
