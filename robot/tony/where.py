"""Where E2 is. He has no GPS, so this comes from the internet address of the network he is on: right to the city or so,
less on a phone hotspot. The lookup service sees only that address. TONY_LOCATION=0 switches it off."""
import threading
import time
import requests
from . import config


class Where:
    def __init__(self):
        self.place = ""                    # "Singapore, Singapore (about latitude 1.29, longitude 103.85)"
        self._next = 0.0
        self._lock = threading.Lock()

    def sentence(self):
        """What to tell Gemini. Never waits: an old or missing answer is looked up again in the background."""
        if config.LOCATION_ENABLED and time.monotonic() >= self._next and self._lock.acquire(blocking=False):
            self._next = time.monotonic() + config.LOCATION_REFRESH_SECONDS
            threading.Thread(target=self._refresh, daemon=True).start()
        if not self.place:
            return ""
        return "You are in %s. This comes from your internet connection, so it is right to the city, not to the street." % self.place

    def _refresh(self):
        try:
            self.look()
        finally:
            self._lock.release()

    def look(self):
        try:
            found = requests.get(config.LOCATION_URL, timeout=8).json()
            city, country = found.get("city"), found.get("country")
            if not found.get("success") or not country:
                raise ValueError("no answer")
            place = country if not city or city == country else "%s, %s" % (city, country)
            self.place = "%s (about latitude %.2f, longitude %.2f)" % (place, float(found["latitude"]), float(found["longitude"]))
        except (requests.RequestException, ValueError, KeyError, TypeError) as e:
            self._next = time.monotonic() + 120          # try again soon
            print("[where] could not find out where I am: %s" % e, flush=True)
