import unittest

from helpers import lexicon
from fun_with_language.lexicon import respell, split_gloss


class Lookups(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lex = lexicon()

    def test_define_by_part_of_speech(self):
        head, meanings = self.lex.define("dog")
        self.assertEqual(head, "dog")
        self.assertIn("n", meanings)
        self.assertIn("v", meanings)
        first = meanings["n"][0]
        self.assertIn("canis", first.definition.lower())
        self.assertTrue(any(m.examples for m in meanings["n"]))

    def test_inflected_forms(self):
        self.assertEqual(self.lex.define("ran")[0], "run")
        self.assertEqual(self.lex.define("geese")[0], "goose")
        self.assertEqual(self.lex.define("happier")[0], "happy")
        self.assertIn("v", self.lex.define("ran")[1])
        self.assertNotIn("n", self.lex.define("ran")[1])

    def test_unknown(self):
        self.assertEqual(self.lex.define("qzxv"), (None, {}))
        self.assertFalse(self.lex.is_word("qzxv"))

    def test_definition_text(self):
        text = self.lex.definition_text("phonetic")
        self.assertTrue(text.startswith("phonetic"))
        self.assertIn("Adjective", text)

    def test_thesaurus(self):
        head, groups = self.lex.thesaurus("happy")
        self.assertIn("unhappy", groups["a"]["antonyms"])
        head, groups = self.lex.thesaurus("big")
        self.assertIn("large", groups["a"]["synonyms"])
        self.assertIn("little", groups["a"]["antonyms"])
        self.assertIn("small", self.lex.thesaurus("large")[1]["a"]["antonyms"])

    def test_sounds(self):
        self.assertEqual(self.lex.syllable_count("phonetic"), 3)
        self.assertEqual(self.lex.syllable_count("cat"), 1)
        self.assertEqual(self.lex.sound_it_out("phonetic"), "fuh NE tik")
        rhymes = self.lex.rhymes("cat")
        for w in ("hat", "bat", "flat"):
            self.assertIn(w, rhymes)
        self.assertNotIn("cat", rhymes)

    def test_anagrams_and_letters(self):
        self.assertEqual(set(self.lex.anagrams("listen")) >= {"silent", "enlist"}, True)
        made = self.lex.words_from_letters("planet")
        for w in ("plan", "plant", "lane", "planet"):
            self.assertIn(w, made)
        self.assertNotIn("planets", made)

    def test_is_word(self):
        for w in ("dogs", "running", "phonetic", "geese"):
            self.assertTrue(self.lex.is_word(w), w)

    def test_game_words_are_common(self):
        words = self.lex.common_words(3, 5, 20)
        self.assertGreater(len(words), 300)
        self.assertNotIn("murder", self.lex.common_words(5, 7, 5))
        self.assertTrue(all(w.isalpha() and w.islower() for w in words))


class Helpers(unittest.TestCase):
    def test_split_gloss(self):
        d, ex = split_gloss('a domestic animal; "the dog barked all night"; "a dog\'s life"')
        self.assertEqual(d, "a domestic animal")
        self.assertEqual(ex, ["the dog barked all night", "a dog's life"])

    def test_respell(self):
        self.assertEqual(respell("B AH0 N AE1 N AH0"), "buh NA nuh")


if __name__ == "__main__":
    unittest.main()
