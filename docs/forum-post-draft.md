# Draft post for the Hiwonder forum (not posted yet)

Status: **not posted.** The owner will copy it from here in a few days, after reading it once more.

Where: forum.hiwonder.com, category **Technical Support**. Use the "Create a new topic" button. The forum asks for the product name, the version and a description of the problem. All three are in the text below.

Before you post, check these:
- The owner's own forum login is used. Nothing here needs an address, a serial number, an email or a key, and none is included. Keep it that way.
- Re-read the five findings. Remove any that are no longer true.
- Hiwonder shares source code and images by private message. Reply in the thread and wait for staff to write to you.

## Title

TonyPi Pro (Raspberry Pi 5): request for factory source code and recovery image, plus notes from building an AI companion

## Body

Product: Hiwonder TonyPi Pro, Raspberry Pi 5 version, with the WonderEcho Pro voice module
Software version: V2.0 (2026-5-30), MACHINE_TYPE=TonyPiPro

**What I am doing**

I turned my TonyPi Pro into a standalone AI companion. It gets up by itself at power-on, looks around, does a short dance and talks with Google Gemini. It needs no phone. I also wrote an Android dashboard app. It is open source, with a step-by-step guide for beginners: https://github.com/e1-rahabok/tony-Pi-pro (the guide is in docs/guide).

**My request**

Please send me the factory source code (RPCServer.py and the related files) and a factory recovery image for the TonyPi Pro (Raspberry Pi 5), by private message, as I saw staff do in other threads. I want a backup of the robot, and I want to understand the functions below. I will not publish your source code.

**Things I found, in case they help others. Please correct me if I am wrong.**

1. GetBattery: the number from the controller board did not follow the real battery. It read about the same "12.6 V" when the pack was full and when it was almost empty (the display on the robot showed 10.4 V). Is there a correct way to read the battery level?
2. GetRunningFunc always returns [True, [0]], even when a mode is loaded.
3. Shutdown is slow. joystick.service ignores SIGTERM, so systemd waits 90 seconds for it. tonypi.service did the same. A short TimeoutStopSec fixes it. I disabled joystick.service because I do not use it.
4. WonderEcho Pro: the only wake word I could use is "Hello Hiwonder". I found no way to add a second one on the factory English firmware. Is there one?
5. The robot has no clock chip. After a long power-off, the network changes the time by hours, so software that uses the wall clock for timers can break. Use a monotonic clock.
6. RunAction ignores a new action while the last one is still running. It does not queue it and it does not return an error. If you chain actions, wait for the full time of each action file.

Thank you.
