import os
import random
import tempfile
import unittest

from helpers import lexicon
from fun_with_language import games
from fun_with_language.games import (GAMES, Anagrams, Deduction, Flashcards, GrammarQuiz, Hangman,
                                     Jumble, KeyboardWizard, LetterRace, Letris, MemoryChallenge,
                                     Scores, SpellingBee, WordBlaster, WordBuilder, WordDeduction,
                                     WordQuiz, WordTrain)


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

    def common_words(self, lo=3, hi=12, freq=0):
        return sorted(w for w in self.WORDS if lo <= len(w) <= hi)

    def define(self, w):
        class M:
            definition = "the meaning of %s" % w
        return (w, {"n": [M()]}) if w in self.WORDS else (None, {})


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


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


class AnagramSomeLetters(unittest.TestCase):
    def test_some_of_the_letters(self):
        g = Anagrams(FakeLexicon("planet"), "easy", random.Random(1), options={"some_letters": True})
        r = g.start()
        self.assertIn("some or all of the letters", r.text)
        self.assertIn("plan", g.answers)
        self.assertEqual(g.answer("plan").sound, "right")
        self.assertEqual(g.answer("pa").sound, "bump")
        self.assertEqual(g.answer("apple").sound, "wrong")


class MyWordsSource(unittest.TestCase):
    def test_games_use_my_words_and_length(self):
        g = Hangman(FakeLexicon("cat"), "easy", random.Random(1), words=["Banana", "two words", "Josh"])
        g.start()
        self.assertIn(g.word, ("banana", "josh"))
        g = Hangman(FakeLexicon("cat"), "easy", random.Random(1), words=["banana", "josh"], length=4)
        g.start()
        self.assertEqual(g.word, "josh")

    def test_falls_back_to_the_level(self):
        g = Hangman(FakeLexicon("cat"), "easy", random.Random(1), words=["x y"])
        g.start()
        self.assertEqual(g.word, "cat")


class DeductionTests(unittest.TestCase):
    def test_scoring(self):
        self.assertEqual(Deduction.score_guess("plan", "plan"), (4, 0))
        self.assertEqual(Deduction.score_guess("plan", "lane"), (0, 3))
        self.assertEqual(Deduction.score_guess("apple", "paper"), (1, 3))
        self.assertEqual(Deduction.score_guess("cat", "dog"), (0, 0))

    def test_round(self):
        g = Deduction(FakeLexicon("lane"), "easy", random.Random(1))
        g.start()
        self.assertEqual(g.answer("cat").sound, "bump")       # wrong length
        self.assertEqual(g.answer("qqqq").sound, "bump")      # not a word, no try lost
        self.assertEqual(g.tries, 12)
        r = g.answer("tale")
        self.assertIn("2 right and in the right place, 1 right but in the wrong place", r.text)
        self.assertEqual(g.tries, 11)
        self.assertIn("tale, 2 and 1", g.prompt())
        r = g.answer("lane")
        self.assertTrue(r.round_over)
        self.assertEqual(g.score, 10 + 3 * 10)


class WordDeductionTests(unittest.TestCase):
    def test_letters_and_clues(self):
        g = WordDeduction(FakeLexicon("dog"), "easy", random.Random(1))
        r = g.start()
        self.assertIn("It means: the meaning of dog", r.text)
        self.assertIn("Letter 1 of 3 is a consonant", r.text)
        r = g.answer("m")
        self.assertIn("comes before M", r.text)
        r = g.answer("a")
        self.assertIn("comes after A, from B to L", r.text)
        self.assertEqual(g.answer("d").sound, "right")
        self.assertIn("a vowel", g.prompt())
        r = g.answer("dog")
        self.assertTrue(r.round_over)
        self.assertGreater(g.score, 0)

    def test_lose(self):
        g = WordDeduction(FakeLexicon("dog"), "hard", random.Random(1))
        g.start()
        for _ in range(g.allowed):
            r = g.answer("z")
        self.assertTrue(r.round_over)
        self.assertIn("was dog", r.text)


