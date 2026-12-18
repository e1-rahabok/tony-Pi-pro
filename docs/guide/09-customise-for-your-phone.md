# 9. Make the app fit your phone

**Goal:** the app installs and looks good on **your** phone, even if it is not a foldable Honor.

We built and tested the app on an **Honor Magic V3** (foldable, Android 17). A foldable is a phone that folds open. Most of the app also works on other phones. Only a few small things are made for this phone. This chapter lists them.

## What is specific to the Honor, and what is not

| Part | Specific to our phone? | What to do |
|---|---|---|
| Minimum Android version (`minSdk = 37`) | Yes, set high | Lower it for an older phone (below). |
| "Built for Honor Magic foldables" text | Yes | Change the text (below). |
| The two-column layout for wide screens | No | It changes with the screen **width**, not the phone model. |
| Screen layout for a narrow phone | No | It works, but we did not test it on many phones. |
| The robot photo backdrop (background picture) | No | Replace it with your own (below). |
| Colours and fonts | No | Change `Theme.kt`. |
| Local network permission | Android 17 only | Older Android does not ask. |

## 1. Lower the Android version

1. Open `app/build.gradle.kts`.
2. Find:

```kotlin
minSdk = 37
targetSdk = 37
```

`minSdk` is the oldest Android that the app accepts. `37` means Android 17.

3. Change `minSdk` to your phone's **API level** (Android's version number for programmers). Some common levels:

| Android | API level (`minSdk`) |
|---|---|
| 12 | 31 |
| 13 | 33 |
| 14 | 34 |
| 15 | 35 |
| 16 | 36 |
| 17 | 37 |

To find your phone's level, open **Settings, About phone, Android version**. Or run `adb shell getprop ro.build.version.sdk`. (`adb` is a tool that controls your phone from the computer.)

4. Build the app again ([chapter 5](05-build-the-app.md)).

The build may say that something is missing on the older system. The message names it. Most of the code uses only common parts. The one new thing is the **local network permission** (`ACCESS_LOCAL_NETWORK`). Older Android does not have that permission name, and ignores it. If a build error appears, remove that line from `app/src/main/AndroidManifest.xml`. Also remove the permission request in `MainActivity.kt`.

## 2. How the layout chooses

The layout is how things are placed on the screen. The app does not look at the phone's name. It looks at the **width of its window**:

```kotlin
val wide = maxWidth >= 600.dp
```

| Window width | Layout |
|---|---|
| 600 dp or more | **Wide**: two columns. Camera and health on the left, chat on the right. On the Connect screen the robot is on the left and the panels on the right. |
| Less than 600 dp | **Narrow**: one column, one part above another. |

`dp` is Android's size unit. It stays the same across screens. A normal phone held upright is about 360 to 430 dp wide. A tablet or an unfolded foldable is 600 dp or more.

This one rule makes the app work on:

- a normal phone (narrow),
- a phone turned sideways (often wide),
- a tablet (wide),
- a foldable folded (narrow) and unfolded (wide),
- split-screen windows (narrow or wide, depending on size).

To change the width where the layout switches, edit the `600.dp` in `ConnectScreen.kt` and `MainScreen.kt`.

![Wide layout](img/dashboard.png)

## 3. Test other sizes without another phone

Use the Android Studio emulator (a pretend phone on your computer). Or change your phone's screen size for a while:

```bash
adb shell wm size 1080x2400      # a tall narrow phone
adb shell wm density 420
# ...look at the app...
adb shell wm size reset          # always put it back
adb shell wm density reset
```

Always run the two `reset` commands when you finish.

## 4. Change the text about the phone

1. Search for the footer text (the small text at the bottom):

```bash
grep -rn "Honor Magic" app/src
```

2. Edit that line in `ConnectScreen.kt` to say what you like, or delete it.

## 5. Use your own robot photo

The Connect screen shows a photo of the robot as the full-screen background. The file is `app/src/main/res/drawable-nodpi/robot_photo.jpg`.

The app draws the picture with a "screen" blend (a way of mixing two pictures). Black parts disappear into the dark background. Light parts glow. So the **picture needs a pure black background**.

To make your own:

1. Take a photo of your robot against a black cloth or a dark wall, in good light.
2. Make the background pure black. Any photo editor works. Raise the "blacks" or "levels" until the background is `#000000`.
3. Make it about 750 by 1350 pixels (portrait, which means tall). Save it as JPEG, under 300 KB.
4. Replace `robot_photo.jpg`. Keep the same name.
5. Build the app again and install it.

If a pale rectangle shows around the robot, the background is not black enough.

You can change where the picture sits in `RobotBackdrop.kt`. The `cx` value moves it left or right. The `h` value is its height as a share of the screen.

## 6. Change colours

1. Open `app/src/main/kotlin/com/e1rahabok/tonypipro/ui/Theme.kt`.
2. Find the palette. It is a short list of named colours (`Cyan`, `Violet`, `Mint`, `Amber`, `Coral` and so on).
3. Change a value and build again.

The app uses the same names everywhere. So one change updates the colour in the whole app.

## 7. Change the app's name and package

A **package** name is the app's ID inside Android.

1. In `app/build.gradle.kts` change `applicationId`.
2. In `app/src/main/AndroidManifest.xml` change `android:label`.

If you rename the package folders too, change every `package` line in the Kotlin files. For a personal app you can leave the package name alone.

## 8. Fold and rotation rules (for foldables)

If your phone folds, these rules in the app keep it smooth:

- The manifest (the app's settings file) does not lock the orientation (tall or sideways). The screen can change size.
- The app handles screen changes itself (`configChanges`), so folding does not restart it.
- The link to the robot and the video are kept when the screen changes.
- The app stops the robot when the **screen locks or you leave the app**. It does not stop it just because one display turns off. When you fold the phone, the inner display turns off and the outer one turns on. That must not stop anything.

Keep these rules if you change the code.

## You are done when

- The app installs on your phone.
- The layout looks right in portrait (tall) and landscape (sideways).
- (Optional) it shows your own robot photo.

Next: [10. When things go wrong](10-troubleshooting.md).
