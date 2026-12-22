import unittest

from helpers import lexicon
from fun_with_language.spelling import Speller, distance, sound_spelling


class Suggestions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sp = Speller(lexicon())

    def first(self, word, n=3):
        return self.sp.suggest(word)[:n]

    def test_bad_misspellings_by_sound(self):
        self.assertEqual(self.sp.suggest("fonetik")[0], "phonetic")
        self.assertIn("knowledge", self.first("nolij"))
        self.assertIn("pneumonia", self.first("numonia"))
        self.assertIn("physics", self.first("fizix"))
        self.assertIn("rhythm", self.first("rythm"))
        self.assertIn("psychology", self.first("sikology"))

    def test_typing_slips(self):
        self.assertEqual(self.sp.suggest("recieve")[0], "receive")
        self.assertEqual(self.sp.suggest("definately")[0], "definitely")
        self.assertIn("circus", self.first("sircus"))

    def test_correct_words(self):
        self.assertTrue(self.sp.is_correct("phonetic"))
        self.assertTrue(self.sp.is_correct("dogs"))
        self.assertFalse(self.sp.is_correct("fonetik"))

    def test_nothing_typed(self):
        self.assertEqual(self.sp.suggest(""), [])
        self.assertEqual(self.sp.suggest("!!!"), [])

    def test_helpers(self):
        self.assertEqual(distance("form", "from"), 1)
        self.assertEqual(distance("kitten", "sitting"), 3)
        self.assertEqual(sound_spelling("phonetic"), sound_spelling("fonetik"))


if __name__ == "__main__":
    unittest.main()
