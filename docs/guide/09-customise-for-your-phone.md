# 9. Make the app fit your phone

**Goal:** the app installs and looks good on **your** phone, even if it is not a foldable Honor.

We built and tested the app on an **Honor Magic V3** (foldable, Android 17). Most of the app is not specific to that phone. Only a few small things are. This chapter lists them.

## What is specific to the Honor, and what is not

| Part | Specific to our phone? | What to do |
|---|---|---|
| Minimum Android version (`minSdk = 37`) | Yes, set high | Lower it for an older phone (below). |
| "Built for Honor Magic foldables" text | Yes | Change the text (below). |
| The two-column layout for wide screens | No | It switches by screen **width**, not by phone model. |
| Screen layout for a narrow phone | No | It works, but we did not test it on many phones. |
| The robot photo backdrop | No | Replace it with your own (below). |
| Colours and fonts | No | Change `Theme.kt`. |
| Local network permission | Android 17 only | Older Android does not ask. |

## 1. Lower the Android version

Open `app/build.gradle.kts`. Find:

```kotlin
minSdk = 37
targetSdk = 37
```

`minSdk` is the oldest Android the app accepts. `37` means Android 17. Change `minSdk` to your phone's level. Some common levels:

| Android | API level (`minSdk`) |
|---|---|
| 12 | 31 |
| 13 | 33 |
| 14 | 34 |
| 15 | 35 |
| 16 | 36 |
| 17 | 37 |

Find your phone's level: **Settings, About phone, Android version**, or run `adb shell getprop ro.build.version.sdk`.

Then rebuild ([chapter 5](05-build-the-app.md)). If the build complains about something that is missing on the older system, the message names it. Most of the code uses only common parts. The one new thing is the **local network permission** (`ACCESS_LOCAL_NETWORK`). On older Android that permission name does not exist and is ignored. If a build error appears, remove that line from `app/src/main/AndroidManifest.xml` and the permission request in `MainActivity.kt`.

## 2. How the layout chooses

The app does not look at the phone's name. It looks at the **width of its window**:

```kotlin
val wide = maxWidth >= 600.dp
```

| Window width | Layout |
|---|---|
| 600 dp or more | **Wide**: two columns. Camera and health on the left, chat on the right. On the Connect screen the robot is on the left and the panels on the right. |
| Less than 600 dp | **Narrow**: one column, stacked. |

`dp` is Android's size unit that stays the same across screens. A normal phone held upright is about 360 to 430 dp wide. A tablet or an unfolded foldable is 600 dp or more.

This one rule makes the app work on:

- a normal phone (narrow),
- a phone turned sideways (often wide),
- a tablet (wide),
- a foldable folded (narrow) and unfolded (wide),
- split-screen windows (narrow or wide, depending on size).

To change the point where it switches, edit the `600.dp` in `ConnectScreen.kt` and `MainScreen.kt`.

![Wide layout](img/dashboard.png)

## 3. Test other sizes without another phone

Use the Android Studio emulator, or change your phone's screen size for a while:

```bash
adb shell wm size 1080x2400      # a tall narrow phone
adb shell wm density 420
# ...look at the app...
adb shell wm size reset          # always put it back
adb shell wm density reset
```

Always run the two `reset` commands when you finish.

## 4. Change the text about the phone

Search for the footer text:

```bash
grep -rn "Honor Magic" app/src
```

Edit that line in `ConnectScreen.kt` to say what you like, or delete it.

## 5. Use your own robot photo

The Connect screen draws a photo of the robot as the full-screen background. It is `app/src/main/res/drawable-nodpi/robot_photo.jpg`.

How it works: the picture is drawn with a "screen" blend. Black parts vanish into the dark gradient, and light parts glow. So the **picture needs a pure black background**.

To make your own:

1. Take a photo of your robot against a black cloth or a dark wall, in good light.
2. Make the background pure black. (Any photo editor works. Raise the "blacks" or "levels" until the background is `#000000`.)
3. Make it about 750 by 1350 pixels (portrait), saved as JPEG, under 300 KB.
4. Replace `robot_photo.jpg`. Keep the same name.
5. Rebuild and install.

If a pale rectangle shows around the robot, the background is not black enough.

You can change where the picture sits in `RobotBackdrop.kt` (the `cx` value moves it left or right, and `h` is its height as a share of the screen).

## 6. Change colours

Open `app/src/main/kotlin/com/e1rahabok/tonypipro/ui/Theme.kt`. The palette is a short list of named colours (`Cyan`, `Violet`, `Mint`, `Amber`, `Coral` and so on). Change a value and rebuild. Use the same names everywhere, so one change recolours the whole app.

## 7. Change the app's name and package

In `app/build.gradle.kts` change `applicationId`. In `app/src/main/AndroidManifest.xml` change `android:label`. If you rename the package folders too, change every `package` line in the Kotlin files. For a personal app you can leave the package name alone.

## 8. Fold and rotation rules (for foldables)

If your phone folds, these rules in the app keep it smooth:

- The manifest does not lock the orientation, and the activity is resizable.
- The activity handles screen changes itself (`configChanges`), so folding does not restart it.
- The connection and the video live in a part of the app that survives a screen change.
- Stopping the robot is tied to **screen lock and leaving the app**, not to one display turning off. When you fold the phone, the inner display turns off while the outer one turns on. That must not stop anything.

Keep these if you change the code.

## You are done when

- The app installs on your phone.
- The layout looks right in portrait and landscape.
- (Optional) it shows your own robot photo.

Next: [10. When things go wrong](10-troubleshooting.md).
