"""Tony's mind: the character, what he remembers, and what to do with what he hears."""
import datetime
import re
from . import config, gemini

RE_STOP = re.compile(r"^\W*(stop|halt|freeze)\b", re.I)
RE_QUIET = re.compile(r"\b(be quiet|quiet|mute|shush|hush)\b", re.I)
RE_TALK = re.compile(r"\b(you can talk|talk again|unmute|speak again|you can speak)\b", re.I)
RE_PHOTO = re.compile(r"\b(take (a )?(photo|picture|pic|selfie|screen ?shot)|snap (a )?(photo|picture))\b", re.I)
RE_REMEMBER = re.compile(r"\bremember (that )?(.+)", re.I)
RE_NAME = re.compile(r"\b(?:my name is|i am|i'm|this is)\s+([A-Za-z][A-Za-z ]{1,30})", re.I)
RE_ENROL = re.compile(r"\b(remember (my|this) face|learn my face)\b", re.I)
RE_SEE = re.compile(r"\b(what (do|can) you see|what you (can )?see|look at|describe|what is (this|that)|who is (this|that)|can you see|what.s (this|that|in front))\b", re.I)
RE_CHARGED = re.compile(r"\b(i(?:'ve| have| just)? (?:charged|plugged)(?: you| in)?|i'?m charged|i am charged|(?:the )?battery (?:is|was) (?:now )?(?:full|fully charged|charged)|you(?:'re| are) (?:now )?(?:fully )?charged|fully charged)\b", re.I)
RE_BYE = re.compile(r"^\W*(thanks|thank you|that.s all|goodbye|bye)\b", re.I)

RE_PRESENT = re.compile(r"\b(presenting mode|presentation mode|show ?time)\b", re.I)
RE_PLAY = re.compile(r"\b(play ?time|play mode|stop presenting)\b", re.I)
RE_HEAD = re.compile(r"\b(?:look|turn|move)\b(?: your head| the head| to(?: the| your)?)*((?:(?:\s|,|and|then)+(?:left|right|up|down)\b)+)", re.I)
RE_WAVE = re.compile(r"^\W*(?:(?:e ?2|tony|please|can you|could you|now)\W+)*wave\b|\bwave (?:your hand|at|to|hello|hi|bye|goodbye)\b", re.I)
HEAD_GESTURES = {"left": "glance_left", "right": "glance_right", "up": "look_up", "down": "look_down"}

SOUND_TAGS = re.compile(r"[<\[(*]\s*(?:giggle|gasp|laugh|chuckle)(?:s|ing)?\s*[>\])*]\s*", re.I)   # some voices read these out as words

def written(text):
    """The words as they are shown and saved: without the sound marks meant for the voice."""
    return SOUND_TAGS.sub("", text).strip()

RE_STEP = re.compile(r"^\W*(?:(?:e ?2|tony|please|can you|could you|now)\W+)*(?:walk(?!\s+(?:me|us|through)\b)|come (?:over )?here|come to me|step (?:forward|back))\b|\b(?:take (?:a |one )?(?:little |small |baby )?step|move your (?:feet|foot|legs?))\b", re.I)

# A question about words, not an order: "how do you say be quiet in Japanese?" must not make him quiet.
RE_TRANSLATE = re.compile(r"\b(translate|how (?:do|would|can) (?:you|i|we) say|how to say|what does .{1,60} mean|in (?:japanese|chinese|mandarin|cantonese|hokkien|malay|indonesian|bahasa|tamil|hindi|thai|vietnamese|korean|french|german|spanish|italian|portuguese|dutch|russian|arabic))\b", re.I)

# Gemini's stock way out. It does not fit him, and once said it tends to be repeated for the rest of the conversation.
STOCK_REFUSAL = re.compile(r"\b(?:i(?:['\u2019]m| am) (?:just |only )?an? (?:large )?language model|as an? (?:ai )?language model)\b", re.I)

def movement(text):
    """The moves a spoken request asks for, or None. "Move your head left and right" gives two glances."""
    if RE_STEP.search(text):
        return ["step"]
    m = RE_HEAD.search(text)
    if m:
        return [HEAD_GESTURES[w] for w in re.findall(r"left|right|up|down", m.group(1).lower())]
    return ["wave"] if RE_WAVE.search(text) else None

def time_of_day(now=None):
    h = (now or datetime.datetime.now()).hour
    return "morning" if 5 <= h < 12 else "afternoon" if 12 <= h < 18 else "evening" if 18 <= h < 22 else "late night"

def trim_words(text, limit=config.MAX_REPLY_WORDS):
    text = re.sub(r"[*_#`~<>]+", "", SOUND_TAGS.sub("", text))
    text = re.sub(r"\s+", " ", text).strip()
    words = text.split(" ")
    if len(words) <= limit:
        return text
    cut = " ".join(words[:limit])
    m = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return cut[:m + 1] if m > 20 else cut.rstrip(",;:") + "."

