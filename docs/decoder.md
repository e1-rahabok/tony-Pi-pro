# Reading the robot's messages

The Raspberry Pi, Linux and the factory software talk in codes. Most of them mean nothing to a person. This page says what they mean in plain words. The words follow our [glossary](glossary.md).

How sure are we? **Seen** means we saw it in our own logs and the meaning fits what happened. **Standard** means the meaning comes from the Wi-Fi standard or the tool's documentation, and we did not prove it ourselves.

## Wi-Fi (the log of `wpa_supplicant`, the program that joins networks)

| Message | Plain meaning | How sure |
|---|---|---|
| `CTRL-EVENT-DISCONNECTED … reason=3 locally_generated=1` | The robot itself ended the link. We saw this when the factory service forced a new join. | Seen, and Standard |
| `… reason=34` | The access point dropped the robot because too many frames were not acknowledged. The radio link was poor. | Standard. Seen once, on a weak node. |
| `CTRL-EVENT-ASSOC-REJECT … status_code=16` | The access point refused the join: an "authentication timeout". We saw it each time the robot re-joined very fast after leaving. | Standard. Seen. |
| `Authentication with … timed out` | That access point did not answer in time. The signal may be weak, or the node busy. | Seen |
| `WNM: Disassociation Imminent - Disassociation Timer 0` | The router tells the robot "leave this node now". This is steering (802.11v). It came about one second after some joins. | Seen |
| `Unknown Frame: category 0xa, action 0x8` (kernel log) | A network-management message (802.11v) that the driver does not understand. We do not know which one. About 300 per day. | Seen. The exact message is not decoded. |
| `CTRL-EVENT-REGDOM-CHANGE … alpha2=US` / `SG` / `HK` | The radio changes its country rules (which channels are allowed). Our nodes announce different countries. Untidy, probably harmless. | Seen |
| `brcmf_cfg80211_set_power_mgmt: power save enabled` | Wi-Fi power saving was on at boot. Our saved networks ask for it off. We did not check which one wins. | Seen. Open question. |

## NetworkManager (the Linux Wi-Fi manager)

| Message | Plain meaning | How sure |
|---|---|---|
| `association took too long` followed by `reason 'ssid-not-found'` | **Misleading.** The network was in the scan list. The join just took longer than 25 seconds. | Seen |
| `dhcp4 (wlan0): state changed no lease` | Right after "beginning transaction" it only means "no address yet". It is not an error by itself. A real failure is a transaction that never ends with `new lease`. | Seen |
| `Activation: successful, device activated` | The link is up. An IPv6 address alone is enough for this. It does **not** mean an IPv4 address was given. | Seen |
| `nmcli` exit code 4 | The join failed. | Standard |

## Raspberry Pi

| Message | Plain meaning | How sure |
|---|---|---|
| `vcgencmd get_throttled` shows `throttled=0x0` | No power or heat problem now, and none since boot. Other values are bit flags: `0x1` low voltage now, `0x10000` low voltage has happened, `0x40000` slow-down has happened. | Standard |
| `EXT4-fs … mounted … ro`, then `re-mounted … r/w` | A normal start. Lines with the words `recovery` or `orphan` would mean the last power-off was not clean. We saw neither. | Seen |
| The log of the last boot stops in the middle of normal lines | Power was cut: the switch, or a flat battery. There was no clean shutdown. | Seen |
| The times in the log are wrong | The robot has no clock chip. It uses the last saved time until the network sets it. A jump forward means the network set it. | Seen |

## The factory software

| Message | Plain meaning | How sure |
|---|---|---|
| `Connected to <network>` in `wifi.log` | Only that the network name was active. It does **not** say an address was given. | Seen, and from the code |
| `ERROR:multi_control_client:` with nothing after it | An empty error from the factory control service. We do not know what it means. It appears while the robot idles, with no visible effect. | Seen |
| `GetBattery` about 38,300 | A raw number from the controller board. It does not follow the real battery. Do not use it (B1 in [issues.md](issues.md)). | Seen |
| `GetRunningFunc` always answers `[True, [0]]` | It never says which mode is loaded (B2). | Seen |

## Gemini errors

The app shows these. [gemini.md](gemini.md) says more.

| Message | Plain meaning | How sure |
|---|---|---|
| `HTTP 429` | A limit of one model is used up. | Standard. Seen. |
| `HTTP 402` | The credit is gone. | Standard |
| `HTTP 401` or `403` | The key is wrong, blocked or not yet active. | Standard |

## E2

| Message | Plain meaning |
|---|---|
| "I did not catch anything (recorded but no clear words)" | Sound was recorded and sent, and Gemini gave back no words. The room was noisy or the voice was too quiet. |
| "Quiet, so I closed the conversation" | You said nothing for 30 seconds after the last answer (10 seconds in presenting mode, in a live conversation). |
| "live voice unavailable" or "live voice stopped" | The live connection to Gemini could not be made, or broke. He then works turn by turn, or closes the conversation. |
| "Gemini would not answer, so I started the conversation again" | Gemini gave its stock refusal. E2 opened a fresh conversation and asked again. |
| "My Wi-Fi is weak here (… dBm). Joining a stronger access point" | He is moving to a stronger access point of the same network. |
| "the charger cable went in" or "came out" | The motor voltage jumped up or down. |
| "the voltage has fallen, so he is not being charged" | The voltage fell well below its best on the cable. |
