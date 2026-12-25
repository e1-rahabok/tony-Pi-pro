"""Settings. Everything adjustable lives here or in the environment, never in the logic."""
import os

DATA_DIR = os.environ.get("TONY_DATA", "/home/pi/tony_data")
CHARACTER_FILE = os.environ.get("TONY_CHARACTER", os.path.join(os.path.dirname(__file__), "character.txt"))
VENDOR_RPC = os.environ.get("TONY_RPC", "http://127.0.0.1:9030/")
STATUS_PORT = int(os.environ.get("TONY_STATUS_PORT", "9040"))

# Gemini
TEXT_MODEL = os.environ.get("TONY_TEXT_MODEL", "gemini-3.5-flash-lite")   # language, vision and speech recognition
TTS_MODEL = os.environ.get("TONY_TTS_MODEL", "gemini-3.8-flash-lite-tts")
# Speaks when the model above has used up its daily limit. Google switches this one off on 30 January 2027.
TTS_FALLBACK_MODEL = os.environ.get("TONY_TTS_FALLBACK_MODEL", "gemini-3.1-flash-tts-preview")
TTS_RETRY_SECONDS = 3600     # how long before the first model is asked again
TTS_VOICE = os.environ.get("TONY_TTS_VOICE", "Leda")                       # Google's "youthful" voice. Google refuses to design a child's voice.
TTS_STYLE = os.environ.get("TONY_TTS_STYLE", "a very happy three-year-old talking to a grown-up: excited, sing-song, a bit breathy, not too fast")
TTS_PITCH = float(os.environ.get("TONY_TTS_PITCH", "1.1"))                 # above 1 is higher and a little faster; 1 leaves the voice alone
TTS_GAIN = float(os.environ.get("GEMINI_TTS_GAIN", "0.275"))              # was 0.25; owner asked for about 10 % louder on 2026-12-16
TTS_RATE = 24000
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GEMINI_STREAM_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:streamGenerateContent?alt=sse"

# Live conversation (see live.py). TONY_LIVE=0 goes back to the turn-by-turn way, which is also the fallback.
LIVE_ENABLED = os.environ.get("TONY_LIVE", "1") != "0"
LIVE_MODEL = os.environ.get("TONY_LIVE_MODEL", "gemini-live-1")
LIVE_URL = "wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
LIVE_SILENCE_MS = int(os.environ.get("TONY_LIVE_SILENCE_MS", "700"))        # a pause this long ends your turn
LIVE_MIC_GAIN = float(os.environ.get("TONY_LIVE_MIC_GAIN", "4"))            # the microphone is quiet: speech reaches about 0.04 of full
LIVE_TAIL_SECONDS = 0.4            # after he stops talking, his voice still rings in the microphone this long
LIVE_FRAME_SECONDS = 2.0           # a camera picture this often while he is listening
LIVE_MAX_SECONDS = 600             # no conversation is longer than this
PRESENTING_FOLLOWUP_SECONDS = 10.0 # in presenting mode he stops listening sooner

# Listening (same defaults as the vendor-side adapter that already works)
ASR_THRESHOLD = float(os.environ.get("ASR_SILENCE_THRESHOLD", "0.02"))
ASR_SILENCE_SECONDS = float(os.environ.get("ASR_SILENCE_DURATION", "1.6"))   # a pause this long ends your turn; longer than normal on purpose, he does not cut in
ASR_MAX_WAIT = 8.0
# After the wake word the conversation stays open: follow-up questions need no wake word. He waits this long for the
# next thing you say (listening locally; nothing goes to Gemini until speech starts) before closing the conversation.
GREETING_REPLY_SECONDS = float(os.environ.get("TONY_GREETING_REPLY_SECONDS", "15"))   # after his hello he listens this long for a reply, no wake word (0 = off)
CONVERSATION_FOLLOWUP_SECONDS = float(os.environ.get("TONY_FOLLOWUP_SECONDS", "30"))
# 2026-12-16: after the wake chime E2 used to "hear" the tail of his own chime, close the recording after a second of
# silence, get nothing from Gemini and end the conversation before the owner had spoken. So: ignore the first moments
# after the stream opens, and treat anything with less than this much loud audio as a click or an echo, not speech.
ASR_SETTLE_SECONDS = 0.15
ASR_PREROLL_SECONDS = 0.5        # audio kept from before the trigger, so the first word is not lost
ASR_THRESHOLD_MAX = 0.06         # the trigger follows the room noise (floor x factor) but never rises above this
ASR_FLOOR_FACTOR = 1.8
ASR_MAX_BOOST = 8.0              # quiet recordings are boosted up to this factor before recognition
ASR_MIN_VOICED_SECONDS = 0.4
ASR_MAX_RECORD = 15.0
ASR_RATE = 16000
WAKE_PORT = "/dev/ttyUSB0"
AUDIO_DEVICE = os.environ.get("ASR_INPUT_DEVICE") or None

