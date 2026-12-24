# Fun with Language: its own short sounds, made by this file (no recordings).
#
#   python3 -m fun_with_language.sounds FOLDER   writes the .wav files
#
# There are two sound schemes, each with the same sounds:
#   soft    (the default) a few plain tones with a soft start and end
#   8-bit   like an old game console: square and pulse waves, a stepped
#           triangle for the bass, short noise bursts, fast arpeggios for
#           a win, a quick falling sweep for a drop, and a light bit-crush
# Every 8-bit sound is made as loud as its soft one, measured as loudness
# meters do (ITU-R BS.1770, over its loudest tenth of a second).
#
# They are written once, into the package (FOLDER/soft and FOLDER/8-bit),
# or, when that is missing, into ~/.cache/fun-with-language/sounds, and
# played with pw-play, paplay or aplay, whichever the computer has.
#
# Copyright (C) 2026 Chase and the Sona team. GPL-3.0-or-later.
# The sounds this makes are free to use under the same license.

import hashlib
import math
import os
import shutil
import struct
import subprocess
import sys
import wave

RATE = 22050
PEAK = 0.35  # how far the soft tones reach, of full scale
# The 8-bit sounds are made as loud as the soft ones. Their narrow pulses
# have higher peaks for the same loudness, so they may reach this far
# (still 3 dB below the most a sound can reach without clipping).
PEAK_8BIT = 0.7

# The schemes, with the names shown in Settings.
SCHEMES = {
    "soft": "Soft, gentle tones",
    "8-bit": "8-bit, like an old game console",
}
DEFAULT_SCHEME = "soft"
SAMPLE = "win"  # played when a scheme is chosen

# Soft: name: list of (frequency in Hz, seconds, wave shape); 0 Hz is a rest.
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

# 8-bit: name: list of voices, played together, as a console's channels.
# A voice is a list of notes, (frequency, seconds, wave[, envelope]), and
# may begin with its level (1 when left out). The frequency is in Hz, or
# (start, end) for a sweep, which moves in small steps as a console's
# sweep did; 0 Hz is a rest.
# Waves: pulse12 and pulse25 are narrow pulses (12.5 and 25 percent), thin
# and bright; square is the round, hollow 50 percent one; tri is the
# stepped triangle consoles used for the bass; noise is the noise channel,
# whose frequency is how fast it runs (high hisses, low rumbles).
# Envelopes: decay fades a note out in 16 steps, as the consoles did;
# vibrato wobbles it.
EIGHT_BIT = {
    # A right answer: the two-note coin.
    "right": [[(988, 0.05, "pulse25"), (1319, 0.17, "pulse25", "decay")]],
    # A wrong one: a low buzz, then a lower one.
    "wrong": [[(196, 0.09, "square"), (0, 0.025, "square"), (147, 0.16, "square", "decay")]],
    # A win: a fast arpeggio up two octaves, over a triangle bass.
    "win": [[(262, 0.035, "pulse25"), (330, 0.035, "pulse25"), (392, 0.035, "pulse25"),
             (523, 0.035, "pulse25"), (659, 0.035, "pulse25"), (784, 0.035, "pulse25"),
             (1047, 0.22, "pulse12", "decay")],
            [0.6, (131, 0.21, "tri"), (262, 0.22, "tri", "decay")]],
    # Game over: four notes sliding down a half step each, the last one wobbling.
    "lose": [[(494, 0.11, "pulse25"), (466, 0.11, "pulse25"), (440, 0.11, "pulse25"),
              (415, 0.30, "pulse25", "vibrato")],
             [0.8, (123, 0.33, "tri"), (104, 0.30, "tri", "decay")]],
    # Nothing there, or already done: a short low knock.
    "bump": [[(147, 0.07, "tri", "decay")], [0.5, (2500, 0.02, "noise", "decay")]],
    # A hint: the same short blip twice.
    "hint": [[(880, 0.045, "pulse12"), (0, 0.035, "pulse12"), (880, 0.045, "pulse12", "decay")]],
    # A game starts: beep, beep, BEEP.
    "start": [[(440, 0.06, "pulse25"), (0, 0.04, "pulse25"), (440, 0.06, "pulse25"),
               (0, 0.04, "pulse25"), (880, 0.16, "pulse25", "decay")]],
    # The clock: a tiny tick of noise.
    "tick": [[(9000, 0.02, "noise", "decay")]],
    # A result opens: a quick three-note chirp up.
    "open": [[(784, 0.025, "square"), (1047, 0.025, "square"), (1319, 0.045, "square", "decay")]],
    # A letter or word falling in: a quick sweep down two octaves.
    "drop": [[((1568, 392), 0.16, "pulse25")]],
    # A word that lands: a low triangle thud with a rumble of noise.
    "land": [[((196, 55), 0.18, "tri", "decay")], [0.6, (1200, 0.09, "noise", "decay")]],
    # A word blasted: a zap up, then a burst of noise.
    "blast": [[((330, 1319), 0.08, "pulse12")], [(0, 0.05, "noise"), (3000, 0.15, "noise", "decay")]],
    # A flashcard turning over: two woody triangle taps.
    "flip": [[(587, 0.03, "tri"), (0, 0.02, "tri"), (784, 0.04, "tri", "decay")]],
}

