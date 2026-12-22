import unittest

from helpers import HERE as _HERE  # puts the program on the path
assert _HERE
from fun_with_language.metaphone import double_metaphone


class DoubleMetaphone(unittest.TestCase):
    def test_sound_alike(self):
        self.assertEqual(double_metaphone("fonetik")[0], double_metaphone("phonetic")[0])
        self.assertEqual(double_metaphone("nolij")[0], double_metaphone("knowledge")[0])
        self.assertEqual(double_metaphone("sircus")[0], double_metaphone("circus")[0])

    def test_known_codes(self):
        self.assertEqual(double_metaphone("phonetic"), ("FNTK", "FNTK"))
        self.assertEqual(double_metaphone("knight")[0], "NT")
        self.assertEqual(double_metaphone("laugh")[0], "LF")
        self.assertEqual(double_metaphone("smith"), ("SM0", "XMT"))
        self.assertEqual(double_metaphone("thumb")[0], "0M")

    def test_empty(self):
        self.assertEqual(double_metaphone(""), ("", ""))
        self.assertEqual(double_metaphone("123"), ("", ""))


if __name__ == "__main__":
    unittest.main()
