# Security: what is exposed, and what we did and did not check

This is a hobby project. We tried not to leak secrets. Nobody independent has reviewed it. **Read the code before you run it, and use the robot only on a network you trust.**

This page does not say the code is safe. We cannot prove there is no mistake or hidden fault in it, and we cannot promise that nobody can get in. It lists what is open, why, and what you can do about it.

## What is open

### The robot's ports have no password

| Port | What it is | Whose software |
|---|---|---|
| 9030 (TCP) | Control: movement, servos, power, modes | Factory (Hiwonder) |
| 8080 (TCP) | Camera video | Factory |
| 9027 (UDP) | Discovery: "who is a TonyPi?" | Factory |
| 9040 (TCP) | E2's status feed and commands | Ours |
| 22 (TCP) | SSH | Raspberry Pi OS |

Ports 9030, 8080, 9027 and 9040 accept anyone who can reach them. There is no login and no encryption: the traffic is plain HTTP and JSON. We did not add a password to the factory ports. We did not add one to ours. The owner accepted this for a home network.

**It is not safe on a hotel, office or conference network,** where other people share the Wi-Fi.

### What anyone on the same network can read

- The camera picture, live (`:8080`, `:9040/video`, `:9040/snapshot.jpg`).
- What E2 heard and said (`/status`, `/transcript`) and the saved chat of earlier runs (`/sessions/<id>/chat`).
- The names of the saved Wi-Fi networks. Passwords of saved networks are never sent back.
- Battery, CPU, Wi-Fi signal, which services run, and the Gemini counts.
- How he talks: the voice and the character text (`GET /settings`).

### What anyone on the same network can do

- Open E2's **Bluetooth pairing window** (`POST /bluetooth/pair`). For 2 minutes, a phone in range can pair with him, and a pairing gives it his network link. Outside that window nobody can pair. Whoever pairs can only share its own internet with him. A person on the network could also use `POST /bluetooth/forget` to remove the owner's phone.

- Send **shutdown or restart** (`POST /shutdown`, or the power commands on port 9030). Powering the robot off from a distance cannot be undone from here.
- Make it **move**: the factory action commands and servo commands work without a login. E2's own commands check the robot's state first (a tilt stops movement, a low battery refuses the dance), but the factory ones do not. Anyone could also send a repeat count of `0`, which the factory software treats as "loop for ever".
- **Change its Wi-Fi settings, and possibly take full control of it**, through a factory service on port 9026 (see [issues.md](issues.md), S1).
- **Stop** it, **make it dance** (`POST /dance`), **mute** it, **wake** it, or type to it (`POST /ask`) as if you had spoken.
- **Change the network.** They can add a Wi-Fi network, switch the robot to it, or forget one. A robot moved to somebody else's network is out of reach of you.
- Tell E2 the battery was **charged** or give a voltage. A false "charged" can let the pack run flat.
- **Delete the saved history** (`POST /history/clear`).
- **Change how he talks and behaves** (`POST /settings`), make him **listen** (`POST /listen`), or make him **get up** (`POST /getup`).
- **Ask him what he knows.** E2 gives Gemini the facts about the owner, the facts he remembers and notes from earlier chats, so a question to him can bring them out.

### What leaves the robot

- **Where he is.** Once an hour E2 asks `ipwho.is` which city his internet address belongs to, and tells Gemini. That service sees the address of your network and nothing else. `TONY_LOCATION=0` turns it off.
- **Google searches.** To answer, Gemini may search Google with words from your question.
- **While E2 waits, his microphone is open** for "Hey E2". A small model on the robot listens for those words only. Nothing is recorded or sent. The **"Hey E2"** switch in the app turns this off.
- **A picture is kept on the robot when he decides to get up** (at power-on or after a fall), in `tony_data/evidence/`, the newest 8. It is the picture the camera already makes, and it never leaves the robot.
- **Speech and camera pictures go to Google** (Gemini) over HTTPS, to be understood. During a conversation the microphone is streamed, with a picture every 2 seconds. A picture goes with every typed message.
- **What E2 knows goes with his questions to Google:** the lines in `owner.txt` (facts about the owner), the facts he has remembered, notes from earlier chats, and the date, time and city. Read Google's terms for the API you use.
- **Photos you ask for go to E2's own Google Photos account.** The sign-in token can only add pictures. It cannot read the library.
- We know of no other place our code sends data. We did not check what the factory software sends.

