import os
import tempfile
import unittest

from helpers import lexicon
from fun_with_language import tools
from fun_with_language.mixedup import GROUPS, MixedUp, parse
from fun_with_language.spelling import Speller


class WordsInText(unittest.TestCase):
    def test_word_at(self):
        text = "a dog, barks loudly. don't"
        self.assertEqual(tools.word_at(text, 3), "dog")
        self.assertEqual(tools.word_at(text, 5), "dog")    # just after it
        self.assertEqual(tools.word_at(text, 0), "a")
        self.assertEqual(tools.word_at(text, 24), "don't")
        self.assertEqual(tools.word_at("1. 2.", 1), "")

    def test_words_in(self):
        self.assertEqual(tools.words_in("The dog. the Dog chased don't 12 x"),
                         ["the", "dog", "chased", "don't"])


class MyWordList(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, "fun-with-language", "my-words.json")

    def tearDown(self):
        self.dir.cleanup()

    def test_add_remove_clear(self):
        m = tools.MyWords(self.path)
        self.assertTrue(m.add("planet"))
        self.assertTrue(m.add("  Chase "))      # names too
        self.assertFalse(m.add("PLANET"))       # already there
        self.assertFalse(m.add(" "))
        self.assertEqual(tools.MyWords(self.path).words(), ["planet", "Chase"])
        self.assertEqual(m.game_words(), ["planet", "chase"])
        self.assertTrue(m.remove("chase"))
        self.assertEqual(m.words(), ["planet"])
        m.clear()
        self.assertEqual(tools.MyWords(self.path).words(), [])

    def test_split_and_join(self):
        m = tools.MyWords(self.path)
        self.assertFalse(m.split())  # one word is too few
        for w in ("a", "b", "c", "d", "e"):
            m.add(w)
        self.assertTrue(m.split())
        self.assertTrue(m.is_split)
        self.assertEqual(m.words(0), ["a", "b", "c"])
        self.assertEqual(m.words(1), ["d", "e"])
        m.add("f", 1)
        again = tools.MyWords(self.path)
        self.assertEqual(again.words(1), ["d", "e", "f"])
        self.assertTrue(again.join())
        self.assertFalse(again.is_split)
        self.assertEqual(tools.MyWords(self.path).words(), ["a", "b", "c", "d", "e", "f"])

    def test_bad_file(self):
        os.makedirs(os.path.dirname(self.path))
        with open(self.path, "w") as f:
            f.write("not json")
        self.assertEqual(tools.MyWords(self.path).words(), [])

    def test_default_place(self):
        old = os.environ.get("XDG_DATA_HOME")
        os.environ["XDG_DATA_HOME"] = "/nonexistent-data"
        try:
            self.assertEqual(tools.MyWords().path, "/nonexistent-data/fun-with-language/my-words.json")
            self.assertEqual(tools.RecentWords().path, "/nonexistent-data/fun-with-language/recent.json")
        finally:
            if old is None:
                del os.environ["XDG_DATA_HOME"]
            else:
                os.environ["XDG_DATA_HOME"] = old


class Recent(unittest.TestCase):
    def test_newest_first_fifty(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "recent.json")
            r = tools.RecentWords(path)
            for n in range(60):
                r.add("word%d" % n)
            r.add("word55")
            again = tools.RecentWords(path)
            self.assertEqual(len(again.words), 50)
            self.assertEqual(again.words[:2], ["word55", "word59"])
            again.clear()
            self.assertEqual(tools.RecentWords(path).words, [])


