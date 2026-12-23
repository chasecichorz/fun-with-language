# Fun with Language: its own short sounds, made by this file (no recordings).
#
#   python3 -m fun_with_language.sounds FOLDER   writes the .wav files
#
# Each sound is a few plain tones with a soft start and end. They are
# written once, into the package (or, when that is missing, into
# ~/.cache/fun-with-language/sounds), and played with pw-play, paplay or
# aplay, whichever the computer has.
#
# Copyright (C) 2026 Chase and the Sona team. GPL-3.0-or-later.
# The sounds this makes are free to use under the same license.

import math
import os
import shutil
import struct
import subprocess
import sys
import wave

RATE = 22050

# name: list of (frequency in Hz, seconds, wave shape); 0 Hz is a rest.
SOUNDS = {
    "right": [(660, 0.07, "sine"), (990, 0.12, "sine")],
    "wrong": [(220, 0.10, "soft-square"), (165, 0.16, "soft-square")],
    "win": [(523, 0.08, "sine"), (659, 0.08, "sine"), (784, 0.08, "sine"), (1047, 0.22, "sine")],
    "lose": [(392, 0.12, "triangle"), (330, 0.12, "triangle"), (262, 0.24, "triangle")],
    "bump": [(140, 0.06, "triangle")],
    "hint": [(880, 0.05, "sine"), (0, 0.03, "sine"), (880, 0.05, "sine")],
    "start": [(587, 0.09, "triangle"), (880, 0.16, "triangle")],
    "tick": [(1400, 0.02, "sine")],
    "open": [(440, 0.05, "sine"), (554, 0.08, "sine")],
    # A letter or word falling in: a short slide down.
    "drop": [((1200, 600), 0.18, "sine")],
    # A word that lands: a low thump.
    "land": [((180, 90), 0.20, "triangle")],
    # A word blasted: a quick slide up.
    "blast": [((400, 1400), 0.14, "triangle"), (1400, 0.05, "sine")],
    # A flashcard turning over.
    "flip": [(700, 0.03, "triangle"), (0, 0.02, "sine"), (900, 0.04, "triangle")],
}


def tone(freq, seconds, shape, volume=0.35):
    """freq is a number, or (start, end) for a slide from one to the other."""
    n = int(RATE * seconds)
    out = []
    fade = max(1, int(RATE * 0.008))
    start, end = freq if isinstance(freq, tuple) else (freq, freq)
    phase = 0.0
    for i in range(n):
        if start <= 0:
            out.append(0.0)
            continue
        phase = (phase + (start + (end - start) * i / max(n - 1, 1)) / RATE) % 1.0
        if shape == "sine":
            v = math.sin(2 * math.pi * phase)
        elif shape == "triangle":
            v = 4 * abs(phase - 0.5) - 1
        else:  # soft-square: a square wave with its corners rounded off
            v = math.tanh(3 * math.sin(2 * math.pi * phase)) * 0.7
        env = min(1.0, i / fade, (n - i) / fade)
        out.append(v * env * volume)
    return out


def render(name):
    samples = []
    for freq, secs, shape in SOUNDS[name]:
        samples += tone(freq, secs, shape)
    return samples


def write_all(folder):
    os.makedirs(folder, exist_ok=True)
    for name in SOUNDS:
        path = os.path.join(folder, name + ".wav")
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, s)) * 32000))
                                   for s in render(name)))
    return folder


def sound_folder():
    env = os.environ.get("FWL_SOUNDS")
    if env and os.path.isdir(env):
        return env
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sounds")
    if os.path.exists(os.path.join(here, "right.wav")):
        return here
    cache = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
    folder = os.path.join(cache, "fun-with-language", "sounds")
    if not all(os.path.exists(os.path.join(folder, n + ".wav")) for n in SOUNDS):
        write_all(folder)
    return folder


class Player:
    def __init__(self, enabled=True):
        self.enabled = enabled
        self.folder = None
        self.command = None
        for cmd in (["pw-play"], ["paplay"], ["aplay", "-q"]):
            if shutil.which(cmd[0]):
                self.command = cmd
                break
        self.proc = None

    def play(self, name):
        if not self.enabled or not name or name not in SOUNDS or not self.command:
            return False
        if os.environ.get("FWL_NO_SOUND"):
            return False
        try:
            if self.folder is None:
                self.folder = sound_folder()
            if self.proc is not None and self.proc.poll() is None:
                self.proc.terminate()
            self.proc = subprocess.Popen(self.command + [os.path.join(self.folder, name + ".wav")],
                                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL)
            return True
        except OSError:
            return False


if __name__ == "__main__":
    print(write_all(sys.argv[1] if len(sys.argv) > 1 else "sounds"))
