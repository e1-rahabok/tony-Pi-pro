# 2. Prepare your computer

**Goal:** get a laptop that can do three things:

- build the Android app
- copy files to the robot
- run Python scripts (small programs in the Python language)

These steps are for **Windows 11**, because that is what was used. Notes for Mac and Linux are in the boxes.

```mermaid
flowchart LR
    A[Install Git] --> B[Install Python]
    B --> C[Install Android Studio]
    C --> D[Install SDK pieces]
    D --> E[Set JAVA_HOME]
    E --> F[Get the code]
    F --> G[Create an SSH key]
    G --> H[Check everything]
```

## 1. Git: to download the code

Git is a tool that downloads code and keeps track of changes.

1. Download **Git for Windows** from <https://git-scm.com/download/win>.
2. Install it with the defaults. It also gives you **Git Bash**. This is a terminal (a window where you type commands). Unix (Linux-style) commands work in it.
3. Optional and easy to use: **GitHub Desktop**, from <https://desktop.github.com>. It downloads the repository (the project's folder of files) with a button.

> **Mac:** Git is installed with the Xcode command-line tools (`xcode-select --install`). **Linux:** `sudo apt install git`.

## 2. Python 3: for the helper scripts

1. Install Python 3.12 or newer from <https://www.python.org/downloads/>.
2. On the first screen, tick **Add Python to PATH**. PATH is the list of folders where the computer looks for commands.
3. Check it in a terminal: `python --version`.
4. The scripts in `tools/` use only Python's standard library (the code that comes with Python). The robot tests and the pretend E2 also need a few packages. Install them once: `python -m pip install flask requests numpy pillow`.

## 3. Android Studio: the Android toolbox

1. Download **Android Studio** from <https://developer.android.com/studio> and install it.
2. Start it once. Wait until its first downloads finish.
3. Open **More actions, SDK Manager**. The SDK is the set of tools for building Android apps.
4. On the **SDK Platforms** tab, tick the platform (Android version) that matches the app. This repository needs **Android 17 (API 37.2)**. Do you plan to lower this for an older phone ([chapter 9](09-customise-for-your-phone.md))? Then tick that phone's version too.
5. On the **SDK Tools** tab, check that **Android SDK Platform-Tools** and **Android SDK Build-Tools** are ticked. Platform-Tools contains `adb`, a command that talks to your phone.
6. Click **Apply**.
7. Write down the **SDK location** at the top of the SDK Manager. On Windows it is normally `C:\Users\<you>\AppData\Local\Android\Sdk`.

> You will not often open Android Studio. You mostly need what it installs. You may use it to edit code. But you can build from a terminal.

## 4. Tell Gradle where Java is

Gradle is the tool that builds the app. It needs a Java runtime (software that runs Java programs). Android Studio includes one.

- On Windows, set an environment variable (a named setting) called `JAVA_HOME`:
  1. Search Windows for "environment variables".
  2. Under **User variables**, add `JAVA_HOME` with the value `C:\Program Files\Android\Android Studio\jbr`.
  3. Open a new terminal.
- In Git Bash, you can set it for one session (one open window) instead: `export JAVA_HOME="C:\\Program Files\\Android\\Android Studio\\jbr"`.

Also add `platform-tools` to your PATH. Then `adb` works in any folder:

```bash
export PATH="$PATH:$LOCALAPPDATA/Android/Sdk/platform-tools"
adb version
```

If `adb version` prints a version line, it works.

## 5. Get the code

```bash
git clone https://github.com/e1-rahabok/tony-Pi-pro.git
cd tony-Pi-pro
```

Create a file named `local.properties` in the repository's top folder. In it, write where your SDK is, like the example below. This file is only for your computer. Git ignores it.

```properties
sdk.dir=C\:\\Users\\YOURNAME\\AppData\\Local\\Android\\Sdk
```

(Android Studio writes this file for you if you open the project once.)

## 6. An SSH key for the robot

SSH is a secure way to type commands on the robot from your laptop. A **key** is a special file that proves who you are. It is safer than a password. It also lets scripts log in without asking.

```bash
ssh-keygen -t ed25519 -N "" -f ~/.ssh/tonypi_ed25519
```

This creates a private key (`tonypi_ed25519`, never share it) and a public key (`tonypi_ed25519.pub`). Copy the public key to the robot once. Use the robot's password from Hiwonder's manual:

```bash
ssh-copy-id -i ~/.ssh/tonypi_ed25519.pub pi@<robot-ip>
```

On Windows, if `ssh-copy-id` is missing, run this in **Command Prompt**:

```bash
type %USERPROFILE%\.ssh\tonypi_ed25519.pub | ssh pi@<robot-ip> "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys"
```

`<robot-ip>` is the robot's IP address (its number on the network). [Chapter 4](04-know-your-robot.md) shows how to find it. The deploy scripts (they copy E2's program to the robot) use this key by default (`~/.ssh/tonypi_ed25519`).

## 7. Check everything

Run these commands. Each should print a version or help text, not an error.

| Command | Expect |
|---|---|
| `git --version` | a version |
| `python --version` | 3.12 or newer |
| `adb version` | Android Debug Bridge version |
| `echo $JAVA_HOME` | the Android Studio `jbr` folder |
| `ssh -V` | OpenSSH version |

Then try the first build. The first time takes several minutes, because Gradle downloads its parts:

```bash
./gradlew :core:test
```

`BUILD SUCCESSFUL` means your tools work. (We build the full app in [chapter 5](05-build-the-app.md).)

## Versions used

This project was built and tested with these versions. There may be newer ones when you read this. If a build fails after you update, go back to these.

| Item | Version |
|---|---|
| Android Gradle Plugin | 9.5.3 |
| Kotlin and Compose compiler plugin | 2.5.0 |
| Gradle | 9.9.4 |
| Compose BOM | 2026.12.00 |
| Android Studio JDK | 25 (code compiles for Java 17) |
| `compileSdk` | 37.2 (install `platforms;android-37.2`) |

## You are done when

- `./gradlew :core:test` says `BUILD SUCCESSFUL`.
- `adb version` works.
- You have an SSH key pair.

Next: [3. Prepare your phone](03-prepare-your-phone.md).