PATTERNS = {"soft": SOUNDS, "8-bit": EIGHT_BIT}


# ---- soft ----------------------------------------------------------------

def tone(freq, seconds, shape, volume=PEAK):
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


def render_soft(name):
    samples = []
    for freq, secs, shape in SOUNDS[name]:
        samples += tone(freq, secs, shape)
    return samples


# ---- 8-bit ---------------------------------------------------------------

DUTY = {"pulse12": 0.125, "pulse25": 0.25, "square": 0.5}
STEPS = 120     # a sweep or an envelope moves this many times a second
EDGE = 0.002    # seconds of ramp where a note starts or stops, against clicks


def _blep(t, dt):
    """Smooths a jump of a pulse wave (PolyBLEP), so its edges do not alias."""
    if t < dt:
        t /= dt
        return t + t - t * t - 1.0
    if t > 1.0 - dt:
        t = (t - 1.0) / dt
        return t * t + t + t + 1.0
    return 0.0


class _Voice:
    """One console channel: keeps its phase and noise from note to note."""

    def __init__(self):
        self.phase = 0.0
        self.lfsr = 1

    def note(self, freq, seconds, wave_name, envelope=None, after_rest=True, before_rest=True):
        n = int(RATE * seconds)
        start, end = freq if isinstance(freq, tuple) else (freq, freq)
        if start <= 0:
            return [0.0] * n
        edge = max(1, int(RATE * EDGE))
        steps = max(1, int(seconds * STEPS))
        out = []
        for i in range(n):
            t = i / RATE
            step = min(steps, int(t * STEPS))
            f = start * (end / start) ** (step / steps) if end != start else start
            if envelope == "vibrato":
                f *= 2 ** (0.35 / 12 * math.sin(2 * math.pi * 6 * t))
            dt = min(f / RATE, 0.5)
            if wave_name == "noise":
                # The noise channel: a 15-bit shift register, stepped f times a second.
                self.phase += f / RATE
                while self.phase >= 1.0:
                    self.phase -= 1.0
                    bit = (self.lfsr ^ (self.lfsr >> 1)) & 1
                    self.lfsr = (self.lfsr >> 1) | (bit << 14)
                v = 1.0 if self.lfsr & 1 else -1.0
            elif wave_name == "tri":
                # 32 steps up and down, as the consoles' triangle had.
                level = int(self.phase * 32)
                v = ((15 - level) if level < 16 else (level - 16)) / 7.5 - 1.0
                self.phase = (self.phase + dt) % 1.0
            else:
                d = DUTY[wave_name]
                p = self.phase
                v = (1.0 if p < d else -1.0) + _blep(p, dt) - _blep((p - d) % 1.0, dt)
                v = (v - (2 * d - 1)) / (2 * (1 - d))  # no offset, peak 1
                self.phase = (p + dt) % 1.0
            if envelope == "decay":
                # 16 volume steps, from full down to nothing, as a console's envelope.
                v *= math.ceil(15 * (1 - step / steps)) / 15
            ramp = 1.0
            if after_rest:
                ramp = min(ramp, (i + 1) / edge)
            if before_rest:
                ramp = min(ramp, (n - i) / edge)
            out.append(v * ramp)
        return out


def _voice(notes):
    level = 1.0
    if notes and isinstance(notes[0], (int, float)):
        level, notes = notes[0], notes[1:]

    def rest(k):
        if k < 0 or k >= len(notes):
            return True
        f = notes[k][0]
        return (f[0] if isinstance(f, tuple) else f) <= 0

    v = _Voice()
    out = []
    for i, note in enumerate(notes):
        freq, secs, wave_name = note[:3]
        env = note[3] if len(note) > 3 else None
        out += v.note(freq, secs, wave_name, env, after_rest=rest(i - 1), before_rest=rest(i + 1))
    return [s * level for s in out]


def _lowpass(samples, cutoff=7000.0):
    """A gentle one-pole filter, so the edges are crisp but not harsh."""
    a = 1.0 - math.exp(-2 * math.pi * cutoff / RATE)
    y = 0.0
    out = []
    for x in samples:
        y += a * (x - y)
        out.append(y)
    return out


def _crush(samples, bits=8):
    """A light bit-crush: every sample rounded to one of 256 levels."""
    q = 2 ** (bits - 1)
    return [round(s * q) / q for s in samples]


def render_8bit(name):
    voices = [_voice(v) for v in EIGHT_BIT[name]]
    n = max(len(v) for v in voices)
    mixed = [sum(v[i] for v in voices if i < len(v)) for i in range(n)]
    mixed = _lowpass(mixed)
    # As loud as the soft sound of the same name.
    gain = 10 ** ((loudness(render_soft(name)) - loudness(mixed)) / 20)
    gain = min(gain, PEAK_8BIT / max(abs(s) for s in mixed))
    return _crush([s * gain for s in mixed])


# ---- measuring -----------------------------------------------------------