# Manners
MAX_REPLY_WORDS = 110                # chat is a line or two (the character says so); an explanation may be longer
SEARCH_ENABLED = os.environ.get("TONY_SEARCH", "1") != "0"        # Gemini may search Google before answering
LOCATION_ENABLED = os.environ.get("TONY_LOCATION", "1") != "0"    # where he is, to the city (where.py)
LOCATION_URL = "https://ipwho.is/?fields=success,city,country,latitude,longitude"
LOCATION_REFRESH_SECONDS = 3600
WAVE_SECONDS = 3.2                   # the robot's own wave
# Small signs a person gives in a conversation (head only)
THINK_AFTER_SECONDS = 1.0            # no answer yet after this long: he tilts his head, so you see he is working on it
ATTEND_ENABLED = os.environ.get("TONY_ATTENTION", "1") != "0"     # while listening, turn his head towards the face he sees
ATTEND_SECONDS = 1.5                 # how often he looks for your face
ATTEND_GAIN = 0.6                    # head units per pixel the face is off the middle: less than 1, so he does not overshoot
ATTEND_DEADBAND = 40                 # pixels: closer to the middle than this, he stays put
FOLLOW_UP_SECONDS = 8.0              # keep listening this long after a reply

# Movement: in place only. Real limits are enforced again on the robot (robot-patches/tony-motion.py.txt).
FIDGET_MIN_SECONDS = 10
FIDGET_MAX_SECONDS = 25
TALK_MAX_SECONDS = 30.0           # movement while speaking ends after this long, whatever the voice is doing
ARMS_ENABLED = os.environ.get("TONY_ARMS", "1") != "0"
LEGS_ENABLED = os.environ.get("TONY_LEGS", "1") != "0"   # a small side-to-side sway while he talks
STEPS_ENABLED = os.environ.get("TONY_STEPS", "1") != "0"   # now and then one little step forward and one back (not while presenting)
STEP_EVERY_SECONDS = 30     # not more often than this while he talks
STEP_SETTLE_SECONDS = 0.5   # the robot plays a move file a little slower than its frame times
STEP_MIN_BATTERY = 25       # no steps below this
TILT_ABORT_FRACTION = 0.20           # leave and stay still if gravity direction shifts more than this
TILT_PAUSE_SECONDS = 30.0            # how long he stays still after that (being picked up counts too)

# A few lines about the owner, written by the owner. It holds personal facts, so it stays out of the code.
OWNER_FILE = os.environ.get("TONY_OWNER", os.path.join(DATA_DIR, "owner.txt"))
OWNER_MAX_CHARS = 2000

# People: Tony only remembers the people listed here (owner's decision P4).
MAY_REMEMBER = [n.strip() for n in os.environ.get("TONY_MAY_REMEMBER", "Iwan Rahabok").split(",") if n.strip()]
FACE_MATCH = 0.363                   # SFace cosine similarity, the OpenCV default
MODELS_DIR = os.path.join(DATA_DIR, "models")
# "Hey E2", a second wake word heard by a small speech model on the robot (wakephrase.py; installed by tools/setup_hey_e2.sh)
HEY_E2_ENABLED = os.environ.get("TONY_HEY_E2", "1") != "0"
PYLIB_DIR = os.path.join(DATA_DIR, "pylib")
HEY_E2_MODEL = os.path.join(MODELS_DIR, "vosk-model-small-en-us-0.15")

