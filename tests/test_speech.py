import os
import tempfile
import unittest

from helpers import HERE as _HERE  # puts the program on the path
assert _HERE
from fun_with_language import speech
from fun_with_language.sounds import SCHEMES, SOUNDS, write_all


class Spelling(unittest.TestCase):
    def test_letters(self):
        self.assertEqual(speech.spelled("cat"), "C, A, T")
        self.assertEqual(speech.spelled_spoken("cat"), "see, ay, tee")

    def test_phonetic(self):
        self.assertEqual(speech.phonetic("cab"), "C as in Charlie, A as in Alfa, B as in Bravo")


class Speaking(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.log = os.path.join(self.dir.name, "speech.log")
        os.environ["FWL_SPEECH_LOG"] = self.log
        self.settings = speech.Settings(os.path.join(self.dir.name, "settings.json"))

    def tearDown(self):
        os.environ.pop("FWL_SPEECH_LOG", None)
        os.environ.pop("FWL_FAKE_KEYNOTE", None)
        self.dir.cleanup()

    def lines(self):
        with open(self.log) as f:
            return f.read().splitlines()

    def test_defaults(self):
        self.assertEqual(self.settings["mode"], "reader")
        self.assertTrue(self.settings["game_speech"])

    def test_reader_mode_speaks_only_game_words(self):
        s = speech.Speaker(self.settings)
        self.assertFalse(s.say("Dictionary."))
        self.assertTrue(s.say("Round 1.", kind="game"))
        self.settings["game_speech"] = False
        self.assertFalse(s.say("Round 2.", kind="game"))
        self.assertTrue(s.say("The word is: cat.", force=True))
        self.assertIn("SPEAK Round 1.", self.lines())
        self.assertNotIn("SPEAK Dictionary.", self.lines())

    def test_self_mode(self):
        self.settings["mode"] = "self"
        s = speech.Speaker(self.settings)
        self.assertTrue(s.say("Dictionary."))

    def test_keynote_gold_when_installed(self):
        os.environ["FWL_FAKE_KEYNOTE"] = "1"
        self.settings["rate"] = 20
        s = speech.Speaker(self.settings)
        self.assertEqual(s.engine, speech.KEYNOTE_MODULE)
        self.assertIn("MODULE bestspeech-generic", self.lines())
        self.assertIn("RATE 20", self.lines())

    def test_default_voice_otherwise(self):
        s = speech.Speaker(self.settings)
        self.assertIsNone(s.engine)
        self.assertFalse(any(l.startswith("MODULE") for l in self.lines()))

    def test_settings_saved(self):
        self.settings["pitch"] = -30
        self.settings["mode"] = "both"
        self.settings.save()
        again = speech.Settings(self.settings.path)
        self.assertEqual(again["pitch"], -30)
        self.assertEqual(again["mode"], "both")


class Sounds(unittest.TestCase):
    def test_written(self):
        import wave
        with tempfile.TemporaryDirectory() as d:
            write_all(d)
            for scheme in SCHEMES:
                for name in SOUNDS:
                    with wave.open(os.path.join(d, scheme, name + ".wav")) as w:
                        self.assertGreater(w.getnframes(), 100)
                        self.assertLess(w.getnframes() / w.getframerate(), 1.0)


if __name__ == "__main__":
    unittest.main()
