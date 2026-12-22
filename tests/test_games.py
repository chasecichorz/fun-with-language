import os
import random
import tempfile
import unittest

from helpers import lexicon
from fun_with_language import games
from fun_with_language.games import (GAMES, Anagrams, Hangman, Jumble, LetterRace, Scores,
                                     SpellingBee, WordBuilder, WordQuiz)


class FakeLexicon:
    """Just enough of a lexicon for exact game tests."""

    WORDS = {"cat", "act", "tac", "dog", "god", "planet", "plan", "plant", "lane", "late",
             "tale", "net", "ant", "pen", "apple", "bat", "ball", "banana", "bee", "listen",
             "silent", "enlist", "tinsel", "sun", "sand", "seven"}

    def __init__(self, word="cat"):
        self.word = word

    def pick_word(self, rng, lo, hi, freq=0):
        return self.word

    def is_word(self, w):
        return w in self.WORDS

    def anagrams(self, w):
        return sorted(x for x in self.WORDS if sorted(x) == sorted(w) and x != w)

    def words_from_letters(self, letters, min_len=3, min_freq=0):
        out = []
        for w in self.WORDS:
            pool = list(letters)
            ok = len(w) >= min_len
            for c in w:
                if c in pool:
                    pool.remove(c)
                else:
                    ok = False
            if ok:
                out.append(w)
        return out

    def gloss_for_quiz(self, w):
        return "n", "the meaning of %s" % w

    def sound_it_out(self, w):
        return "KAT"


class HangmanTests(unittest.TestCase):
    def test_win_by_letters(self):
        g = Hangman(FakeLexicon("cat"), "easy", random.Random(1))
        r = g.start()
        self.assertIn("3 letters", r.text)
        self.assertEqual(g.answer("c").sound, "right")
        self.assertIn("blank", g.prompt())
        self.assertEqual(g.answer("c").sound, "bump")
        self.assertEqual(g.answer("z").sound, "wrong")
        g.answer("a")
        r = g.answer("t")
        self.assertTrue(r.round_over)
        self.assertEqual(r.sound, "win")
        self.assertEqual(g.score, 5 + 2 * (8 - 1))
        self.assertEqual(g.round, 2)

    def test_lose(self):
        g = Hangman(FakeLexicon("cat"), "hard", random.Random(1))
        g.start()
        for ch in "bdefg":
            r = g.answer(ch)
        self.assertTrue(r.round_over)
        self.assertIn("The word was cat", r.text)
        self.assertEqual(g.score, 0)

    def test_whole_word_and_game_over(self):
        g = Hangman(FakeLexicon("cat"), "medium", random.Random(1))
        g.start()
        for _ in range(g.rounds):
            r = g.answer("cat")
        self.assertTrue(r.game_over)
        self.assertTrue(g.over)
        self.assertIn("Game over", r.text)


class JumbleTests(unittest.TestCase):
    def test_scrambled_and_solved(self):
        g = Jumble(FakeLexicon("planet"), "easy", random.Random(3))
        g.start()
        self.assertNotEqual(g.mixed, "planet")
        self.assertEqual(sorted(g.mixed), sorted("planet"))
        self.assertEqual(g.answer("plante").sound, "wrong")
        self.assertIn("meaning of planet", g.answer("?").text)
        self.assertIn("P", g.answer("?").text)
        r = g.answer("planet")
        self.assertEqual(r.sound, "right")
        self.assertEqual(g.score, 12 - 4)

    def test_skip(self):
        g = Jumble(FakeLexicon("planet"), "easy", random.Random(3))
        g.start()
        r = g.answer("-")
        self.assertIn("was planet", r.text)
        self.assertEqual(g.score, 0)


class AnagramTests(unittest.TestCase):
    def test_find_all(self):
        g = Anagrams(FakeLexicon("listen"), "easy", random.Random(1))
        g.start()
        self.assertEqual(sorted(g.answers), ["enlist", "silent", "tinsel"])
        self.assertEqual(g.answer("listen").sound, "bump")
        self.assertEqual(g.answer("tinsels").sound, "wrong")
        self.assertEqual(g.answer("silent").sound, "right")
        self.assertEqual(g.answer("silent").sound, "bump")
        g.answer("enlist")
        r = g.answer("tinsel")
        self.assertTrue(r.round_over)
        self.assertEqual(g.score, 90)

    def test_give_up_lists_missed(self):
        g = Anagrams(FakeLexicon("listen"), "easy", random.Random(1))
        g.start()
        r = g.answer("-")
        self.assertIn("enlist", r.text)


