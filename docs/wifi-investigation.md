# Why the robot was missing from the Wi-Fi: findings, lessons and recommendations

Written in simple English on purpose. The words follow our [glossary](glossary.md). Names of networks, addresses and passwords are left out because this repository is public.

## Ending up on a far access point

Read from the router's log and the robot's journal.

- The robot associated with the nearest access point with a good signal.
- Half a second later the router sent an 802.11v message, "disassociation imminent", with a list of preferred access points. The robot had no address yet.
- For the next 20 seconds it got no address, and every scan was refused (`brcmf_cfg80211_scan: Scanning suppressed`). NetworkManager's address time limit then disconnected it.
- Four joins to the same access point then failed. It joined a weak one and stayed there for 8 minutes, until the router sent the same message again.

**Likely, not proven:** the message arriving before the address broke the join. In four earlier joins it came after the address, with no trouble.

**Two traps when reading the log:** `status_code=16` does not show that the access point refused the robot, because this driver reports 16 for every failed connect. And a longer address time limit is unlikely to help, because the router's offer was sent within a second.

**What E2 does about it:** when joined at -70 dBm or weaker, with another access point of the same network at least 10 dB stronger, he joins that one (only while idle, at most once in 5 minutes). In the first 2 minutes after joining a unit he does this at once, from -68 dBm, in any state except a talk. It shortens the time on a weak access point. It does not stop the failed join. If it happens again, the next step is a test with steering switched off on the router.

## 1. What happened

After a normal power-on, the robot stood up, danced and spoke. But it did **not** appear on the home Wi-Fi. The phone app, the factory app and our laptop could not find it. A network cable fixed it at once, so the robot itself was healthy. Only its Wi-Fi was wrong.

## 2. What we found (checked in the logs and in the factory code)

The home network is a mesh of four routers (TP-Link HB710). Each router is a "node". The robot can see two of them from where it stands.

**Timeline of the failed boot** (the robot has no clock chip, so the times in its log are wrong until the network sets them. The real gap in the table is about 16 minutes, not the 91 minutes the log seems to show.)

| Step | What the logs show |
|---|---|
| 1 | NetworkManager (the Linux Wi-Fi manager) joins the home network on the main router node. It gets an address in under a second. |
| 2 | Four seconds later the factory `wifi.service` forces a **new** connection. Its code does this on purpose at every boot. The working link is cut by the robot itself. |
| 3 | The main node now **rejects** the robot's re-join twice (status code 16, "authentication timeout"). |
| 4 | The robot joins a **different node**. The link and the security keys are fine. |
| 5 | The robot asks for an IPv4 address on that node and **never gets one**. It has only an IPv6 address. |
| 6 | The factory service logs "Connected", because it checks only the network **name**, not whether the robot has an address. |
| 7 | NetworkManager also counts the link as up (IPv6 is enough for it). So nothing tries again. |
| 8 | About 16 minutes later the second node drops the robot ("too many frames not acknowledged"). It re-joins the main node and gets an address in 3 seconds. |

**What the factory service does** (read from its code, not copied here): in client mode it deletes the active Wi-Fi profile and **every** saved network, forces a new connection with `nmcli device wifi connect`, tries up to 4 times, waits up to 15 seconds, and checks only that the network name is active. If that fails, it turns the robot into its own hotspot.

**Controlled test on the robot** (cable plugged in as a safety net, node lock removed afterwards and checked):

| Node | Tries | Result |
|---|---|---|
| Main router, 2.4 GHz, strong signal (78 to 100 %) | 5 of 5 | Address in 4 to 10 seconds. Gateway reachable. |
| Second node, 2.4 GHz, weak signal (about 45 %) | 2 | One address after **73 seconds**. One time **joined with no IPv4 at all**. This copies the failure. |
| Main router, 5 GHz | 2 | Failed in about 50 seconds. The node answered with "authentication timeout". |
| Second node, 5 GHz | 2 | Failed in about 50 seconds. |
| No lock (the robot chooses) | 3 of 3 | Main node, address in about 4 seconds. |

## 3. Root cause, in one paragraph

**Two things go wrong together.** First, the factory service cuts a working Wi-Fi link at every boot and forces a fresh join. A mesh router often refuses a quick re-join, so the robot ends up on another node or band. Second, on some of those other nodes the robot gets no IPv4 address (or gets it very late). Nothing checks for that: the factory service looks only at the network name, and NetworkManager treats IPv6 as enough. The robot then sits **joined, with no address given**, and nobody can reach it. The first cause is **proven**. The second is **reproduced** (once in the real boot, once in the test) but **not explained**.

## 4. What we have not proven