class Brain:
    def __init__(self, memory, character_text=None):
        self.memory = memory
        self.character = character_text if character_text is not None else open(config.CHARACTER_FILE, encoding="utf-8").read()
        self.history = []                     # (role, text), newest last
        self.who = None                       # name of the person Tony currently believes is in front of him
        self.presenting = False               # on stage: quiet and short
        self.where = None                     # where.Where(), when he should know where he is

    def system_prompt(self, now=None):
        now = now or datetime.datetime.now()
        parts = [self.character.strip(), "It is %s, %s %d %s %d, %d:%02d %s where you are." % (
            time_of_day(now), now.strftime("%A"), now.day, now.strftime("%B"), now.year, now.hour % 12 or 12, now.minute, "am" if now.hour < 12 else "pm")]
        about = self.about_owner()
        if about:
            parts.append("What you know about your grown-up friend (say it when asked or when it fits, a little at a time, and never make up more):\n" + about)
        place = self.where.sentence() if self.where else ""
        if place:
            parts.append(place)
        chats = self.memory.recent_chats() if self.memory is not None else []
        if chats:
            parts.append("Things you talked about before (mention only if it fits): " + " ".join(s for _, s in chats))
        if self.presenting:
            parts.append("Presenting mode: you are on stage beside E1 with customers watching. Speak only to answer. One short sentence, "
                         "or a few when asked to explain something. No jokes and no questions unless asked. Still sound like a little child.")
        if self.who:
            parts.append("The person talking to you is %s." % self.who)
        facts = self.memory.facts(self.who) if self.who else []
        if facts:
            parts.append("Things you remember: " + "; ".join(f for _, f in facts))
        return "\n".join(parts)

    def about_owner(self):
        try:
            with open(config.OWNER_FILE, encoding="utf-8") as f:
                return f.read(config.OWNER_MAX_CHARS).strip()
        except (OSError, UnicodeError):
            return ""

    def reset(self):
        self.history = []

    def classify(self, text):
        """Returns (kind, payload). Kinds: stop, charged, quiet, talk, photo, remember, enrol, name, presenting, move, see, bye, chat."""
        t = text.strip()
        if RE_STOP.match(t):
            return "stop", None
        if RE_TRANSLATE.search(t):
            return "chat", None
        if RE_CHARGED.search(t) and not re.search(r"\b(not|n't|never|when|if|should)\b", t, re.I):
            return "charged", None
        if RE_TALK.search(t):
            return "talk", None
        if RE_QUIET.search(t):
            return "quiet", None
        if RE_PHOTO.search(t):
            return "photo", None
        if RE_ENROL.search(t):
            return "enrol", None
        m = RE_REMEMBER.search(t)
        if m and not RE_ENROL.search(t):
            return "remember", m.group(2).strip().rstrip(".")
        m = RE_NAME.search(t)
        if m and len(m.group(1).split()) <= 3 and not re.search(r"\b(fine|good|ok|okay|tired|ready|here|back|sorry)\b", m.group(1), re.I):
            return "name", m.group(1).strip()
        if RE_PRESENT.search(t) or RE_PLAY.search(t):
            return "presenting", bool(RE_PRESENT.search(t)) and not RE_PLAY.search(t)
        if movement(t):
            return "move", movement(t)
        if RE_SEE.search(t):
            return "see", None
        if RE_BYE.match(t):
            return "bye", None
        return "chat", None

    def remember_chat(self, lines):
        """Keep one sentence about a conversation. lines: (who, text). Only Iwan is remembered, so nobody else is named."""
        if len(lines) < 2 or self.memory is None:
            return
        ask = ("Write one short sentence, at most 25 words, about what was talked about below, to remember next time. "
               "Never include the name or any personal detail of anyone except Iwan, and nothing about health, money or passwords. "
               "If there is nothing worth remembering, reply with exactly: nothing\n" + "\n".join("%s: %s" % x for x in lines[-20:]))
        summary = gemini.chat("You write very short memory notes.", [("user", ask)], max_tokens=80).strip()
        if summary and summary.lower().rstrip(".") != "nothing":
            self.memory.add_chat(summary)

    def reply(self, text, image_jpeg=None, now=None):
        self.history.append(("user", text))
        self.history = self.history[-8:]
        out = gemini.chat(self.system_prompt(now), self.history, image_jpeg=image_jpeg, max_tokens=800, search=True)
        if STOCK_REFUSAL.search(out):                  # once more, without the talk that led to it
            out = gemini.chat(self.system_prompt(now), self.history[-1:], image_jpeg=image_jpeg, max_tokens=800, search=True)
            if STOCK_REFUSAL.search(out):
                out = "Uh oh, my head got muddled. Say that again?"
        out = trim_words(out)
        if out:
            self.history.append(("model", out))
        return out