# Photos (phase 4): token file made by tools/google_signin.py, kept off the repo
PHOTOS_TOKEN = os.environ.get("TONY_PHOTOS_TOKEN", os.path.join(DATA_DIR, "google_token.json"))
PHOTO_KEEP_HOURS = 24

# Battery: the board's number is raw units, 3045 per volt (calibrated against the display, see docs/issues.md, B1)
BATTERY_RAW_PER_VOLT = float(os.environ.get("TONY_BATTERY_RAW_PER_VOLT", "3045"))
# Levels are in percent (the voltage-to-percent curve is in battery.py).
BATTERY_LOW_PERCENT = 30             # say so once, keep going
BATTERY_CRITICAL_PERCENT = 25        # stop moving and fidgeting, say so once
BATTERY_SHUTDOWN_PERCENT = 20        # say goodbye and shut down cleanly (owner's rule, 2026-12-16)

# Sleep. After this long without a wake word, a typed message or a get-up, E2 turns the camera off and stops fidgeting
# (he keeps standing: letting go of the servos would drop him). "Hello Hiwonder", a typed message or the app's Wake
# button wakes him and turns the camera back on, about 1 to 2 seconds. TONY_SLEEP=0 turns sleeping off.
SLEEP_ENABLED = os.environ.get("TONY_SLEEP", "1") != "0"
SLEEP_AFTER_SECONDS = float(os.environ.get("TONY_SLEEP_AFTER_SECONDS", "180"))

# Getting up. At power-on, and again if E2 finds himself lying down, he runs the robot's own get-up routine
# (stand_up_front / stand_up_back, chosen from the tilt sensor) once, then checks he is standing. He never loops:
# at most GETUP_MAX_ATTEMPTS tries in GETUP_WINDOW_SECONDS, then he says so and waits for help. Turn off with TONY_AUTO_GETUP=0.
AUTO_GET_UP = os.environ.get("TONY_AUTO_GETUP", "1") != "0"
GETUP_MAX_ATTEMPTS = 3
GETUP_WINDOW_SECONDS = 600
GETUP_LYING_SECONDS = 5          # lying this long, steadily, counts as fallen (not a bump or being carried)
GETUP_STILL_SPREAD_G = 0.08      # a fallen robot lies still; one being carried or held keeps moving, and must NOT try to get up
EVIDENCE_DIR = os.path.join(DATA_DIR, "evidence")   # a picture taken when he decides to get up, to see later whether he was really lying down
EVIDENCE_KEEP = int(os.environ.get("TONY_EVIDENCE_KEEP", "8"))    # the newest ones are kept; they never leave the robot
IMU_TRACE_SECONDS = int(os.environ.get("TONY_IMU_TRACE", "45"))  # at start he writes his tilt reading once a second for this long
GETUP_SETTLE_SECONDS = 25        # how long to wait for the routine to finish and E2 to be upright

# A shutdown needs the level to stay at or under the shutdown percent for this long, so a servo's brief voltage sag
# cannot trigger it, and never in the first minute after boot. Turn it off with TONY_SHUTDOWN_ON_EMPTY=0.
SHUTDOWN_ON_EMPTY = os.environ.get("TONY_SHUTDOWN_ON_EMPTY", "1") != "0"
SHUTDOWN_HOLD_SECONDS = 180          # time to hear the warning, wake him and say "I am charged": his number is only a count
SHUTDOWN_MIN_UPTIME_SECONDS = 60

