# 1. The big picture

**Goal of this chapter:** by the end you can explain, in your own words, what each part does. You can explain why there are three computers. You do not install anything yet.

## The idea in one paragraph

A TonyPi Pro is a small humanoid robot (shaped like a person). Its brain is a Raspberry Pi 5 (a very small computer). Its eye is a camera. It also has a microphone and speaker module (part).

When it is new, you control it with Hiwonder's phone app. We wanted something different. We wanted a robot like a **cheerful three-year-old with a grown-up's knowledge**. It wakes up on its own, looks around and talks. It remembers people. It needs no phone.

The "grown-up knowledge" comes from **Google Gemini**. Gemini is an AI service in the cloud (Google's servers on the internet). The robot only has to do three things:

1. Listen.
2. Send what it hears and sees to Gemini.
3. Speak and act on the answer.

The phone app is an extra **dashboard** (a screen that shows information). The robot has no screen. So the app helps you watch the robot and find problems. The robot never needs the app.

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
| **Phone** | Any Android phone | Shows the dashboard. You can switch the phone off and the robot keeps working. |
| **Robot** | A Raspberry Pi 5 computer inside the robot's body. It runs Linux (Raspberry Pi OS), an operating system (the computer's main software). | Moves the 18 servo motors (small motors in the joints). Runs the camera, listens and speaks. Runs two programs: one from the vendor (the maker, Hiwonder) and E2's. |
| **Cloud** | Google's servers | Does the hard thinking. The robot cannot do this itself. A Raspberry Pi is far too small to run a large AI model. |

Your **laptop** is a fourth computer. You need it only to build and install. After that you can switch it off.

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

The picture above shows **turn by turn**, which typed messages use. In a **live conversation**, which starts after a wake word, your voice goes to Gemini as you speak, and the answer starts about a second after you stop. You still take turns: he does not hear you while he talks.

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

- **Hiwonder's program** (`tonypi.service`) is the factory software.
  - It knows how to move the servos. It can run actions such as "stand up" or "wave".
  - We do **not** copy or change its source (its program code).
  - We call it like a library (ready-made code), over a local network door.
  - We added small patches (small changes), for battery, power, the motors' voltage and small head and body moves. They are kept in `robot-patches/`.
- **E2's program** (`tony.service`) is ours.
  - It is written in Python (a programming language) and is in `robot/tony/`.
  - It decides *when* to move, speak, sleep and shut down.
  - It starts by itself at power-on.

A **service** is a program that Linux starts automatically and restarts if it crashes.

## Why this split?

| Decision | Reason |
|---|---|
| Robot works without the phone | In real use, E2 is a desk companion for a presenter (a person giving a talk). The phone is not in your hand. |
| AI in the cloud | A Pi 5 cannot run a model this good. You pay for the cloud by how much you use it. The cost stays small for light use (see [chapter 8](08-gemini-and-photos.md)). |
| Our own service next to the vendor's | We can update E2 without touching the factory software, and easily go back to an older version. |
| App only watches | If the phone stops working, nothing breaks. The safety rules (battery, fall detection) are on the robot. |

## Glossary

Read this once. Every term below is used later.

| Term | Plain meaning |
|---|---|
| **Android app / APK** | An app for Android phones. An APK is the file you install. |
| **Kotlin** | The programming language Android apps are written in (here). |
| **Jetpack Compose** | Google's set of tools for drawing Android screens with code. |
| **Gradle** | The tool that turns the source code (program text) into an APK. You run `./gradlew`. |
| **Android Studio** | Google's free program for making Android apps. We mainly use what it installs: the SDK and a Java runtime (software that runs Java programs). |
| **SDK** | The Android "toolbox". It has the libraries (ready-made code) and tools needed to build apps. |
| **adb** | "Android Debug Bridge". A command on your laptop that talks to your phone. It installs apps and takes screenshots. |
| **Developer options / USB debugging** | A hidden phone setting that lets your laptop control the phone. |
| **Raspberry Pi** | A credit-card-sized Linux computer. The robot has a Pi 5. |
| **Linux / Raspberry Pi OS** | The operating system on the robot. |
| **SSH** | A way to type commands on the robot from your laptop over the network, securely. |
| **systemd / service** | Linux's way of starting programs at boot (when the computer starts). A "service" is such a program. |
| **IP address** | A number such as `192.168.1.40` that names a device on your Wi-Fi. It can change. |
| **Port** | A number that names one network entry point on a device. Port `9030` belongs to one program. |
| **HTTP** | The rules for sending data on the web. Browsers and our app both use it. |
| **JSON-RPC** | A way to ask another computer to do something, by sending a small JSON (text data) message. The robot's vendor service uses this. |
| **MJPEG** | A video made of many JPEG pictures, sent one after another. It is easy to show. |
| **UDP broadcast** | A message sent to every device on the Wi-Fi at once, asking "who is there?". The app uses it to find the robot. |
| **mDNS / discovery** | Finding a device without knowing its address. |
| **Servo** | A small motor that moves a joint to an exact angle. The robot has many. |
| **IMU** | A tilt and motion sensor. The robot uses it to know if it is standing or lying down. |
| **Wake word** | A phrase that wakes him: "Hello Hiwonder" (the voice module listens for it) or "Hey E2" (software on the robot). |
| **ASR** | Automatic speech recognition: speech to text. |
| **TTS** | Text to speech. |
| **LLM** | Large language model: an AI that reads and writes text. Gemini is one. |
| **API key** | A password that lets a program use a cloud service and charges your account. Keep it secret. |
| **OAuth** | A safe way to let a program use your Google account. You do not give it your password. |
| **Token** | What OAuth gives the program instead of a password. You can cancel it. |
| **Fake robot** | A small script that pretends to be the robot so you can test the app. |
| **Monotonic clock** | A stopwatch that cannot jump when the computer's clock is corrected. Important: see [chapter 10](10-troubleshooting.md). |

## You are done when

- You can draw the three computers and say what each does.
- You can explain why the app is optional.
- You know what "service", "port" and "SSH" mean.

Next: [2. Prepare your computer](02-prepare-your-computer.md).