class BuilderTests(unittest.TestCase):
    def test_build(self):
        g = WordBuilder(FakeLexicon("planet"), "easy", random.Random(2))
        g.start()
        self.assertEqual(sorted(g.letters), sorted("planet"))
        self.assertEqual(g.answer("plan").sound, "right")
        self.assertEqual(g.score, 2)
        self.assertEqual(g.answer("plan").sound, "bump")
        self.assertEqual(g.answer("pp").sound, "bump")
        self.assertEqual(g.answer("apple").sound, "wrong")  # two p's, only one given
        self.assertEqual(g.answer("planet").sound, "win")
        self.assertEqual(g.score, 2 + 6 + 10)
        r = g.answer("-")
        self.assertTrue(r.round_over)


class BeeTests(unittest.TestCase):
    def test_spell(self):
        g = SpellingBee(FakeLexicon("seven"), "easy", random.Random(1))
        r = g.start()
        self.assertEqual(r.speak_word, "seven")
        self.assertNotIn("seven", r.text.replace("meaning of seven", ""))
        self.assertEqual(g.answer("sevin").speak_word, "seven")
        r = g.answer("seven")
        self.assertEqual(r.sound, "right")
        self.assertEqual(g.score, 1 * (1 + 5 // 4))

    def test_two_tries(self):
        g = SpellingBee(FakeLexicon("seven"), "easy", random.Random(1))
        g.start()
        g.answer("sevin")
        r = g.answer("sevun")
        self.assertTrue(r.round_over)
        self.assertIn("S, E, V, E, N", r.text)


class QuizTests(unittest.TestCase):
    def test_quiz(self):
        lex = lexicon()
        g = WordQuiz(lex, "easy", random.Random(5))
        g.start()
        self.assertEqual(len(g.choices), 4)
        self.assertEqual(len(set(g.choices)), 4)
        self.assertIn(g.correct, g.choices)
        self.assertEqual(g.answer("9").sound, "bump")
        right = g.choices.index(g.correct) + 1
        self.assertEqual(g.answer(str(right)).sound, "right")
        self.assertEqual(g.score, 10)
        wrong = 1 if g.choices.index(g.correct) != 0 else 2
        r = g.answer(str(wrong))
        self.assertEqual(r.sound, "wrong")
        self.assertIn("means", r.text)


class RaceTests(unittest.TestCase):
    def test_race(self):
        now = [100.0]
        g = LetterRace(FakeLexicon(), "medium", random.Random(1), clock=lambda: now[0])
        g.letter = None
        g.start()
        g.letter = "s"
        self.assertEqual(g.time_left(), 60)
        self.assertEqual(g.answer("sun").sound, "right")
        self.assertEqual(g.answer("sun").sound, "bump")
        self.assertEqual(g.answer("cat").sound, "wrong")
        self.assertEqual(g.answer("sxq").sound, "wrong")
        self.assertEqual(g.answer("seven").sound, "right")
        self.assertEqual(g.score, 1 + 3)
        now[0] += 61
        r = g.answer("sand")
        self.assertTrue(r.game_over)
        self.assertEqual(g.score, 4)


class RealWords(unittest.TestCase):
    """Every game, every level, with the real word index."""

    def test_all_games_start(self):
        lex = lexicon()
        for cls in GAMES:
            for level in games.LEVELS:
                g = cls(lex, level, random.Random(7))
                r = g.start()
                self.assertTrue(r.text, cls.name)
                self.assertTrue(g.prompt(), cls.name)
                r = g.answer("zzzz")
                self.assertTrue(r.text)


class ScoreTests(unittest.TestCase):
    def test_best_scores_saved(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "fun-with-language", "scores.json")
            s = Scores(path)
            self.assertEqual(s.get("hangman", "easy"), 0)
            self.assertTrue(s.offer("hangman", "easy", 20))
            self.assertFalse(s.offer("hangman", "easy", 10))
            self.assertTrue(s.offer("hangman", "hard", 5))
            again = Scores(path)
            self.assertEqual(again.get("hangman", "easy"), 20)
            self.assertEqual(again.get("hangman", "hard"), 5)

    def test_default_place(self):
        old = os.environ.get("XDG_DATA_HOME")
        os.environ["XDG_DATA_HOME"] = "/nonexistent-data"
        try:
            self.assertEqual(Scores().path, "/nonexistent-data/fun-with-language/scores.json")
        finally:
            if old is None:
                del os.environ["XDG_DATA_HOME"]
            else:
                os.environ["XDG_DATA_HOME"] = old


if __name__ == "__main__":
    unittest.main()
