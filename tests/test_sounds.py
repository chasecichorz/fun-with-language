"""The sound schemes: every sound in both, short, not clipped, as loud as the
soft ones, easy to tell apart; the cache; the player; the saved setting.
Everything is measured by numbers; nothing is played."""

import cmath
import itertools
import math
import os
import sys
import tempfile
import unittest
import wave

from helpers import HERE as _HERE  # puts the program on the path
assert _HERE
from fun_with_language import sounds, speech
from fun_with_language.sounds import EIGHT_BIT, SCHEMES, SOUNDS


def read(path):
    with wave.open(path) as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, sounds.RATE)
        raw = w.readframes(w.getnframes())
    return [int.from_bytes(raw[i:i + 2], "little", signed=True) / 32000 for i in range(0, len(raw), 2)]


def fft(x):
    n = len(x)
    if n == 1:
        return x
    even, odd = fft(x[0::2]), fft(x[1::2])
    tw = [cmath.exp(-2j * math.pi * k / n) * odd[k] for k in range(n // 2)]
    return [even[k] + tw[k] for k in range(n // 2)] + [even[k] - tw[k] for k in range(n // 2)]


FRAME = 256
EDGES = [60 * (10000 / 60) ** (i / 24) for i in range(25)]  # 24 bands, 60 Hz to 10 kHz


def bands(x):
    """Energy in 24 bands per frame of 11.6 ms, in dB, floored at -60."""
    window = [0.5 - 0.5 * math.cos(2 * math.pi * i / (FRAME - 1)) for i in range(FRAME)]
    out = []
    for start in range(0, len(x), FRAME):
        frame = x[start:start + FRAME]
        frame = [s * w for s, w in zip(frame + [0.0] * (FRAME - len(frame)), window)]
        spec = [abs(c) ** 2 for c in fft(frame)[:FRAME // 2 + 1]]
        row = []
        for lo, hi in zip(EDGES[:-1], EDGES[1:]):
            e = sum(p for k, p in enumerate(spec) if lo <= k * sounds.RATE / FRAME < hi)
            row.append(max(-60.0, 10 * math.log10(e + 1e-12)))
        out.append(row)
    return out


def distance(a, b):
    """How different two sounds are: the mean difference of their spectra,
    in dB, frame by frame from the start (the shorter one ends in silence)."""
    n = max(len(a), len(b))
    silent = [-60.0] * 24
    a = a + [silent] * (n - len(a))
    b = b + [silent] * (n - len(b))
    return sum(abs(x - y) for fa, fb in zip(a, b) for x, y in zip(fa, fb)) / (n * 24)


class Schemes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        sounds.write_all(cls.dir.name)
        cls.data = {s: {n: read(os.path.join(cls.dir.name, s, n + ".wav")) for n in SOUNDS}
                    for s in SCHEMES}

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def test_every_sound_in_both_schemes(self):
        self.assertEqual(set(SCHEMES), {"soft", "8-bit"})
        self.assertEqual(sounds.DEFAULT_SCHEME, "soft")
        self.assertEqual(set(EIGHT_BIT), set(SOUNDS))
        for scheme in SCHEMES:
            files = {f[:-4] for f in os.listdir(os.path.join(self.dir.name, scheme)) if f.endswith(".wav")}
            self.assertEqual(files, set(SOUNDS), scheme)

    def test_short(self):
        for scheme in SCHEMES:
            for name, x in self.data[scheme].items():
                self.assertGreater(len(x), 100, (scheme, name))
                self.assertLessEqual(len(x) / sounds.RATE, 0.7, (scheme, name))

    def test_not_clipped(self):
        for scheme, peak in (("soft", sounds.PEAK), ("8-bit", sounds.PEAK_8BIT)):
            for name, x in self.data[scheme].items():
                top = max(abs(s) for s in x)
                self.assertLessEqual(top, peak + 0.001, (scheme, name))
                self.assertLess(top, 0.75, (scheme, name))
                # It starts and ends quietly, with no click.
                self.assertLess(abs(x[0]), 0.05, (scheme, name))
                self.assertLess(abs(x[-1]), 0.05, (scheme, name))

    def test_as_loud_as_the_soft_ones(self):
        for name in SOUNDS:
            soft = sounds.loudness(self.data["soft"][name])
            eight = sounds.loudness(self.data["8-bit"][name])
            self.assertLess(abs(eight - soft), 1.0, "%s: soft %.1f, 8-bit %.1f LUFS" % (name, soft, eight))

    def test_8bit_sounds_differ_from_each_other(self):
        """Each pair of 8-bit sounds is at least as far apart as the closest
        pair of soft ones, which people already tell apart."""
        spectra = {s: {n: bands(x) for n, x in self.data[s].items()} for s in SCHEMES}

        def closest(scheme):
            return min((distance(spectra[scheme][a], spectra[scheme][b]), a, b)
                       for a, b in itertools.combinations(SOUNDS, 2))
        soft, eight = closest("soft"), closest("8-bit")
        self.assertGreaterEqual(eight[0], soft[0], "closest 8-bit pair %s and %s (%.1f), soft %s and %s (%.1f)"
                                % (eight[1], eight[2], eight[0], soft[1], soft[2], soft[0]))

    def test_8bit_differs_from_soft(self):
        for name in SOUNDS:
            self.assertNotEqual(self.data["soft"][name], self.data["8-bit"][name], name)

    def test_loudness_meter(self):
        # A full-scale 997 Hz sine is -3.01 LUFS (ITU-R BS.1770).
        x = [math.sin(2 * math.pi * 997 * i / sounds.RATE) for i in range(sounds.RATE)]
        self.assertAlmostEqual(sounds.loudness(x), -3.01, delta=0.1)


class Folders(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = {k: os.environ.get(k) for k in ("FWL_SOUNDS", "XDG_CACHE_HOME", "FWL_NO_SOUND")}
        for k in self.saved:
            os.environ.pop(k, None)
        os.environ["XDG_CACHE_HOME"] = os.path.join(self.tmp.name, "cache")
        # Pretend the program lives where it has no sounds of its own.
        self.file = sounds.__file__
        sounds.__file__ = os.path.join(self.tmp.name, "program", "sounds.py")

    def tearDown(self):
        sounds.__file__ = self.file
        for k, v in self.saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self.tmp.cleanup()

    def test_cache_when_the_package_has_none(self):
        folder = sounds.sound_folder("8-bit")
        self.assertEqual(folder, os.path.join(self.tmp.name, "cache", "fun-with-language", "sounds", "8-bit"))
        for name in SOUNDS:
            self.assertTrue(os.path.exists(os.path.join(folder, name + ".wav")), name)
        made = os.path.getmtime(os.path.join(folder, "win.wav"))
        os.utime(os.path.join(folder, "win.wav"), (made - 100, made - 100))
        sounds.sound_folder("8-bit")
        self.assertEqual(os.path.getmtime(os.path.join(folder, "win.wav")), made - 100, "made again for nothing")
        with open(os.path.join(folder, "made-by.txt"), "w") as f:
            f.write("an older version\n")
        sounds.sound_folder("8-bit")
        self.assertGreater(os.path.getmtime(os.path.join(folder, "win.wav")), made - 100, "old cache kept")

    def test_the_package_first(self):
        package = os.path.join(self.tmp.name, "program", "sounds")
        sounds.write_all(package)
        for scheme in SCHEMES:
            self.assertEqual(sounds.sound_folder(scheme), os.path.join(package, scheme))
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "cache", "fun-with-language")))

    def test_unknown_scheme_is_soft(self):
        self.assertTrue(sounds.sound_folder("loud").endswith(os.path.join("sounds", "soft")))

    def test_player_plays_the_chosen_scheme(self):
        log = os.path.join(self.tmp.name, "played.log")
        p = sounds.Player(enabled=True, scheme="8-bit")
        p.command = [sys.executable, "-c", "import sys; open(%r, 'a').write(sys.argv[1] + '\\n')" % log]

        def played():
            if p.proc is not None:
                p.proc.wait(10)
            try:
                with open(log) as f:
                    return f.read().splitlines()
            except OSError:
                return []
        self.assertTrue(p.play("right"))
        self.assertTrue(played()[-1].endswith(os.path.join("8-bit", "right.wav")))
        p.set_scheme("soft")
        self.assertTrue(p.play("drop"))
        self.assertTrue(played()[-1].endswith(os.path.join("soft", "drop.wav")))
        p.set_scheme("nonsense")
        self.assertEqual(p.scheme, "soft")
        # Sounds off: no sounds, but a sample when a scheme is chosen.
        p.enabled = False
        p.set_scheme("8-bit")
        self.assertFalse(p.play("right"))
        self.assertTrue(p.sample())
        self.assertTrue(played()[-1].endswith(os.path.join("8-bit", sounds.SAMPLE + ".wav")))
        self.assertEqual(len(played()), 3)
        os.environ["FWL_NO_SOUND"] = "1"
        self.assertFalse(p.sample())


class Setting(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, "settings.json")

    def tearDown(self):
        self.dir.cleanup()

    def write(self, text):
        with open(self.path, "w") as f:
            f.write(text)

    def test_soft_by_default(self):
        self.assertEqual(speech.Settings(self.path)["sound_scheme"], "soft")
        # Settings saved by 1.1.0 have no scheme: their sounds stay soft.
        self.write('{"mode": "both", "sounds": true, "volume": 10}')
        s = speech.Settings(self.path)
        self.assertEqual((s["sound_scheme"], s["volume"]), ("soft", 10))

    def test_saved_and_switched(self):
        s = speech.Settings(self.path)
        s["sound_scheme"] = "8-bit"
        s.save()
        self.assertEqual(speech.Settings(self.path)["sound_scheme"], "8-bit")
        s["sound_scheme"] = "soft"
        s.save()
        self.assertEqual(speech.Settings(self.path)["sound_scheme"], "soft")

    def test_bad_values(self):
        for bad in ('"loud"', "8", "null", '["8-bit"]'):
            self.write('{"sound_scheme": %s}' % bad)
            self.assertEqual(speech.Settings(self.path)["sound_scheme"], "soft", bad)


if __name__ == "__main__":
    unittest.main()
