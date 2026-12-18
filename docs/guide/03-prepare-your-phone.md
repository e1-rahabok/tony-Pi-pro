# 3. Prepare your phone

**Goal:** your laptop can install apps on your phone and take screenshots of it.

Phone makers (Samsung, Honor, Pixel, Xiaomi) use different menu names. The idea is the same on all phones. The screenshots in this guide come from an Honor Magic V3 on MagicOS 11 (Honor's version of Android). The names below follow it.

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

Developer options are hidden phone settings for people who make apps.

1. Open **Settings, About phone**.
2. Tap **Build number** seven times. The phone says "You are now a developer".
3. Go back and open **Settings, System, Developer options**. On some phones it is directly under Settings.
4. Turn on **USB debugging**. This lets your laptop control the phone.
5. Honor, Xiaomi and Oppo also hide more switches. Examples are **Allow USB debugging while charging**, **Install via USB** and **USB debugging (Security settings)**. Turn on the ones you find.

## Step 2a. Connect with a cable

1. Use a **data** cable. Many cables can only charge. They fail and show no error.
2. Plug the phone into the laptop.
3. Swipe down from the top of the screen. Tap the USB message. Choose **File transfer** (not "Charging only").
4. The phone shows **Allow USB debugging?** Tick **Always allow** and tap **Allow**.
5. On the laptop, run this command. `adb` talks to your phone.

```bash
adb devices
```

You should see a line with a serial number (the phone's ID) and `device`. If it says `unauthorized`, accept the question on the phone. If the list is empty, see the box below.

> **If `adb devices` is empty on an Honor (this happened to us).** Sometimes Windows says the phone's "ADB Interface" is fine, but adb sees nothing. Try these, in this order:
>
> 1. Switch the USB mode away from "Charging only".
> 2. Turn USB debugging off and on again.
> 3. In Developer options, tap **Revoke USB debugging authorisations** (forget allowed computers). Then unplug the cable and plug it in again.
> 4. Run `adb kill-server`, then `adb devices`.
> 5. Use the wireless method below.

## Step 2b. Connect with no cable (wireless debugging)

Use this when the cable does not work well. It is also useful when the phone is on a stand. The phone and laptop must be on the same Wi-Fi.

1. In Developer options turn on **Wireless debugging**.
2. Tap **Pair device with pairing code**. The phone shows an address like `192.168.1.9:44429` and a six-digit code. The number after the colon is the port (a numbered entry point). **The pairing port is different from the port on the main Wireless debugging screen. Both change when you turn the switch off and on.**
3. On the laptop, run:

```bash
adb pair 192.168.1.9:44429        # type the six digits when asked
adb connect 192.168.1.9:36227      # the port shown on the MAIN Wireless debugging screen
adb devices
```

You only pair once for each laptop. The connect port changes every time you turn wireless debugging on.

## Step 3. Keep the screen on during testing

Testing is easier if the screen does not lock after 30 seconds. These commands change settings for a short time:

```bash
adb shell settings put system screen_off_timeout 1800000   # 30 minutes
adb shell settings put global stay_on_while_plugged_in 3   # stay awake while charging
```

Later, run these to put the settings back:

```bash
adb shell settings put system screen_off_timeout 60000
adb shell settings put global stay_on_while_plugged_in 0
```

(Honor's MagicOS has no "never sleep" option in its settings. That is why we use these commands.)

## Step 4. Taking screenshots from the laptop (and foldables)

```bash
adb exec-out screencap -p > shot.png
```

A **foldable** phone has two displays (screens). So the command needs the display's id (its number):

```bash
adb shell dumpsys SurfaceFlinger --display-id        # lists the ids
adb exec-out screencap -p -d <display id> > shot.png
```

If the saved file does not open, a warning line was written in front of the picture (PNG). Do this:

1. Open the file in a text editor.
2. Delete the first line.
3. Save the file.

To tap the screen from the laptop, use `adb shell input tap X Y`. Do not add the long display id. The default display is the correct one.

## Step 5. Local network permission (Android 17)

On Android 17, an app needs the **Local network** permission to talk to devices on your Wi-Fi, such as the robot. The app asks for it the first time.

Discovery means the app finds the robot by itself. If it finds nothing:

1. Open **Settings, Apps, TonyPi Pro Control, Permissions**.
2. Allow **Nearby devices** or **Local network**.

## You are done when

- `adb devices` lists your phone as `device`.
- You can take a screenshot of the phone from the laptop.

Next: [4. Know your robot](04-know-your-robot.md).
