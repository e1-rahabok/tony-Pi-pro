# 3. Prepare your phone

**Goal:** your laptop can install apps on your phone and take screenshots of it.

The exact menu names differ between makers (Samsung, Honor, Pixel, Xiaomi). The idea is the same everywhere. The screenshots in this guide come from an Honor Magic V3 on MagicOS 11, so names below follow it.

```mermaid
flowchart TD
    A[Settings, About phone] --> B[Tap Build number 7 times]
    B --> C[Developer options appear]
    C --> D[Turn on USB debugging]
    D --> E{How to connect?}
    E -->|Cable| F[Plug in, set USB to File transfer, tap Allow]
    E -->|No cable| G[Turn on Wireless debugging, pair with a code]
    F --> H[adb devices shows the phone]
    G --> H
```

## Step 1. Switch on Developer options

1. Open **Settings, About phone**.
2. Tap **Build number** seven times. The phone says "You are now a developer".
3. Go back to **Settings, System, Developer options** (on some phones it sits right under Settings).
4. Turn on **USB debugging**.
5. Honor, Xiaomi and Oppo also hide switches such as **Allow USB debugging while charging**, **Install via USB** and **USB debugging (Security settings)**. Turn on those you find.

## Step 2a. Connect with a cable

1. Use a **data** cable. Charge-only cables are common and silently fail.
2. Plug the phone into the laptop.
3. Pull down the notification shade, tap the USB notice, and choose **File transfer** (not "Charging only").
4. The phone shows **Allow USB debugging?** Tick **Always allow** and tap **Allow**.
5. On the laptop run:

```bash
adb devices
```

You should see a line with a serial number and `device`. If it says `unauthorized`, accept the prompt on the phone. If the list is empty, see the box below.

> **If `adb devices` is empty on an Honor (this happened to us).** Windows sometimes lists the phone's "ADB Interface" as fine, yet adb sees nothing. Try these, in this order:
>
> 1. Switch the USB mode away from "Charging only".
> 2. Turn USB debugging off and on again.
> 3. In Developer options, tap **Revoke USB debugging authorisations**. Then unplug and replug the cable.
> 4. Run `adb kill-server`, then `adb devices`.
> 5. Use the wireless method below.

## Step 2b. Connect with no cable (wireless debugging)

Useful when the cable misbehaves, and for working while the phone sits on a stand. The phone and laptop must be on the same Wi-Fi.

1. In Developer options turn on **Wireless debugging**.
2. Tap **Pair device with pairing code**. The phone shows an address like `192.168.1.9:44429` and a six-digit code. **The pairing port is different from the port on the main Wireless debugging screen, and both change when you toggle the switch.**
3. On the laptop:

```bash
adb pair 192.168.1.9:44429        # type the six digits when asked
adb connect 192.168.1.9:36227      # the port shown on the MAIN Wireless debugging screen
adb devices
```

You only pair once per laptop. The connect port changes every time wireless debugging is switched on.

## Step 3. Keep the screen on during testing

Testing is easier if the screen does not lock after 30 seconds. These are temporary:

```bash
adb shell settings put system screen_off_timeout 1800000   # 30 minutes
adb shell settings put global stay_on_while_plugged_in 3   # stay awake while charging
```

To put them back later:

```bash
adb shell settings put system screen_off_timeout 60000
adb shell settings put global stay_on_while_plugged_in 0
```

(Honor's MagicOS has no "never sleep" option in its own settings, which is why we set it this way.)

## Step 4. Taking screenshots from the laptop (and foldables)

```bash
adb exec-out screencap -p > shot.png
```

On a **foldable** the phone has two displays and the command needs the display's id:

```bash
adb shell dumpsys SurfaceFlinger --display-id        # lists the ids
adb exec-out screencap -p -d <display id> > shot.png
```

If the saved file will not open, a warning line was written in front of the PNG. Open the file in a text editor, delete the first line, and save.

To tap on the screen from the laptop, use `adb shell input tap X Y`. Do not add the long display id. The default display is the right one.

## Step 5. Local network permission (Android 17)

Android 17 asks an app for the **Local network** permission before it can talk to devices on your Wi-Fi, such as the robot. The app asks for it the first time. If discovery finds nothing, open **Settings, Apps, TonyPi Pro Control, Permissions** and allow **Nearby devices** or **Local network**.

## You are done when

- `adb devices` lists your phone as `device`.
- You can take a screenshot of the phone from the laptop.

Next: [4. Know your robot](04-know-your-robot.md).
