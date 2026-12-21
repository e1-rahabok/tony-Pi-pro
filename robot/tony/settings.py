"""What the owner can change from the app without a new install: saved in E2's data folder, on top of config.py."""
import json
import os
from . import config, volume

# Google's prebuilt voices that the app may offer.
VOICES = ("Leda", "Puck", "Zephyr", "Aoede", "Kore", "Fenrir", "Laomedeia", "Autonoe", "Achird", "Sadachbia", "Charon", "Orus")
MAX_CHARACTER = 4000
_DEFAULTS = {"TTS_VOICE": config.TTS_VOICE, "TTS_PITCH": config.TTS_PITCH, "TTS_STYLE": config.TTS_STYLE, "LIVE_ENABLED": config.LIVE_ENABLED, "STEPS_ENABLED": config.STEPS_ENABLED, "HEY_E2_ENABLED": config.HEY_E2_ENABLED}
_KEYS = {"voice": "TTS_VOICE", "pitch": "TTS_PITCH", "style": "TTS_STYLE", "live": "LIVE_ENABLED", "steps": "STEPS_ENABLED", "hey_e2": "HEY_E2_ENABLED"}


def path():
    return os.path.join(config.DATA_DIR, "settings.json")


def load():
    try:
        with open(path(), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def apply(data=None):
    """Put the saved choices into config. A choice that was removed goes back to config.py's value."""
    data = load() if data is None else data
    for key, name in _KEYS.items():
        setattr(config, name, data.get(key, _DEFAULTS[name]))
    if "volume" in data:                                  # no saved choice: the sound card keeps the level it has
        try:
            volume.set(data["volume"])
        except ValueError:
            pass
    return data


def check(changes):
    """The changes in a clean form, or ValueError with a sentence for the person."""
    out = {}
    for key, value in changes.items():
        if key == "voice":
            if value not in VOICES:
                raise ValueError("I do not have that voice.")
            out[key] = value
        elif key == "pitch":
            if not isinstance(value, (int, float)) or not 0.8 <= value <= 1.4:
                raise ValueError("The pitch must be between 0.8 and 1.4.")
            out[key] = float(value)
        elif key in ("style", "character"):
            if value is None or (isinstance(value, str) and not value.strip()):
                out[key] = None                                  # back to the built-in text
            elif isinstance(value, str) and len(value) <= (MAX_CHARACTER if key == "character" else 300):
                out[key] = value.strip()
            else:
                raise ValueError("That text is too long.")
        elif key == "volume":
            if isinstance(value, bool) or not isinstance(value, int) or not volume.MIN <= value <= volume.MAX:
                raise ValueError("The volume must be a whole number from %d to %d." % (volume.MIN, volume.MAX))
            out[key] = value
        elif key in ("presenting", "live", "steps", "hey_e2"):
            if not isinstance(value, bool):
                raise ValueError("%s is on or off." % key)
            out[key] = value
        else:
            raise ValueError("I do not know the setting %r." % key)
    return out


def save(changes):
    """Check, merge, write safely and apply. Returns everything saved."""
    data = load()
    for key, value in check(changes).items():
        if value is None:
            data.pop(key, None)
        else:
            data[key] = value
    os.makedirs(config.DATA_DIR, exist_ok=True)
    with open(path() + ".part", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
        f.flush(); os.fsync(f.fileno())
    os.replace(path() + ".part", path())
    apply(data)
    return data
