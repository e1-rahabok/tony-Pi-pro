# 5. Build and install the app

**Goal:** the app is on your phone and opens.

You do not need to write any code for this chapter. You will run three commands.

## How the project is laid out

```mermaid
flowchart TB
    ROOT["tony-Pi-pro/"]
    ROOT --> CORE["core/<br/>Pure Kotlin. No Android code.<br/>Talks to the robot, finds it, does battery maths.<br/>Has unit tests."]
    ROOT --> APP["app/<br/>The Android app.<br/>Screens, colours, the phone's permissions."]
    ROOT --> ROBOT["robot/tony/<br/>E2's program (Python)<br/>runs on the robot"]
    ROOT --> TOOLS["tools/<br/>scripts: deploy, fake robot, probe"]
    ROOT --> PATCH["robot-patches/<br/>small changes to the factory software"]
    APP --> CORE
```

A module is one part of a project. Why two modules? The `core` module has no Android code. So we can test it on a laptop in seconds, without a phone. The `app` module uses `core`.

| File | What is in it |
|---|---|
| `core/.../RobotApi.kt` | The commands the robot understands (load a mode, run an action, heartbeat). A heartbeat is a repeated "still here" signal. |
| `core/.../JsonRpcClient.kt` | Sends a command to the robot over HTTP (the web's protocol) and reads the answer. |
| `core/.../Discovery.kt` | Finds the robot with a UDP broadcast (a short message to every device on the network). |
| `core/.../MjpegReader.kt` | Cuts the robot's video stream into single pictures. |
| `core/.../TonyClient.kt`, `TonyStatus.kt` | Talks to E2's status feed (port 9040). |
| `core/.../Battery.kt` | Battery maths: percent, minutes, warnings. |
| `core/.../FriendlyTime.kt` | Turns a time into words like "today 8:12 am". |
| `app/.../RobotSession.kt` | The "brain" of the app. Keeps the connection, the video and the session history. |
| `app/.../ui/ConnectScreen.kt` | The first screen. |
| `app/.../ui/MainScreen.kt` | The dashboard. |
| `app/.../ui/Theme.kt` | Colours and fonts. |
| `app/src/main/AndroidManifest.xml` | The app's permissions and settings. |

## Step 1. Run the tests

```bash
./gradlew :core:test
```

On Windows PowerShell, use `.\gradlew.bat :core:test`. The first run downloads a lot of files. It can take 5 to 10 minutes. You should see `BUILD SUCCESSFUL`.

## Step 2. Build the app

```bash
./gradlew :app:assembleDebug
```

The finished file is here:

```
app/build/outputs/apk/debug/app-debug.apk
```

An **APK** is an app installer for Android. A **debug** build is a test version that you make yourself. It is not for the Play Store.

## Step 3. Install it on your phone

`adb` is a tool that lets your computer control your phone. Make sure `adb devices` shows your phone ([chapter 3](03-prepare-your-phone.md)). Then run:

```bash
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

`-r` means "replace the old version if there is one". You may have more than one phone or emulator (a virtual phone). Then add `-s <serial>`, with the serial number from the `adb devices` list: `adb -s <serial> install -r ...`.

You should see `Success`. Open the app from the phone's app list. Its name is **TonyPi Pro Control**. You can also start it from the laptop:

```bash
adb shell am start -n com.e1rahabok.tonypipro/.MainActivity
```

## Step 4. First start

1. The phone asks for permission to use the **local network** or **nearby devices**. Allow it. Without it, the app cannot see the robot.
2. You see the Connect screen. If a robot is on, and on the same Wi-Fi, the card turns green. It shows "Detected at ...". If not, the card is amber (orange-yellow). Both are fine for now.

![The Connect screen](img/connect-screen.png)

## Updating the app later

1. Change something.
2. Do steps 2 and 3 again.

The app keeps its saved data when you install with `-r`.

## If something fails

| You see | Likely cause | Fix |
|---|---|---|
| `SDK location not found` | `local.properties` missing | Create it ([chapter 2](02-prepare-your-computer.md), step 5). |
| `JAVA_HOME is not set` | Java not found | Set `JAVA_HOME` to Android Studio's `jbr` folder. |
| `Failed to find target with hash string 'android-37.2'` | Platform not installed | In the SDK Manager install **Android 37.2**. |
| `INSTALL_FAILED_OLDER_SDK` | Your phone has an older Android than the app needs | See [chapter 9](09-customise-for-your-phone.md): lower `minSdk`. |
| `INSTALL_FAILED_USER_RESTRICTED` | The phone blocks installs over USB | Turn on **Install via USB** in Developer options. |
| `no devices/emulators found` | The computer cannot see the phone | Check [chapter 3](03-prepare-your-phone.md). |
| `device unauthorized` | You did not tap Allow on the phone | Unplug the cable, plug it in again, then tap Allow. |

Next: [6. Try it without a robot](06-run-without-a-robot.md).
