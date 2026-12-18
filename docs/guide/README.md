# Build your own AI robot companion: the guide

This guide shows how one person built **E2**. That person had no Android or robotics background. E2 is a desk companion. It talks, sees and remembers.

E2 is made from three things:

- a Hiwonder **TonyPi Pro** humanoid robot (a robot shaped like a person)
- a Google Gemini account (Gemini is Google's AI service)
- an Android phone app

You do not need to know Android programming. You do not need Claude or any other AI coding tool. Every step is written out. Do you want an AI assistant to write some commands for you? [Chapter 12](12-using-claude-code.md) explains how.

![The whole system on one page](img/system-overview.svg)

## What you will end up with

- A robot that **gets up by itself** when you switch it on. It looks around and says something short and funny.
- You **talk to it** ("Hello Hiwonder, what do you see?"). It answers out loud, using what its camera sees.
- It **remembers** things you tell it. It can recognise faces that you allow it to learn.
- It has its **own Google account**. It saves the photos it takes to Google Photos.
- It protects itself. It does a **clean shutdown** (a safe power off) before the battery runs out. Its **sleep mode** turns the camera off.
- An **Android app** that is a live dashboard (a screen that shows information). It shows the camera, the battery, and what the robot heard and said. The robot works without the app.

![The Connect screen](img/connect-screen.png)

*The app's first screen, on a foldable phone (a phone that opens like a book). It shows when the robot was last detected on your Wi-Fi. It also shows how the last session ended.*

## The chapters

The first time, read the chapters in order. Each one ends with a "you are done when" check.

| # | Chapter | You will | Time |
|---|---|---|---|
| 0 | [The goal, and what we changed](00-goal-and-changes.md) | Learn why this is a "real robot". See every change we made to the robot and the app, with screenshots. **Read this first.** | 15 min |
| 1 | [The big picture](01-big-picture.md) | Understand every moving part, in plain words. Includes a glossary (word list) of every term used. | 20 min |
| 2 | [Prepare your computer](02-prepare-your-computer.md) | Install the tools on Windows (Mac and Linux notes included) | 1 h |
| 3 | [Prepare your phone](03-prepare-your-phone.md) | Turn on developer mode and connect the phone, by cable or Wi-Fi | 20 min |
| 4 | [Know your robot](04-know-your-robot.md) | Learn the robot's hardware, software, and the network ports (numbered entry points) the app uses | 30 min |
| 5 | [Build and install the app](05-build-the-app.md) | Build the app and put it on your phone | 30 min |
| 6 | [Try it without a robot](06-run-without-a-robot.md) | Use the fake robot to test everything safely | 15 min |
| 7 | [Put E2's brain on the robot](07-e2-on-the-robot.md) | Deploy (copy and install) E2's own program so he works with no phone | 1 h |
| 8 | [Gemini and Google Photos](08-gemini-and-photos.md) | Get the API key (a secret password for a cloud service), billing, and Photos upload | 1 h |
| 9 | [Make the app fit your phone](09-customise-for-your-phone.md) | Change the screen layout to fit a normal phone, tablet or different foldable | 30 min |
| 10 | [When things go wrong](10-troubleshooting.md) | Fix the problems we actually hit, with the cause of each | as needed |
| 11 | [Safety and what we have not verified](11-safety-and-limits.md) | Know the limits before you trust it | 10 min |
| 12 | [Optional: building with Claude Code](12-using-claude-code.md) | Let an AI assistant write commands for you | 15 min |
| 13 | [Wi-Fi at different places](13-venue-wifi.md) | Hotel, office and home with one robot | 10 min |

## What you need before you start

| Item | Why | Rough cost |
|---|---|---|
| Hiwonder **TonyPi Pro** (Raspberry Pi 5 version), charged | The robot | the robot itself |
| A Windows 10 or 11 laptop (Mac or Linux also work) | Builds the app and talks to the robot | you have one |
| An **Android phone** that allows USB debugging (lets a computer control the phone). The app as published needs **Android 17**. [Chapter 9](09-customise-for-your-phone.md) shows how to lower that for an older phone | Runs the app | you have one |
| Wi-Fi with internet that the phone, laptop and robot can all join | All three must be on the same network | you have one |
| A **Google account** for the robot and a **Gemini API key** with billing on | The robot's brain is in the cloud (Google's servers on the internet). The free level is too small for conversation. | a few dollars a month for light use |
| A USB cable (data, not charge-only) | First install on the phone | a few dollars |

The app in this repository (the project's folder of files) is made for Android 17. It was made on a **foldable Honor Magic V3**. Chapter 9 shows how to make it fit any other phone. Do not worry if your phone is different. That is what the chapter is for.

## How this repository is organised

```mermaid
flowchart LR
    A[README.md<br/>you are here] --> B[docs/guide<br/>this guide]
    A --> C[app/<br/>Android app]
    A --> D[core/<br/>app logic, no Android]
    A --> E[robot/tony/<br/>E2's program, Python]
    A --> F[tools/<br/>scripts: deploy, fake robot, probe]
    A --> G[docs/*.md<br/>design, interfaces, tests, issues]
```

Some files in `docs/` are outside `guide/`. They are the reference for how the robot and the app work. They have more detail than a beginner needs. Start with [docs/README.md](../README.md). It says what each file is for.

## What is tested

This guide describes what was actually run. Some things were built but not tested on the real robot. They are marked **not verified** (not checked). [Chapter 11](11-safety-and-limits.md) lists them all in one place.
