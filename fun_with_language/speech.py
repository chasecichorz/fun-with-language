# Fun with Language: speech through Speech Dispatcher, and the settings.
#
# The program speaks with its own voice settings (its own rate and pitch,
# and Sona's Keynote Gold retro voice when Retro voices are installed),
# through Speech Dispatcher's Python client. It never starts Speech
# Dispatcher itself: it only talks to the one already running.
#
# For tests, FWL_SPEECH_LOG=FILE replaces speech with a stand-in that
# writes each spoken line to FILE.
#
# Copyright (C) 2026 Chase and the Sona team. GPL-3.0-or-later.

import json
import os

from .sounds import DEFAULT_SCHEME, SCHEMES

# Keynote Gold is a BeSTspeech synthesizer; Sona's Retro voices bring it
# to Speech Dispatcher as this engine (retro-voices-module.nix).
KEYNOTE_MODULE = "bestspeech-generic"
KEYNOTE_VOICE = "fred"

MODES = {
    "reader": "Let my screen reader read",
    "self": "Speak by itself",
    "both": "Both",
}

LETTER_NAMES = {
    "a": "ay", "b": "bee", "c": "see", "d": "dee", "e": "ee", "f": "ef", "g": "jee",
    "h": "aitch", "i": "eye", "j": "jay", "k": "kay", "l": "el", "m": "em", "n": "en",
    "o": "oh", "p": "pee", "q": "cue", "r": "ar", "s": "ess", "t": "tee", "u": "you",
    "v": "vee", "w": "double you", "x": "ex", "y": "why", "z": "zee",
    "'": "apostrophe", "-": "dash", " ": "space",
}

PHONETIC = {
    "a": "Alfa", "b": "Bravo", "c": "Charlie", "d": "Delta", "e": "Echo", "f": "Foxtrot",
    "g": "Golf", "h": "Hotel", "i": "India", "j": "Juliett", "k": "Kilo", "l": "Lima",
    "m": "Mike", "n": "November", "o": "Oscar", "p": "Papa", "q": "Quebec", "r": "Romeo",
    "s": "Sierra", "t": "Tango", "u": "Uniform", "v": "Victor", "w": "Whiskey",
    "x": "X-ray", "y": "Yankee", "z": "Zulu",
}


def spelled(word):
    """Letter by letter, for the screen: 'P, H, O, N, E'."""
    return ", ".join("space" if c == " " else c.upper() for c in word.strip())


def spelled_spoken(word):
    """Letter names a synthesizer says the same way every time."""
    return ", ".join(LETTER_NAMES.get(c, c) for c in word.strip().lower())


def phonetic(word):
    out = []
    for c in word.strip().lower():
        if c in PHONETIC:
            out.append("%s as in %s" % (c.upper(), PHONETIC[c]))
        else:
            out.append(LETTER_NAMES.get(c, c))
    return ", ".join(out)


def config_dir():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "fun-with-language")


DEFAULTS = {
    "mode": "reader",        # who reads the screens
    "game_speech": True,     # its own voice for game words, even in reader mode
    "voice": "auto",         # auto (Keynote Gold if installed), default, or an engine
    "rate": 0,               # -100 to 100
    "pitch": 0,              # -100 to 100
    "volume": 0,             # -100 to 100, Speech Dispatcher's own scale
    "sounds": True,
    "sound_scheme": DEFAULT_SCHEME,  # soft or 8-bit (sounds.SCHEMES)
    "level": "easy",
    "source": "level",       # game words: level, mine (My Word List 1) or mine2 (list 2)
    "length": 0,             # game word length, 0 for the level's own
    "some_letters": False,   # Anagrams: words from some of the letters count too
}


class Settings(dict):
    def __init__(self, path=None):
        super().__init__(DEFAULTS)
        self.path = path or os.path.join(config_dir(), "settings.json")
        try:
            with open(self.path, encoding="utf-8") as f:
                saved = json.load(f)
            if isinstance(saved, dict):
                for k, v in saved.items():
                    if k in DEFAULTS and type(v) is type(DEFAULTS[k]):
                        self[k] = v
        except (OSError, ValueError):
            pass
        if self["mode"] not in MODES:
            self["mode"] = "reader"
        if self["sound_scheme"] not in SCHEMES:
            self["sound_scheme"] = DEFAULT_SCHEME

    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".new"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(dict(self), f, indent=1, sort_keys=True)
        os.replace(tmp, self.path)


class _LogClient:
    """The stand-in used by tests: writes what would be said."""

    def __init__(self, path):
        self.path = path

    def _write(self, line):
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    def speak(self, text):
        self._write("SPEAK " + text)

    def cancel(self):
        self._write("CANCEL")

    def list_output_modules(self):
        return ["espeak-ng", KEYNOTE_MODULE] if os.environ.get("FWL_FAKE_KEYNOTE") else ["espeak-ng"]

    def set_output_module(self, name):
        self._write("MODULE " + name)

    def set_synthesis_voice(self, name):
        self._write("VOICE " + name)

    def set_rate(self, v):
        self._write("RATE %d" % v)

    def set_pitch(self, v):
        self._write("PITCH %d" % v)

    def set_volume(self, v):
        self._write("VOLUME %d" % v)

    def close(self):
        pass


class Speaker:
    def __init__(self, settings):
        self.settings = settings
        self.client = None
        self.engine = None
        self.modules = []
        self.connect()

    def connect(self):
        log = os.environ.get("FWL_SPEECH_LOG")
        if log:
            self.client = _LogClient(log)
        else:
            try:
                import speechd
                self.client = speechd.SSIPClient("fun-with-language", autospawn=False)
            except Exception:
                self.client = None
                return
        try:
            self.modules = list(self.client.list_output_modules())
        except Exception:
            self.modules = []
        self.apply()

    def apply(self):
        """Puts the voice, rate and pitch settings into effect."""
        if not self.client:
            return
        voice = self.settings.get("voice", "auto")
        try:
            if voice == "auto" and KEYNOTE_MODULE in self.modules:
                self.client.set_output_module(KEYNOTE_MODULE)
                self.client.set_synthesis_voice(KEYNOTE_VOICE)
                self.engine = KEYNOTE_MODULE
            elif voice not in ("auto", "default") and voice in self.modules:
                self.client.set_output_module(voice)
                self.engine = voice
            else:
                self.engine = None
            self.client.set_rate(int(self.settings.get("rate", 0)))
            self.client.set_pitch(int(self.settings.get("pitch", 0)))
            self.client.set_volume(int(self.settings.get("volume", 0)))
        except Exception:
            pass

    def keynote_available(self):
        return KEYNOTE_MODULE in self.modules

    def wants(self, kind):
        mode = self.settings.get("mode", "reader")
        if mode in ("self", "both"):
            return True
        return kind == "game" and self.settings.get("game_speech", True)

    def say(self, text, kind="screen", interrupt=True, force=False):
        """kind "screen" is what the window shows (the screen reader reads it
        too); kind "game" is a game word or a game's answer."""
        if not text or not self.client or not (force or self.wants(kind)):
            return False
        try:
            if interrupt:
                self.client.cancel()
            self.client.speak(text)
            return True
        except Exception:
            return False

    def stop(self):
        if self.client:
            try:
                self.client.cancel()
            except Exception:
                pass

    def close(self):
        if self.client:
            try:
                self.client.close()
            except Exception:
                pass
            self.client = None