def _biquad(samples, b, a):
    x1 = x2 = y1 = y2 = 0.0
    out = []
    for x in samples:
        y = b[0] * x + b[1] * x1 + b[2] * x2 - a[1] * y1 - a[2] * y2
        x2, x1, y2, y1 = x1, x, y1, y
        out.append(y)
    return out


def _k_weighting():
    """ITU-R BS.1770's two filters for this sample rate (as pyloudnorm makes them)."""
    g, f0, q = 3.999843853973347, 1681.974450955533, 0.7071752369554196
    k = math.tan(math.pi * f0 / RATE)
    vh = 10 ** (g / 20)
    vb = vh ** 0.4996667741545416
    a0 = 1 + k / q + k * k
    shelf = ([(vh + vb * k / q + k * k) / a0, 2 * (k * k - vh) / a0, (vh - vb * k / q + k * k) / a0],
             [1.0, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0])
    f0, q = 38.13547087602444, 0.5003270373238773
    k = math.tan(math.pi * f0 / RATE)
    a0 = 1 + k / q + k * k
    highpass = ([1.0, -2.0, 1.0], [1.0, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0])
    return shelf, highpass


def loudness(samples, window=0.1):
    """How loud a sound is, in LUFS (BS.1770's weighting), over its loudest
    tenth of a second: short sounds are heard by their loudest part."""
    if not samples:
        return -100.0
    shelf, highpass = _k_weighting()
    w = _biquad(_biquad(samples, *shelf), *highpass)
    n = max(1, min(len(w), int(window * RATE)))
    total = [0.0]
    for s in w:
        total.append(total[-1] + s * s)
    power = max(total[i + n] - total[i] for i in range(len(w) - n + 1)) / n
    return -0.691 + 10 * math.log10(power) if power > 0 else -100.0


# ---- files ---------------------------------------------------------------

def render(name, scheme=DEFAULT_SCHEME):
    return render_8bit(name) if scheme == "8-bit" else render_soft(name)


def fingerprint(scheme):
    """Changes when a scheme's sounds change, so an old cache is made again."""
    text = repr((RATE, PEAK, PEAK_8BIT, PATTERNS[scheme], SOUNDS, 2))
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def write_scheme(folder, scheme):
    os.makedirs(folder, exist_ok=True)
    for name in SOUNDS:
        path = os.path.join(folder, name + ".wav")
        tmp = path + ".new"
        with wave.open(tmp, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, s)) * 32000))
                                   for s in render(name, scheme)))
        os.replace(tmp, path)
    with open(os.path.join(folder, "made-by.txt"), "w", encoding="utf-8") as f:
        f.write(fingerprint(scheme) + "\n")
    return folder


def write_all(folder):
    """Writes every scheme, each into a folder of its own name."""
    for scheme in SCHEMES:
        write_scheme(os.path.join(folder, scheme), scheme)
    return folder


def _complete(folder):
    return all(os.path.exists(os.path.join(folder, n + ".wav")) for n in SOUNDS)


def _current(folder, scheme):
    try:
        with open(os.path.join(folder, "made-by.txt"), encoding="utf-8") as f:
            return f.read().strip() == fingerprint(scheme) and _complete(folder)
    except OSError:
        return False


def sound_folder(scheme=DEFAULT_SCHEME):
    if scheme not in SCHEMES:
        scheme = DEFAULT_SCHEME
    env = os.environ.get("FWL_SOUNDS")
    if env and os.path.isdir(os.path.join(env, scheme)):
        return os.path.join(env, scheme)
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sounds", scheme)
    if _complete(here):
        return here
    cache = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
    folder = os.path.join(cache, "fun-with-language", "sounds", scheme)
    if not _current(folder, scheme):
        write_scheme(folder, scheme)
    return folder


class Player:
    def __init__(self, enabled=True, scheme=DEFAULT_SCHEME):
        self.enabled = enabled
        self.scheme = DEFAULT_SCHEME
        self.set_scheme(scheme)
        self.folders = {}
        self.command = None
        for cmd in (["pw-play"], ["paplay"], ["aplay", "-q"]):
            if shutil.which(cmd[0]):
                self.command = cmd
                break
        self.proc = None

    def set_scheme(self, scheme):
        self.scheme = scheme if scheme in SCHEMES else DEFAULT_SCHEME

    def path(self, name):
        if self.scheme not in self.folders:
            self.folders[self.scheme] = sound_folder(self.scheme)
        return os.path.join(self.folders[self.scheme], name + ".wav")

    def play(self, name, force=False):
        """Plays a sound of the chosen scheme. force: even with sounds off."""
        if not (self.enabled or force) or not name or name not in SOUNDS or not self.command:
            return False
        if os.environ.get("FWL_NO_SOUND"):
            return False
        try:
            path = self.path(name)
            if self.proc is not None and self.proc.poll() is None:
                self.proc.terminate()
            self.proc = subprocess.Popen(self.command + [path], stdin=subprocess.DEVNULL,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except OSError:
            return False

    def sample(self):
        """A short sample of the scheme, played when it is chosen."""
        return self.play(SAMPLE, force=True)


if __name__ == "__main__":
    print(write_all(sys.argv[1] if len(sys.argv) > 1 else "sounds"))
