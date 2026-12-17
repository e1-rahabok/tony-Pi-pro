# 2. Prepare your computer

**Goal:** a laptop that can build the Android app, copy files to the robot, and run Python scripts.

These steps are for **Windows 11**, which is what was used. Mac and Linux notes are in the boxes.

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

1. Download **Git for Windows** from <https://git-scm.com/download/win> and install it with the defaults. It also gives you **Git Bash**, a terminal where Unix commands work.
2. Optional but friendly: **GitHub Desktop**, from <https://desktop.github.com>, to download the repository with a button.

> **Mac:** Git is installed with the Xcode command-line tools (`xcode-select --install`). **Linux:** `sudo apt install git`.

## 2. Python 3: for the helper scripts

1. Install Python 3.12 or newer from <https://www.python.org/downloads/>. Tick **Add Python to PATH** on the first screen.
2. Check in a terminal: `python --version`.
3. The scripts in `tools/` use only Python's standard library, except the robot tests which need `flask`. Install it once: `python -m pip install flask`.

## 3. Android Studio: the Android toolbox

1. Download **Android Studio** from <https://developer.android.com/studio> and install it. Start it once and let it finish its first-run downloads.
2. Open **More actions, SDK Manager**. On the **SDK Platforms** tab tick the platform that matches the app. This repository needs **Android 17 (API 37.2)**. If you plan to lower the requirement for an older phone ([chapter 9](09-customise-for-your-phone.md)), tick that phone's version too.
3. On the **SDK Tools** tab make sure **Android SDK Platform-Tools** (this contains `adb`) and **Android SDK Build-Tools** are ticked. Click **Apply**.
4. Note the **SDK location** at the top of the SDK Manager. On Windows it is normally `C:\Users\<you>\AppData\Local\Android\Sdk`.

> You will rarely open Android Studio itself. You mostly need what it installs. You may use it to edit code, but the build works from a terminal.

## 4. Tell Gradle where Java is

Gradle, the build tool, needs a Java runtime. Android Studio ships one.

- Windows, set an environment variable named `JAVA_HOME` to `C:\Program Files\Android\Android Studio\jbr`. Search Windows for "environment variables" and add it under **User variables**. Open a new terminal afterwards.
- In Git Bash you can instead set it for one session: `export JAVA_HOME="C:\\Program Files\\Android\\Android Studio\\jbr"`.

Also add `platform-tools` to your PATH so `adb` works anywhere:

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

Create a file named `local.properties` in the repository's top folder that points at your SDK. This file is private to your machine and is ignored by git:

```properties
sdk.dir=C\:\\Users\\YOURNAME\\AppData\\Local\\Android\\Sdk
```

(Android Studio writes this file for you if you open the project once.)

## 6. An SSH key for the robot

SSH lets you type commands on the robot from your laptop. A **key** is safer than a password, and lets scripts connect without asking.

```bash
ssh-keygen -t ed25519 -N "" -f ~/.ssh/tonypi_ed25519
```

This creates a private key (`tonypi_ed25519`, never share it) and a public key (`tonypi_ed25519.pub`). Copy the public key to the robot once, using the robot's password from Hiwonder's manual:

```bash
ssh-copy-id -i ~/.ssh/tonypi_ed25519.pub pi@<robot-ip>
```

On Windows, if `ssh-copy-id` is missing, run:

```bash
type %USERPROFILE%\.ssh\tonypi_ed25519.pub | ssh pi@<robot-ip> "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys"
```

You find `<robot-ip>` in [chapter 4](04-know-your-robot.md). The deploy scripts use this key by default (`~/.ssh/tonypi_ed25519`).

## 7. Check everything

Run these. Each should print a version or help text, not an error.

| Command | Expect |
|---|---|
| `git --version` | a version |
| `python --version` | 3.12 or newer |
| `adb version` | Android Debug Bridge version |
| `echo $JAVA_HOME` | the Android Studio `jbr` folder |
| `ssh -V` | OpenSSH version |

Then try the first build. It will take several minutes the first time, because Gradle downloads its parts:

```bash
./gradlew :core:test
```

`BUILD SUCCESSFUL` means the toolchain works. (We build the full app in [chapter 5](05-build-the-app.md).)

## Versions used

These are the versions this project was built and tested with. Newer ones may exist when you read this. If a build fails after you update, go back to these.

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