# Time left is measured from the real drop over the last minutes. Until there is enough data it falls back to this
# guess: minutes for a full pack to run down to the shutdown level, at Tony's normal use. Replace it with a measured number.
BATTERY_NOMINAL_MINUTES = float(os.environ.get("TONY_BATTERY_NOMINAL_MINUTES", "120"))
# 2026-12-16: the board's number did NOT follow the pack (it read 38323 = "12.59 V" while the robot's display
# showed 10.4 V and the pack was nearly flat). Until the real source is found, the percent is a run-time estimate that
# assumes the pack was full at switch-on: 100 % at boot, down to BATTERY_SHUTDOWN_PERCENT after RUN_SHUTDOWN_MINUTES.
# Default 60 minutes: Hiwonder lists the pack as 11.1 V 2000 mAh and the runtime as "about 60 minutes". One run on 2026-12-16
# lasted 153 minutes from boot to a display reading of 10.4 V, but the pack's charge at switch-on was never measured, so
# that is not proof of a full-charge run time. Raise TONY_RUN_SHUTDOWN_MINUTES only after a measured run (full charge, display
# read at boot and at the end).
# Set TONY_BATTERY_SENSOR_TRUSTED=1 only after the board's number has been shown to follow the display.
# The motors' supply voltage shows the charger cable going in (up) or out (down). Measured: 0.29 V each way, and within
# 0.02 V when nothing changes. See docs/design.md, Battery.
CHARGE_STEP_VOLTS = 0.18             # a jump this big is the cable
CHARGE_STEADY_VOLTS = 0.08           # three readings this close count as one level
CHARGE_FALL_VOLTS = 0.25             # this far under the best level: he is not being charged any more
CHARGE_SAMPLE_SECONDS = 2
CHARGE_SETTLE_SECONDS = 6            # wait this long after arms or legs move
CHARGE_GAP_SECONDS = 120             # two levels further apart in time are not compared
CHARGE_REMEMBER_SECONDS = 600        # after a restart of E2's service, remember the cable for this long
MOTOR_VOLTS_MARGIN = 0.3             # taken off the motors' voltage before it may raise the battery count
CHARGE_CREDIT = 0.5                  # minutes of run time given back per minute on the cable (a guess: not measured)
BATTERY_SENSOR_TRUSTED = os.environ.get("TONY_BATTERY_SENSOR_TRUSTED", "0") == "1"
RUN_SHUTDOWN_MINUTES = float(os.environ.get("TONY_RUN_SHUTDOWN_MINUTES", "60"))
# At start-up the board's voltage can only RAISE the run-time count, and only when it says the pack is this many points fuller.
# A loaded pack reads low, never high, so a higher reading is real. A charger plugged in reads high: see docs/issues.md.
# Raising the count from the start-up voltage is OFF: the board read 12.6 V when the display read 11.9 V. A count that is too
# high can stop the low-battery shutdown in time. TONY_BATTERY_ANCHOR=1 turns it on.
BATTERY_ANCHOR_ENABLED = os.environ.get("TONY_BATTERY_ANCHOR", "0") == "1"
BATTERY_ANCHOR_GAP_PERCENT = float(os.environ.get("TONY_BATTERY_ANCHOR_GAP", "15"))
# The board read 12.6 V when the display read 12.4 V. So the start-up check takes this much off the board's voltage first. One reading is
# all we have: if the real gap is smaller, the count is a little low, which is the safe side.
BATTERY_ANCHOR_MARGIN_VOLTS = float(os.environ.get("TONY_BATTERY_ANCHOR_MARGIN", "0.2"))
BATTERY_RATE_WINDOW_MINUTES = 20
BATTERY_RATE_MIN_MINUTES = 6
BATTERY_RATE_MIN_DROP = 1.5          # percentage points

WAKE_UP_MAX_WORDS = 18             # the wake-up greeting is one short line (owner, 2026-12-16)

# At shutdown, how long to give the vendor service to stop before it is killed (systemd alone waits up to 90 s).
VENDOR_STOP_SECONDS = float(os.environ.get("TONY_VENDOR_STOP_SECONDS", "10"))
# Factory services that ignore the normal stop signal, so systemd waits 90 s for each at power-off (seen in the log of 2026-12-17:
# joystick.service held the shutdown for 89 s, tonypi.service did the same the day before). E2 stops them himself, with a short limit.
VENDOR_SERVICES = [s.strip() for s in os.environ.get("TONY_VENDOR_SERVICES", "tonypi.service,joystick.service").split(",") if s.strip()]


# Break dance at wake-up (see choreography.py). TONY_DANCE=1 turns it on. It goes down to the floor, so he needs clear space.
DANCE_ENABLED = os.environ.get("TONY_DANCE", "0") == "1"
DANCE_SETTLE_SECONDS = 2.0      # wait after a part of the break dance, before standing and checking
DANCE_MIN_BATTERY = 35                                                        # no dancing on a low battery
# The factory action files the routine is cut from (read only), and E2's own folder where he keeps the result.
VENDOR_ACTIONS_DIR = os.environ.get("TONY_VENDOR_ACTIONS", "/home/pi/TonyPi/ActionGroups")
ROUTINE_DIR = os.path.join(DATA_DIR, "actions")

