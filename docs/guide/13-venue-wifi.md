# 13. Wi-Fi at different places

A robot like this travels. It lives at home, goes to an office and goes to a hotel. Each place has its own Wi-Fi. This chapter explains how E2 handles that.

**Status:** these parts run on the real robot: the saved networks, the order, the watchdog's reporting and the seeking. The **watchdog** is a part of E2 that keeps checking the Wi-Fi. **Seeking** means looking for a saved network and joining it. We dropped the home network on purpose, and E2 joined it again in about 14 seconds. He also joined again by himself after a real drop, where the mesh router pushed him off. (A mesh router is a set of boxes that share one network.) The repair and the phone-hotspot join are tested on a laptop with a pretend `nmcli` (the Linux command for network settings). They have not run on a real failure. See [what is not tested yet](#what-is-not-tested-yet).

## The problem we found

The robot's factory software has a service (a background program) called `wifi.service`. At **every boot** (start-up) it does this:

1. It deletes **all** saved Wi-Fi networks.
2. It joins the one network written in its own config (settings) file.

So the robot can only remember one network. A second network is gone at the next power-on. On a mesh router, the forced re-join can also fail. The robot can then stay **joined, with no address given**. The full story is in [the Wi-Fi investigation](../wifi-investigation.md).

## The five steps

When Wi-Fi fails, the useful question is **which step** failed. E2 and the app check these five steps in order. A **router** is the box that runs a network. An **IPv4 address** is a device's number on the network.

```mermaid
flowchart LR
    A[1. Seen<br/>the network is in the scan] --> B[2. Joined<br/>the radio is linked]
    B --> C[3. Address given<br/>an IPv4 address]
    C --> D[4. Gateway reached<br/>the router answers]
    D --> E[5. Internet reached<br/>a public server answers]
```

The app's Wi-Fi screen shows each step with a tick, a cross or a dot (not checked yet). One line names the first step that failed. The same words are in the [glossary](../glossary.md).

## The order of networks

Each saved network has a **kind**. When more than one network is in range, the kind sets which one the robot prefers. A **hotspot** is Wi-Fi shared by a phone.

| Kind | Priority | Use it for |
|---|---|---|
| Home | 100 | Your home Wi-Fi |
| Phone hotspot | 50 | The hotspot of the phone that has the app |
| Other | 10 | A hotel, an office, any other place |