class WithWords(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lex = lexicon()
        cls.ok = Speller(cls.lex).is_correct

    def forms(self, word):
        return dict(tools.word_forms(self.lex, word, self.ok)[1])

    def test_word_forms(self):
        self.assertEqual(self.forms("run")["v"], ["run", "runs", "ran", "running"])
        self.assertEqual(self.forms("ran")["v"], ["run", "runs", "ran", "running"])
        self.assertEqual(self.forms("walk")["v"], ["walk", "walks", "walked", "walking"])
        self.assertEqual(self.forms("stop")["v"], ["stop", "stops", "stopped", "stopping"])
        self.assertEqual(self.forms("try")["v"], ["try", "tries", "tried", "trying"])
        self.assertEqual(self.forms("goose")["n"], ["goose", "geese"])
        self.assertEqual(self.forms("box")["n"], ["box", "boxes"])
        self.assertEqual(self.forms("baby")["n"], ["baby", "babies"])
        self.assertEqual(self.forms("good")["a"], ["good", "better", "best"])
        self.assertEqual(self.forms("big")["a"], ["big", "bigger", "biggest"])
        self.assertEqual(self.forms("happy")["a"], ["happy", "happier", "happiest"])
        self.assertIn("went", self.forms("go")["v"])
        self.assertEqual(tools.forms_text(self.lex, "planet", self.ok), "As a noun: planet, planets.")

    def test_split_points(self):
        self.assertEqual(tools.split_points("phonetic"), "pho-net-ic")
        self.assertEqual(tools.split_points("running"), "run-ning")
        self.assertEqual(tools.split_points("cat"), "")

    def test_sound_by_sound(self):
        sounds = tools.sounds_of(self.lex, "wet")
        self.assertEqual([s.shown() for s in sounds],
                         ["w, as in wet", "e, as in bed, said strongest", "t, as in top"])
        self.assertEqual(sounds[0].spoken(), "wuh, as in wet")
        self.assertEqual(tools.sounds_of(self.lex, "qzxv"), [])
        # Every sound of the dictionary has an example word.
        for (phones,) in self.lex.db.execute("SELECT DISTINCT phones FROM pron LIMIT 3000"):
            for p in phones.split():
                self.assertIn(p.rstrip("012"), tools.PHONEMES)

    def test_wildcard(self):
        self.assertIn("cat", self.lex.wildcard("c?t"))
        self.assertTrue(all(len(w) == 3 for w in self.lex.wildcard("c?t")))
        end = self.lex.wildcard("*tion", 50)
        self.assertTrue(end and all(w.endswith("tion") for w in end))
        self.assertIn("unbelievable", self.lex.wildcard("un*able"))
        self.assertTrue(all(w.startswith("pre") for w in self.lex.wildcard("pre*", 50)))
        self.assertIn("button", self.lex.wildcard("*tt*", 2000))
        self.assertEqual(self.lex.wildcard("ab[c]"), [])
        self.assertEqual(self.lex.wildcard("*"), [])

    def test_homophones(self):
        self.assertEqual(sorted(self.lex.homophones("their")), ["there", "they're"])
        self.assertIn("flower", self.lex.homophones("flour"))
        self.assertNotIn("disk", self.lex.homophones("disc"))

    def test_family(self):
        groups = self.lex.family("apple")
        words = [w for _, ws in groups for w in ws]
        self.assertIn("pear", words)
        self.assertNotIn("apple", words)
        self.assertEqual(self.lex.family("qzxv"), [])


class MixedUpWords(unittest.TestCase):
    def test_written_list(self):
        self.assertGreaterEqual(len(GROUPS), 100)
        for g in GROUPS:
            self.assertGreaterEqual(len(g.entries), 2, g.name())
            for e in g.entries:
                self.assertTrue(e.meaning and e.example, e.word)

    def test_parse(self):
        groups = parse("a: one | A one.\nb: two | A two.\ntip: Mind them.\n\nlonely: alone | x")
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0].name(), "a or b")
        self.assertIn("Tip: Mind them.", groups[0].text())

    def test_find(self):
        m = MixedUp(lexicon())
        self.assertEqual(m.find("effect")[0].name(), "affect or effect")
        self.assertEqual(m.others("their"), ["there", "they're"])
        self.assertIn("they're: short for they are", m.find("THEIR")[0].text())
        beach = m.find("beach")
        self.assertTrue(beach and beach[0].sound_alike)
        self.assertIn("These words sound the same", beach[0].text())
        self.assertEqual(m.find("qzxv"), [])
        names = m.all_names()
        self.assertGreater(len(names), len(GROUPS))
        self.assertTrue(m.group(names[-1][1]).text())


if __name__ == "__main__":
    unittest.main()