# Venue Wi-Fi (see wifi.py). While no saved network is joined, E2 looks for one this often and joins the best one in range.
WIFI_SEEK_SECONDS = int(os.environ.get("TONY_WIFI_SEEK_SECONDS", "10"))
# With no link and no cable for this long, he says once that he needs the phone hotspot.
WIFI_HELP_SECONDS = int(os.environ.get("TONY_WIFI_HELP_SECONDS", "60"))
WIFI_HELP_REPEAT_SECONDS = int(os.environ.get("TONY_WIFI_HELP_REPEAT", "180"))   # he says it again this often while it lasts
WIFI_IFACE = os.environ.get("TONY_WIFI_IFACE", "wlan0")
# On a weak access point while a much stronger one of the same network is in range: join that one.
WIFI_WEAK_DBM = int(os.environ.get("TONY_WIFI_WEAK_DBM", "-70"))              # weak at or below this signal
WIFI_WEAK_GAIN_DB = int(os.environ.get("TONY_WIFI_WEAK_GAIN", "10"))          # the other one must be this much stronger
WIFI_WEAK_AFTER_SECONDS = int(os.environ.get("TONY_WIFI_WEAK_AFTER", "30"))    # weak this long before he looks
WIFI_WEAK_GAP_SECONDS = int(os.environ.get("TONY_WIFI_WEAK_GAP", "300"))       # look at most this often
# Just after he joins a unit (power-on, or a new join), a weak one is left at once for a much stronger one, without the waits above.
WIFI_EARLY_SECONDS = int(os.environ.get("TONY_WIFI_EARLY_SECONDS", "120"))      # this long after joining a unit
WIFI_EARLY_DBM = int(os.environ.get("TONY_WIFI_EARLY_DBM", "-68"))              # weak at or below this signal
WIFI_EARLY_TRIES = int(os.environ.get("TONY_WIFI_EARLY_TRIES", "2"))            # looks for a stronger unit, per unit joined
WIFI_SAMPLE_SECONDS = int(os.environ.get("TONY_WIFI_SAMPLE_SECONDS", "10"))         # how often he looks at his radio link (unit, band, signal) for the log lines
WIFI_LOG_GOOD_SECONDS = int(os.environ.get("TONY_WIFI_LOG_GOOD_SECONDS", "300"))  # a "link fine" line in the log this often, to compare with the bad moments
# "Internet reached" is true when any one of these answers (port 443). Three owners, because a network may block one of them. Numbers, not names: a name lookup with no internet can hang for a long time.
INTERNET_TARGETS = ("1.1.1.1", "8.8.8.8", "9.9.9.9")
WIFI_PROBE_SECONDS = int(os.environ.get("TONY_WIFI_PROBE_SECONDS", "15"))       # how often the gateway and internet checks run
WIFI_REPAIR_AFTER_SECONDS = int(os.environ.get("TONY_WIFI_REPAIR_AFTER", "40"))   # a failed step must last this long before E2 joins again
WIFI_REPAIR_GAP_SECONDS = int(os.environ.get("TONY_WIFI_REPAIR_GAP", "60"))       # at most one re-join per minute...
WIFI_REPAIR_MAX = int(os.environ.get("TONY_WIFI_REPAIR_MAX", "3"))                 # ...and at most this many in ten minutes
WIFI_OTHER_AFTER_NO_INTERNET = int(os.environ.get("TONY_WIFI_OTHER_NO_INTERNET", "30"))  # no internet this long: try another saved network
WIFI_OTHER_AFTER_NO_LINK = int(os.environ.get("TONY_WIFI_OTHER_NO_LINK", "60"))          # no address or router this long: the same
WIFI_OTHER_RETRY_SECONDS = int(os.environ.get("TONY_WIFI_OTHER_RETRY", "180"))           # a network just tried is left alone this long
WIFI_PRIORITY = {"home": 100, "phone": 50, "other": 10}                              # NetworkManager autoconnect-priority per kind
BLUETOOTH_PAIR_SECONDS = int(os.environ.get("TONY_BLUETOOTH_PAIR_SECONDS", "120"))    # how long he accepts a pairing after the owner asks
BLUETOOTH_ROUTE_METRIC = int(os.environ.get("TONY_BLUETOOTH_ROUTE_METRIC", "50"))     # lower than Wi-Fi, so traffic uses the phone when it is up
BLUETOOTH_AFTER_SECONDS = int(os.environ.get("TONY_BLUETOOTH_AFTER", "60"))           # no working Wi-Fi this long (and no cable): try the phone
BLUETOOTH_RETRY_SECONDS = int(os.environ.get("TONY_BLUETOOTH_RETRY", "90"))           # then not more often than this
WIFI_NMCLI = os.environ.get("TONY_NMCLI", "sudo -n nmcli").split()