In this guide and in the test robot, `Home_Wifi_Name` stands for your own home network. The real names and passwords are not in this repository (the project's code folder). They are stored on the robot, in the files of NetworkManager (the Linux program that manages networks). Only the root (administrator) user can read them.

In the app, each saved network has a chip (a small label) that shows its kind. Tap the chip to change it. When you add a network, the app asks for its kind.

## What E2 does when the link breaks

E2 never makes a network of his own. He only joins networks that you saved. The phone hotspot is the way in at any new place.

```mermaid
flowchart TD
    A[A step fails] --> B[E2 names the failed step once in the log and the app]
    B --> C{Which step?}
    C -- Seen or Joined --> D[Every 10 s: scan and join the best saved network in range. No limit]
    C -- Address given or Gateway reached --> E{Still failing<br/>after 40 s?}
    E -- yes --> F[Join again: at most once a minute, 3 times in 10 minutes]
    C -- Internet reached --> I{Still failing<br/>after 30 s?}
    I -- yes --> J[Try another saved network in range. Go back if it has no internet]
    D --> G{Still no link after 60 s,<br/>and no cable?}
    J --> G
    G -- yes --> H[E2 asks for your phone hotspot,<br/>again every 3 minutes]
```

- **Not joined:** every 10 seconds E2 asks for a new scan (a search for networks). If a saved network is in range, he joins the best one (home before phone hotspot before other). When you switch your phone hotspot on, he joins it within about 10 seconds. There is no limit on the tries.
- **A network without internet:** for example, your router is on but its internet line is down. After 30 seconds E2 tries another saved network in range, such as your phone hotspot. After 60 seconds with no address or router he does the same. He stays on a network that reaches the internet. Otherwise he goes back.
- **Going back home:** E2 stays on the hotspot until you switch it off or restart him.
- **A network cable is plugged in:** E2 does not try another network for these failures, and does not speak the hotspot reminder.
- **No address:** a missing IPv4 address counts as a failed join (`ipv4.may-fail no`, 20-second limit).
- **Weak access point:** inside one network he does move. At -70 dBm or weaker, if another access point of that network is at least 10 dB stronger, he joins it. He does this only while idle and not presenting, at most once in 5 minutes. Right after he joins an access point (for example at power-on), he does not wait: if it is weak twice in a row and a much stronger one is in range, he moves at once, so his first hello goes over a good link. (An access point is one box that sends the Wi-Fi signal.)
- **Retry forever:** every saved network is set to retry without limit (`connection.autoconnect-retries 0`). Without this setting, NetworkManager stops after 4 failed tries.

Four rules keep the robot reachable:

1. **We only add networks.** We never delete the one in use, and never delete the last saved one.
2. **Switching has a way back.** If the new network does not work in about 45 seconds, E2 goes back to the old one.
3. **The password is never shown or logged** (written in the log, the program's list of messages). It goes straight to NetworkManager. NetworkManager keeps it in a file only the root user can read. The app does not store it either.
4. **A short drop is not announced.** E2 waits 60 seconds before he asks for the hotspot.

## Step 1: turn off the factory service (once)

This step lets the robot keep many networks. It is **opt-in** (it happens only if you ask). The deploy script copies E2's program to the robot. Run it with one more option:

```bash
bash tools/deploy_tony.sh --host pi@<robot-ip> --disable-vendor-wifi
```

The script turns the service off **only if** the robot already has a saved Wi-Fi network. If it has none, the script does nothing and says so. This is because a robot with no saved network could come back with no Wi-Fi at all.

To undo it: `ssh pi@<robot-ip> sudo systemctl enable wifi.service`

## Set the Wi-Fi country

Each country has its own radio rules for Wi-Fi. Set the robot to the country where you use it. Use the two-letter country code (here `SG` for Singapore):

```bash
ssh pi@<robot-ip> sudo raspi-config nonint do_wifi_country SG
```

It takes full effect at the next start.

## Step 2: add networks (in the app)

Do this **before** you travel, while the robot is on your home Wi-Fi.

1. Open the app and open control to E2.
2. Tap **Wi-Fi** in the header (the top bar).
3. Under **Nearby networks**, tap a network. A network may not be listed, for example a hotel network that you cannot see at home. Then ask the venue (the place) for its name and password.
4. Type the password and choose the kind. Tap **Save**. The robot saves it but stays on the old network.
5. At the venue, tap **Use** next to it. E2 may disappear from the app for up to 30 seconds. He comes back on the new network.

A **phone hotspot** is the simplest venue network. The robot uses your phone's mobile data.

1. Turn on the hotspot on your phone.
2. Save its name and password once, with the kind **Phone hotspot**.
3. On the phone, set the hotspot to stay on with no timeout. Choose WPA2 security, and the 2.4 GHz band, if the phone offers these choices. E2 has not seen a hotspot on 5 GHz that other devices could see, so this is a limit of the robot.

The robot then joins it anywhere when no home network is in range.

## Step 3: at a new place

1. Switch your phone hotspot on. Keep it on, with no timeout.
2. Switch the robot on. He scans every 10 seconds and joins the hotspot by himself. If he finds no saved network for 60 seconds and no cable is plugged in, he says: "I am awake, but I cannot reach the network. Please switch on your phone hotspot." If he has a network but no internet, he says: "I am awake, but I cannot reach the internet. Please bring me closer to the Wi-Fi, or switch on your phone hotspot." If he is on your phone hotspot but it gives no internet, he says: "I joined your phone hotspot, but it gives me no internet. Please check mobile data and data roaming on your phone." He says it again every 3 minutes (only once while presenting). He saves these sentences while he has internet. With none saved yet, he gives two sad beeps.
3. Open the app on the same phone. It finds him on the hotspot network, usually about 30 seconds after you switch him on (he needs that long to start). If it does not, tap **Enter address** and type the address the phone shows for him.
4. To use the venue's own Wi-Fi instead, open **Wi-Fi**, add it, and tap **Use**.

If he does not join the hotspot:

1. Check that the phone itself has internet. Abroad, **data roaming** must be on.
2. Check that the hotspot has the same name and password as when you saved it, uses WPA2, and is on 2.4 GHz.
3. Switch on **Bluetooth tethering** if you paired the phone before (Step 4 below).
4. Give the hotspot the **same name and password as your home Wi-Fi**. E2 already knows that network, so he should join the phone as if it were home. This has not been tested on the robot. Change the hotspot back before you go home.
5. Plug in a network cable. That is the last way back in.

## Step 4: no Wi-Fi at all (Bluetooth from your phone)

Some places have no Wi-Fi you can use, and your phone's hotspot may be off or out of reach. E2 can also take the internet from your phone over **Bluetooth**. Your phone shares its mobile data this way with **Bluetooth tethering**. You pair the phone once, at home:

1. Open the app, then **Wi-Fi**. Find the **Bluetooth** card and tap **Pair my phone**. E2 now accepts a pairing for 2 minutes.
2. On the phone, open **Settings**, then **Bluetooth**, and tap **E2** in the list of nearby devices. Accept the pairing on the phone.
3. The card now shows the phone's name. The pairing is saved on the robot.

To use it away from home, switch on **Bluetooth tethering** on the phone (in the hotspot settings). E2 uses it only when no saved Wi-Fi network works and no cable is plugged in. He tries after one minute, and again every 90 seconds. Wi-Fi and the phone hotspot always come first. When a Wi-Fi network works again, he closes the Bluetooth link. **Connect now** on the card tries it at once.

The app finds him on the phone's own network, as it does with the hotspot. A Bluetooth link is slower than Wi-Fi. Talking and the camera picture work, but may lag.

## What does not work

- **Hotel Wi-Fi with a web login page.** Some networks show a page that asks for a room number or a click. This is called a captive portal. The robot cannot open a web page, so the app has no screen for it. Use a phone hotspot. Or use a small travel router that you log in to once.
- **Company Wi-Fi with its own certificate or login (WPA-Enterprise).** The app only takes a network name and a password.
- **No internet.** Without a working network, E2 still stands and moves, but he cannot talk. Gemini (Google's AI) needs internet.
- **The ports have no password.** A port is a numbered door for network messages. On a public network, anyone could try to control the robot. Use your phone hotspot at venues if you can.
- **Wi-Fi 6 and 7 names.** The robot's Wi-Fi chip is Wi-Fi 5. Save the plain 2.4 or 5 GHz name of your home network, not a Wi-Fi 7 name.

## What is not tested yet

- Bluetooth tethering: how smooth the camera picture is over the Bluetooth link. The pairing, the join, the app finding E2 and the app's status and chat calls all work in a test with no cable and no Wi-Fi.

- The seeking has run on the real robot for the home network only. The repair (joined, but no address) has not run on a real failure. Both are also tested against a pretend `nmcli` on a laptop (the Wi-Fi tests in `robot/tests/test_tony.py`).
- E2 does not leave a working network for a better network. If you bring him home while your phone hotspot is still on, he stays on the hotspot and uses your mobile data. Switch the hotspot off at home.
- Joining a phone hotspot has not been tested on the robot.
- We did one reboot (restart) with `wifi.service` turned off. The robot came back on its home Wi-Fi by itself. One boot proves little, because the old failures came and went. Keep a network cable ready as a way back in when you test.