- **Why** the second node gave no address. The other three nodes are physically far from where the robot stood (a large house), so a weak signal from them is normal and expected. We do not know if the node itself is also at fault. We decided **not** to spend time on this. The robot will be carried through the house, so it must cope with weak nodes anyway. The fixes below work in both cases.
- **Why** 5 GHz joins failed while locked. Our test forces quick disconnects, and the nodes may punish those. Nothing here proves that 5 GHz is bad in daily use.
- **What** the mesh does exactly. We cannot see inside the router. The logs show it sends "disassociation imminent" (802.11v steering) one second after a join. That fits the older finding in [issues.md](issues.md) B6.

## 5. Lessons learned

1. **Look at the logs before we blame a cause.** Our first guess, a clock jump, was wrong. Our first reading of the configuration was also wrong. We had read the file that is ignored.
2. **One word, one meaning.** "Connected" hid three different steps. We now say **joined**, **address given** and **gateway reached**. A good check tests all of them, and a report names the last step that worked. See the [glossary](glossary.md).
3. **Do not trust the robot's clock in logs.** It jumps forward when the network sets the time. Use the order of events, and say which clock you use.
4. **Fast reconnects hurt on a mesh.** Do not force a reconnect when Linux has already connected.
5. **A boot script that deletes saved networks is fragile.** It cannot work for a robot that moves between places.
6. **A test can cause the thing it measures.** Our node test forced quick disconnects, which the nodes may punish. We must say so.
7. **Keep a cable ready for any network test.** It saved us twice.
8. **Say what is proven and what is only likely.** Before you change the robot, write down which is which.
9. **A network name is not an internet connection.** Mesh nodes can keep sending the home network name while there is no internet behind it. Always preferring the home network then keeps the robot offline. Judge a network by whether the internet answers.

## 6. What we did, and what is left

**On the robot (done)**
1. **The factory `wifi.service` is off.** `tools/deploy_tony.sh --disable-vendor-wifi` does it, and only if a saved network exists. It is reversible (`sudo systemctl enable wifi.service`). This removes the trigger.
2. **No IPv4 address now counts as a failed join.** Every saved Wi-Fi profile has `ipv4.may-fail no` and a 20-second `ipv4.dhcp-timeout`. If no address comes, the join fails and NetworkManager tries again, possibly on another node.
3. **E2 has a Wi-Fi watchdog.** It checks the five steps, names a failed step once, and joins again after 40 seconds of failure (at most once a minute and 3 times in 10 minutes). When the network is not joined, it scans every 10 seconds and joins the best saved network in range, with no limit. A network that does not work is left for another saved network in range, if that one reaches the internet. With no usable Wi-Fi for 60 seconds and no cable, it asks for the phone hotspot, and again every 3 minutes. See [design.md](design.md), Network.
4. **Network order.** NetworkManager's `autoconnect-priority` is **100** for home, **50** for a phone hotspot and **10** for any other place. The app's Wi-Fi screen sets it with a Home / Phone hotspot / Other label on each saved network. Only the plain home network name is saved. The robot's Wi-Fi chip is Wi-Fi 5, so it cannot use a Wi-Fi 7 name.
5. **The Wi-Fi country matches where the robot is.** It is set with `sudo raspi-config nonint do_wifi_country SG`, which also writes it to the boot command line. The factory image had it set to HK. The nodes of a mesh router can announce different countries, so this may not end the flipping.

**Not done**
6. **Test the phone hotspot join** with the phone hotspot on. On the phone, set the hotspot to stay on with no timeout, and allow 2.4 GHz.

**On the router (only its owner can do this)**
7. Switch off 802.11v ("BSS transition", band steering, "Smart Connect") for the robot, or give the robot its **own 2.4 GHz network name** with steering off.
8. Check the second node that gave no address: firmware, its link back to the main router, and where it stands. Make the country setting the same on all nodes.
9. Give the robot a fixed address in the router (a "DHCP reservation").

**At a hotel or office**
10. **WPA2 password networks:** the app's Wi-Fi screen is enough.
11. **Networks that ask you to log in on a web page ("captive portal"):** we do **not** recommend an app screen for this. The login must happen in a browser on the same network as the robot, and the robot has no browser. Use the **phone hotspot**, or a small **travel router** that logs in once and gives the robot a normal password network.

**Roaming through the house**
12. Expect the robot to meet weak signals and to move between nodes as it is carried. Items 2 and 3 protect it: "no address" counts as a failure and the robot tries again. Do not lock the robot to one node.
13. Optional: if the robot moves badly between rooms, tune how early Linux looks for a better node (the "background scan" setting of `wpa_supplicant`). Try this only after measuring.