class FlashcardTests(unittest.TestCase):
    def test_cards(self):
        g = Flashcards(FakeLexicon("seven"), "easy", random.Random(1), words=["cat", "dog"])
        r = g.start()
        self.assertEqual(len(g.deck) + 1, 2)
        first = g.word
        r = g.answer("")
        self.assertIn("the meaning of %s" % first, r.text)
        self.assertEqual(g.answer("maybe").sound, "bump")
        r = g.answer("n")
        self.assertIn("comes back", r.text)
        g.answer("")
        g.answer("y")       # the second card
        self.assertEqual(g.word, first)  # the missed card again
        g.answer("")
        r = g.answer("y")
        self.assertTrue(r.game_over)
        self.assertIn("You knew 2 of 2", r.text)
        self.assertEqual(g.score, 15)

    def test_unknown_word(self):
        g = Flashcards(FakeLexicon("seven"), "easy", random.Random(1), words=["Zork"])
        g.start()
        self.assertIn("not in the dictionary", g.answer("").text)


class LetrisTests(unittest.TestCase):
    def test_letters_fall_and_words_clear(self):
        clock = Clock()
        g = Letris(FakeLexicon(), "easy", random.Random(2), clock=clock)
        r = g.start()
        self.assertIn("Letters waiting", r.text)
        self.assertEqual(len(g.pile), 5)
        self.assertIsNone(g.tick())
        clock.t += 10.5
        r = g.tick()
        self.assertEqual(r.sound, "drop")
        self.assertEqual(len(g.pile), 6)
        g.pile = list("catxyz")
        self.assertEqual(g.answer("ca").sound, "bump")
        self.assertEqual(g.answer("dog").sound, "wrong")
        self.assertEqual(g.answer("tac").sound, "right")
        self.assertEqual(sorted(g.pile), list("xyz"))
        self.assertEqual(g.score, 3)
        self.assertIn("X, Y, Z", g.prompt())

    def test_pause_and_overflow(self):
        clock = Clock()
        g = Letris(FakeLexicon(), "hard", random.Random(2), clock=clock)
        g.start()
        g.pause()
        clock.t += 100
        self.assertIsNone(g.tick())
        self.assertIn("Paused", g.answer("cat").text)
        g.pause()
        r = None
        for _ in range(20):
            clock.t += 5
            r = g.tick() or r
            if g.over:
                break
        self.assertTrue(r.game_over)
        self.assertIn("pile is full", r.text)


class BlasterTests(unittest.TestCase):
    def test_blast_and_land(self):
        clock = Clock()
        g = WordBlaster(FakeLexicon("ball"), "easy", random.Random(1), clock=clock)
        g.start()
        self.assertIsNone(g.tick())
        self.assertEqual(g.answer("ball").sound, "bump")  # nothing yet
        clock.t += 4
        r = g.tick()
        self.assertIn("Word 1: ball", r.text)
        self.assertEqual(g.answer("bal").sound, "wrong")
        clock.t += 2
        r = g.answer("ball")
        self.assertEqual(r.sound, "blast")
        self.assertEqual(g.score, 5 + 10)
        clock.t += 3
        g.tick()
        clock.t += 9.5
        self.assertEqual(g.tick().sound, "tick")
        clock.t += 3
        r = g.tick()
        self.assertEqual(r.sound, "land")
        self.assertEqual(g.lives, 2)


class TrainTests(unittest.TestCase):
    def test_chain(self):
        g = WordTrain(FakeLexicon(), "easy", random.Random(1))
        r = g.start()
        first = g.last
        self.assertIn("I start: %s" % first, r.text)
        letter = first[-1]
        good = [w for w in FakeLexicon.WORDS if w.startswith(letter) and w != first]
        self.assertEqual(g.answer("zzz" if letter != "z" else "aaa").sound, "wrong")
        if good:
            r = g.answer(good[0])
            self.assertIn(r.sound, ("right", "win"))
            self.assertGreater(g.score, 0)
        r = g.answer("-")
        self.assertTrue(r.game_over)

    def test_three_misses(self):
        g = WordTrain(FakeLexicon(), "easy", random.Random(1))
        g.start()
        bad = "q" if g.letter() != "q" else "x"
        for _ in range(3):
            r = g.answer(bad + "zzz")
        self.assertTrue(r.game_over)