# History: one small SQLite file on the robot (see docs/design.md, History).
HISTORY_DB = os.environ.get("TONY_HISTORY_DB", os.path.join(DATA_DIR, "history.db"))
HISTORY_SAMPLE_SECONDS = int(os.environ.get("TONY_HISTORY_SAMPLE_SECONDS", "60"))
HISTORY_DETAIL_DAYS = int(os.environ.get("TONY_HISTORY_DETAIL_DAYS", "30"))     # one row a minute is kept this long, then it becomes a daily summary
HISTORY_CHAT_DAYS = int(os.environ.get("TONY_HISTORY_CHAT_DAYS", "90"))         # what E2 heard and said, and other events

# Battery use depends on what the robot is doing. The run-time count adds each second times a weight, so a minute asleep
# costs less than a minute of chatting, and a minute of dancing costs more. 1.0 is chatting with the camera on, the case the
# RUN_SHUTDOWN_MINUTES figure is for. The asleep weight comes from display readings taken while E2 slept (the display fell
# from 12.1 V to about 11.85 V in 40 minutes, about 20 % an hour). The other three are guesses until they are measured.
BATTERY_WEIGHT_ASLEEP = float(os.environ.get("TONY_BATTERY_WEIGHT_ASLEEP", "0.25"))
BATTERY_WEIGHT_WAITING = float(os.environ.get("TONY_BATTERY_WEIGHT_WAITING", "0.7"))
BATTERY_WEIGHT_ACTIVE = float(os.environ.get("TONY_BATTERY_WEIGHT_ACTIVE", "1.0"))
BATTERY_WEIGHT_MOVING = float(os.environ.get("TONY_BATTERY_WEIGHT_MOVING", "1.7"))

# Dances the app can ask for. "sing" is one of the factory's four dances with music (SingAndDance); "action" is one factory action
# file, run once. `seconds` is the length of the file, so E2 knows when it has finished. Only moves that end standing are listed,
# except dance2, after which E2 stands up straight himself.
DANCES = (
    {"id": "dance1", "label": "Dance 1 (music)", "kind": "sing", "index": 1, "seconds": 51},
    {"id": "dance2", "label": "Dance 2 (music)", "kind": "sing", "index": 2, "seconds": 68},
    {"id": "dance3", "label": "Dance 3 (music)", "kind": "sing", "index": 3, "seconds": 82},
    {"id": "dance4", "label": "Dance 4 (music)", "kind": "sing", "index": 4, "seconds": 56},
    {"id": "wave", "label": "Wave", "kind": "action", "seconds": 3.6},
    {"id": "bow", "label": "Bow", "kind": "action", "seconds": 4.5},
    {"id": "twist", "label": "Twist", "kind": "action", "seconds": 3.9},
    {"id": "wing_chun", "label": "Wing Chun", "kind": "action", "seconds": 2.2},
    {"id": "chest", "label": "Chest", "kind": "action", "seconds": 9},
    {"id": "wings_up", "label": "Wings up", "kind": "action", "seconds": 11},
)

# After a volume change he says "Is this loud enough?" once he is idle, waiting at most this long (never while asleep or muted).
VOLUME_SAY_WAIT_SECONDS = float(os.environ.get("TONY_VOLUME_SAY_WAIT", "30"))
VOLUME_SAY_SETTLE_SECONDS = float(os.environ.get("TONY_VOLUME_SAY_SETTLE", "0.6"))
