# 12. Optional: building with Claude Code

**You do not need this chapter.** You can do every step in the other chapters with only a keyboard. This chapter is for readers who want an AI assistant to type some commands and code for them.

## What Claude Code is

**Claude Code** is a program from Anthropic (an AI company). It runs in a terminal (a window where you type commands). It also runs in a code editor such as VS Code.

1. You write a request in plain words.
2. It reads your project files, runs commands and changes code.
3. It tells you what it did.

It asks your permission before it does risky things.

It makes mistakes. It can say that something worked when it did not. You are still responsible. This chapter shows how we used it, and which habits kept the project safe.

## How this project was built with it

We wrote the robot program, the app and these documents with Claude Code on a Windows laptop. This took many sessions (separate work times). The robot's owner did not write Android code. The owner decided **what** should happen, tried it on the real robot, and said what was wrong.

```mermaid
flowchart LR
    A[You say what<br/>you want, in plain words] --> B[Claude Code reads the files,<br/>writes code, runs tests]
    B --> C[Builds and installs<br/>the app, deploys to the robot]
    C --> D[You try it<br/>and report what happened]
    D --> A
```

## Set it up

1. Install Claude Code. Follow Anthropic's instructions (search for "Claude Code" on Anthropic's website). You need an Anthropic account or an API key (a secret code for using the service).
2. Open a terminal in the repository folder (the project folder): `cd tony-Pi-pro`. Then run `claude`.
3. It reads `CLAUDE.md` in the repository by itself. That file holds the project's rules that always apply.

## Write the rules once, in CLAUDE.md

`CLAUDE.md` is a plain text file. Claude Code reads it at the start of every session. Write in it the things you do not want to say again and again. Ours says, for example:

- **Safety first.** The project controls a physical robot. Never loop an action forever. Ask before anything that moves the robot. Test new moves with the robot on its stand.
- **Never put secrets in the repository.** No keys, tokens or passwords.
- **Commit directly to `main`.** A commit is a saved set of changes. `main` is the main line of the project. One person uses this project.
- **Ask open questions as a short list** in the chat, each with a suggested default, so the answer is one word.
- **Say what you chose** at the end of each piece of work, so you can change it.

With good rules, you do not have to repeat yourself. Good rules also help stop unsafe actions.

## Habits that worked

| Habit | Why |
|---|---|
| **Read before building.** Start each session by asking it to read `CLAUDE.md` and `docs/design.md`. | It has no memory of earlier sessions unless the files tell it. |
| **Keep decisions in a file** (`docs/design.md`, and the rules in `CLAUDE.md`). | The files are the memory. |
| **Ask it to test.** "Run the tests." "Run the app against the fake robot." | Claims need proof. |
| **Check on the real thing.** Look at the phone screen. Look at the robot's log (its record of events). | We found several wrong claims this way (a "goodbye that was not spoken", a battery that read 0 %). |
| **Ask what it has not checked.** | A good summary lists what was **not** tested. |
| **Do not paste passwords or keys into the chat.** Keep them in files on the robot. Use a sign-in that gives a token (a digital pass) that you can cancel. | The chat is not a safe place for secrets. |
| **Give permission in small steps.** Let it read freely. Approve each file change, install and robot command until you trust that kind of step. | You keep control. |
| **Commit often.** Small commits with clear messages. | You can go back. |

## Example requests

You can copy these. Change the words in angle brackets (`< >`).

```text
Read CLAUDE.md and docs/guide/README.md. Then tell me, in simple words, what
state the project is in and what is not yet verified.
```

```text
The Connect screen should show when the robot was last detected. Build it,
run the core tests, install it on my phone (adb devices shows it), and show
me a screenshot. Do not touch the robot.
```

```text
Deploy E2 to the robot at <ip>, then restart the service and show me the log.
The robot is on a flat surface and I am watching it.
```

```text
The robot says <what you saw>. Look at the last 60 lines of the log and tell me
the most likely cause. Do not change anything yet.
```

## Cautions

- **It does what you allow.** Do not approve a command that you do not understand. Ask it to explain.
- **It can sound sure and still be wrong.** Ask for proof: a test result, a log line, a screenshot.
- **Do not give it accounts that it does not need.** Our robot has its own Google account. So a mistake cannot touch your personal account.
- **Never let it shut down or restart a robot you are not watching.**
- **Other assistants work too.** Nothing in the repository needs Claude. The scripts (small programs), the app and the robot program are normal code.

## You are done when

- You know whether you want to use it.
- If yes, `claude` starts in the repository and reads `CLAUDE.md`.

Back to the [guide index](README.md).