class MemoryTests(unittest.TestCase):
    def test_grows(self):
        g = MemoryChallenge(FakeLexicon(), "easy", random.Random(1))
        r = g.start()
        self.assertEqual(len(g.items), 3)
        self.assertTrue(r.hidden)
        self.assertNotIn(g.items[0].upper() + ",", r.text)  # never shown
        self.assertEqual(g.repeat_hidden(), r.hidden)
        r = g.answer(" ".join(g.items).upper())
        self.assertEqual(r.sound, "right")
        self.assertEqual(len(g.items), 4)
        self.assertEqual(g.score, 3)
        r = g.answer("qqqqqqq")
        self.assertEqual(r.sound, "wrong")
        self.assertEqual(g.lives, 2)

    def test_words_on_hard(self):
        g = MemoryChallenge(FakeLexicon("sun"), "hard", random.Random(1), words=["cat", "dog", "sun"])
        g.start()
        self.assertTrue(all(w in ("cat", "dog", "sun") for w in g.items))
        self.assertIsNone(g.repeat_hidden())
        self.assertEqual(g.answer(", ".join(g.items)).sound, "right")


class KeyboardTests(unittest.TestCase):
    def test_accuracy_and_speed(self):
        clock = Clock()
        g = KeyboardWizard(FakeLexicon("planet"), "medium", random.Random(1), clock=clock)
        g.start()
        self.assertEqual(g.target, "planet")
        clock.t += 6  # 6 letters in 6 seconds: 12 words a minute
        r = g.answer("planet")
        self.assertIn("Right! 12 words a minute", r.text)
        clock.t += 3
        r = g.answer("plant")
        self.assertIn("83 percent right", r.text)

    def test_letters_and_end(self):
        g = KeyboardWizard(FakeLexicon(), "easy", random.Random(1), clock=Clock())
        g.start()
        for _ in range(g.rounds):
            r = g.answer(g.target)
        self.assertTrue(r.game_over)
        self.assertIn("Accuracy 100 percent", r.text)


class GrammarQuizTests(unittest.TestCase):
    def test_quiz(self):
        for level in games.LEVELS:
            g = GrammarQuiz(None, level, random.Random(1))
            g.start()
            self.assertEqual(g.rounds, 10)
            self.assertEqual(g.answer("7").sound, "bump")
            right = g.q[4]
            self.assertEqual(g.answer(str(right)).sound, "right")
            wrong = 1 if g.q[4] != 1 else 2
            self.assertEqual(g.answer(str(wrong)).sound, "wrong")
            self.assertEqual(g.score, 10)


class TimedLetterRace(unittest.TestCase):
    def test_pause_stops_the_clock(self):
        clock = Clock()
        g = LetterRace(FakeLexicon(), "medium", random.Random(1), clock=clock)
        g.start()
        g.pause()
        clock.t += 500
        self.assertEqual(g.time_left(), 60)
        g.pause()
        clock.t += 30
        self.assertEqual(g.tick().text, "30 seconds left.")
        clock.t += 31
        self.assertTrue(g.tick().game_over)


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
                g.tick()
                for words in (["Chase", "planet", "listen"], []):
                    g = cls(lex, level, random.Random(7), words=words, length=5,
                            options={"some_letters": True})
                    self.assertTrue(g.start().text, cls.name)
                    self.assertTrue(g.answer("?").text, cls.name)

    def test_games_menu_letters(self):
        from fun_with_language.grammar import QUESTIONS, TOPICS
        self.assertEqual(len(GAMES), 16)
        self.assertEqual(len({g.key for g in GAMES}), 16)
        topics = {t for t, _ in TOPICS}
        self.assertEqual({q[1] for q in QUESTIONS}, topics)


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