### Other ports the robot listens on

The robot's own list of open TCP ports is 22, 631, 5900, 7788, 8080, 9026, 9030 and 9040. Besides the ones above:

- **631** is the printing service (CUPS). A robot has no use for it.
- **5900** is a remote desktop (VNC). It asks for a login.
- **9026** is a factory service that sets the Wi-Fi, with no login and full system rights. This is the most serious open door we know ([issues.md](issues.md), S1).
- **7788** is factory software that controls several robots together, with no login (S2).

These three services stay **on**, by the owner's choice. The next section explains the risk.

The app's Health view lists the services that run on the robot (Services), so you can see what else is there. See also [issues.md](issues.md), M16.

## Three factory services, and why they matter

| Service | Port | What it is for |
|---|---|---|
| `remote` | 9026 | Lets the factory phone app give the robot a Wi-Fi name and password |
| `multi_control_server` | 7788 | Passes commands on, so that one person can control several robots together |
| `multi_control_client` | (connects out) | Receives those commands on each robot and runs them |

E2 and this app use none of them.

### Why they are a risk

Each one is a door into the robot. Three things make these doors serious.

1. **No login.** The service cannot tell you from a stranger. It does what any sender asks. Being on the same Wi-Fi is enough.
2. **Full system rights.** They run as `root`, the account that may do anything. If someone misuses a service that runs as an ordinary user, the damage stops at that user's files. If it runs as `root`, the whole robot is lost: its files, its keys, its camera and microphone.
3. **Input is trusted.** `remote` puts the text it receives into a file that another program later reads as program code. Text from outside must be treated only as data. If a program can read it as instructions, a sender may be able to run their own commands. This mistake is called **injection**, and it is one of the most common security faults in all software.

`multi_control_client` adds a fourth: it takes orders from whatever computer answers at one fixed local address. It does not check that the computer is the right one.

We found all this by reading the code. We did not try to attack the robot.

### Why turning them off helps

A service that is not running cannot be attacked. This is called **reducing the attack surface**: switch off what you do not use. It is the cheapest protection there is, because it needs no change to anyone's code and can be undone.

### Why they stay on

- The factory phone app may need them to set up Wi-Fi or to control a group.
- The factory software stays as it came, so that it behaves as Hiwonder's own guides say.
- The robot is used on a network that its owner trusts.

This choice is reasonable at home. It is **not** safe on a shared network, such as a school, a hotel or an event. There, use your own phone hotspot, or turn the services off:

```
sudo systemctl disable --now remote multi_control_server multi_control_client
sudo systemctl enable --now remote multi_control_server multi_control_client    # turns them on again
```

### How a safer design would look

A login or a shared secret; the lowest rights that still do the job, not `root`; input stored as data (for example JSON) and checked before use; and a service that runs only while you need it.

## Where the secrets are

None of these is in this repository. Your home Wi-Fi name is private too. Examples in the code and the guide use a made-up name, `Home_Wifi_Name`. The real name lives only in the robot's NetworkManager files.

| Secret | Where it is | Who can read it |
|---|---|---|
| Gemini key | `/etc/tonypi/gemini.env` on the robot | root. systemd loads it into E2's environment, so a program running as `pi` can read it from there |
| Saved Wi-Fi names and passwords, and hotspot passwords | NetworkManager's files, `/etc/NetworkManager/system-connections/` | root |
| Google Photos token | `google_token.json` in E2's data folder | the `pi` user (mode 600). It is copied over SSH by the deploy script, once |
| Facts about the owner | `owner.txt` in E2's data folder | the `pi` user |
| Chat history, last recording | `history.db`, `tony.db`, `last_listen.wav` in E2's data folder | the `pi` user. The history file holds conversations and is never committed |

On the robot, the `pi` user has `sudo` with no password (the factory default). **Anyone who can log in as `pi` owns the robot.**

## What stays out of the repository

This repository is public. Anything committed can be read by anyone, and git keeps it even after the file changes. These rules cover code, tests, documents, screenshots and commit messages.

| Keep out | Use instead | Why |
|---|---|---|
| Keys, tokens and passwords | Nothing. They stay on the robot (see above) | They give access |
| The names of your Wi-Fi networks and your phone's hotspot | `Home_Wifi_Name`, `Phone_Hotspot` | A network name can be looked up on public maps of Wi-Fi networks, and so can show where you live |
| Real IP addresses of the robot, phone, laptop or router | `192.168.1.x` | A private address is low risk alone. It still shows how your network is laid out, and a reader never needs it |
| MAC addresses and the robot's serial number | Made-up values | They identify one device |
| E2's Google address and your other accounts | Nothing | They invite phishing and sign-in attempts. The commit author line is the only place the owner's email appears |
| Photos from the robot's camera, recordings, chat history, names of people E2 met | The pretend robot's fake data | They show your home and the people in it |
| Folder names that hold your user name | `<you>` | They name you |
| Screenshots | Pictures from the pretend robot, or cover the private part | A text check cannot read a picture. Look at each one |

**How the rules are kept**

- `tools/check_private.sh` looks for home IP addresses, MAC addresses, other email addresses, key shapes and user folders. It also looks for your own private words, which you list in `.private-words`, one per line. That file is ignored by git, so those words never reach the repository.
- `bash tools/check_private.sh --install` makes git run the check on every commit on your computer. `bash tools/check_private.sh --all` checks every tracked file.
- The check reads text. It does not read pictures, and it cannot know a private word that is not in your list.

**What the rules do not undo.** Once a detail has been pushed, other people can copy it. A fork, a clone or a cached page keeps its copy, even if the history is later rewritten. GitHub may also keep old commits reachable by their number for a time. So treat a name or address that was ever pushed as known, and change a real secret instead of only hiding it.

## SSH and deploys

- The deploy script (`tools/deploy_tony.sh`) logs in as `pi` with a key, never a password.
- It copies the code to a new folder, checks that it compiles, and swaps it in with one step. The old copy stays.
- It writes to E2's own folder, installs one systemd unit file, and, only if you ask with a flag, turns off the factory Wi-Fi service. It does not touch the factory software or update the operating system.
- It makes E2's data folder readable by `pi` only.
- It needs `sudo` on the robot for the unit file.

## What we checked

- The code is open. You can read all of it.
- Before we pushed, we searched our own commits for keys, tokens and passwords, and for the history file. We found none.
- The robot's tests use fake keys and a fake network. No real secret is in a test.
- Every route the ports accept is listed in [robot-interfaces.md](robot-interfaces.md), so you can see what they allow.

This is not a security audit.

## What we did not do

- No independent review.
- No penetration test.
- No full check of the factory software. We read parts of it and listed what we found in [issues.md](issues.md). It is Hiwonder's. We changed it in small ways: new commands, kept as text in `robot-patches/`, and the factory chat's move to Gemini ([robot-gemini-setup.md](robot-gemini-setup.md)), which is kept only on the robot. We cannot say that code is free of holes.
- No test of the Raspberry Pi OS, of SSH settings, or of what an attacker on the same Wi-Fi could really reach.
- We did not test how the robot behaves under a flood of requests.
- We cannot prove that none of the software we use (Python packages, the app's libraries, Gemini's client) has a fault.

## What you should do

1. **Run the robot only on a network you trust, or one that only you use.** In a public place, use your own phone's hotspot, or a small travel router of your own.
2. **Never forward the robot's ports to the internet.**
3. **Change the factory passwords.** Change the `pi` password. Use an SSH key and turn off password login if you can.
4. **Never put a key, a token or a Wi-Fi password into the repository.** The `.gitignore` covers the usual file names, but it is only a net.
5. **Read the code and the deploy script before you run them.** This is good practice for anyone's code, including ours.
6. Remember the camera and the microphone are in the room. Tell people nearby. Do not use the robot where recording is not allowed.
7. **Report a problem** on the project's issue page: <https://github.com/e1-rahabok/tony-Pi-pro/issues>. Please do not post a working exploit or a real secret there. Say what you found and how to reproduce it in general terms.

## Ideas we have not built

- A shared secret for E2's port 9040 (a header the app sends).
- Putting the history in an encrypted file.
- A way to turn the factory ports off when the robot is on a network you do not own.
