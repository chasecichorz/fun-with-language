# Fun with Language: the word games, without any windows (so they can be
# tested by themselves). Each game gives back plain sentences; the window
# shows them, and speaks them when speech is on.
#
# Copyright (C) 2026 Chase and the Sona team. GPL-3.0-or-later.

import json
import os
import random
import re
import time

from .grammar import QUESTIONS
from .speech import spelled_spoken

LEVELS = ["easy", "medium", "hard"]
LEVEL_NAMES = {"easy": "Easy", "medium": "Medium", "hard": "Hard"}

# (shortest, longest, how common at least) for each level.
WORD_SIZES = {"easy": (3, 5, 20), "medium": (5, 7, 5), "hard": (7, 11, 1)}


def data_dir():
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "fun-with-language")


class Scores:
    """Best scores, kept in ~/.local/share/fun-with-language/scores.json."""

    def __init__(self, path=None):
        self.path = path or os.path.join(data_dir(), "scores.json")
        try:
            with open(self.path, encoding="utf-8") as f:
                self.best = json.load(f)
            if not isinstance(self.best, dict):
                self.best = {}
        except (OSError, ValueError):
            self.best = {}

    def get(self, game, level):
        return int(self.best.get(game, {}).get(level, 0))

    def offer(self, game, level, score):
        """Keeps the score if it is a new best. Returns True if it was."""
        if score <= self.get(game, level):
            return False
        self.best.setdefault(game, {})[level] = int(score)
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".new"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.best, f, indent=1, sort_keys=True)
        os.replace(tmp, self.path)
        return True


class Result:
    """What a move did: the sentence to show, the sound to play, and
    whether the round or the game is over."""

    def __init__(self, text, sound=None, round_over=False, game_over=False, speak_word=None, hidden=None):
        self.text = text
        self.sound = sound
        self.round_over = round_over
        self.game_over = game_over
        self.speak_word = speak_word
        # Said aloud but never shown (the Spelling Bee's word, the Memory
        # Challenge's string).
        self.hidden = hidden or ("The word is: %s." % speak_word if speak_word else None)

    def __repr__(self):
        return "Result(%r, %r)" % (self.text, self.sound)


class Game:
    key = ""
    name = ""
    rounds = 5
    help = ""
    input_label = "Your answer"
    timed = False      # True: the window calls tick() a few times a second
    uses_words = True  # False: My words and the word length do not apply

    def __init__(self, lexicon, level="easy", rng=None, words=None, length=0, options=None,
                 clock=time.monotonic):
        """words: your own words to use instead of the level's (My Word
        List); length: only words this long (0 for the level's own)."""
        self.lex = lexicon
        self.level = level
        self.rng = rng or random.Random()
        self.my_words = [w.lower() for w in (words or []) if w.isalpha()]
        self.length = int(length or 0)
        self.options = options or {}
        self.clock = clock
        self.score = 0
        self.round = 0
        self.over = False
        self.used = set()
        self.paused_at = None
        self.paused_total = 0.0

    def sizes(self):
        lo, hi, freq = WORD_SIZES[self.level]
        if self.length:
            lo = hi = self.length
        return lo, hi, freq

    def level_word(self, test=None):
        """A word from the word index for the level (and length)."""
        lo, hi, freq = self.sizes()
        w = None
        for n in range(400):
            w = self.lex.pick_word(self.rng, lo, hi, freq)
            if (w not in self.used or n > 20) and (test is None or test(w)):
                break
        self.used.add(w)
        return w

    def word_for_level(self, test=None):
        """A word for a round: from My words when they are chosen and one
        fits, otherwise from the level."""
        if self.my_words:
            cands = [w for w in self.my_words if (not self.length or len(w) == self.length)
                     and (test is None or test(w))]
            if cands:
                fresh = [w for w in cands if w not in self.used] or cands
                w = self.rng.choice(fresh)
                self.used.add(w)
                return w
        return self.level_word(test)

    # Timed games ---------------------------------------------------------
    def now(self):
        """Game time in seconds: the clock, less the time spent paused."""
        t = self.paused_at if self.paused_at is not None else self.clock()
        return t - self.paused_total

    @property
    def paused(self):
        return self.paused_at is not None

    def pause(self):
        """Pauses a timed game, or lets it go on."""
        if not self.timed or self.over:
            return Result("This game has no clock.")
        if self.paused_at is None:
            self.paused_at = self.clock()
            return Result("Paused. Press Alt+P to go on.", "bump")
        self.paused_total += self.clock() - self.paused_at
        self.paused_at = None
        return Result("Going on. " + self.prompt(), "start")

    def tick(self):
        """News from the clock, or None."""
        return None

    def repeat_hidden(self):
        """What the repeat key says aloud without showing it, or None."""
        return None

    def start(self):
        """Starts the first round; returns a Result with the opening words."""
        return self.next_round()

    def next_round(self):
        raise NotImplementedError

    def prompt(self):
        """What the round asks, said again by the repeat key."""
        return ""

    def answer(self, text):
        raise NotImplementedError

    def finish_text(self):
        return "Game over. Your score is %d." % self.score

    def _after_round(self, text, sound):
        if self.round >= self.rounds:
            self.over = True
            return Result(text + " " + self.finish_text(), sound, True, True)
        nxt = self.next_round()
        return Result(text + " " + nxt.text, sound, True, False, nxt.speak_word)


class Hangman(Game):
    key = "hangman"
    name = "Hangman"
    rounds = 3
    input_label = "Guess a letter or the whole word"
    help = ("Guess the hidden word one letter at a time. Type a letter and press Enter. "
            "You may also type the whole word. Too many wrong guesses and the round is lost.")
    MISSES = {"easy": 8, "medium": 6, "hard": 5}

    def next_round(self):
        self.round += 1
        self.word = self.word_for_level()
        self.guessed = set()
        self.misses = 0
        self.allowed = self.MISSES[self.level]
        return Result("Round %d. The word has %d letters. %s" % (self.round, len(self.word), self.pattern_text()))

    def pattern(self):
        return " ".join(c if c in self.guessed else "_" for c in self.word)

    def pattern_text(self):
        parts = [c if c in self.guessed else "blank" for c in self.word]
        return "The word: " + ", ".join(parts) + "."

    def prompt(self):
        return "%s Wrong guesses left: %d." % (self.pattern_text(), self.allowed - self.misses)

    def answer(self, text):
        guess = text.strip().lower()
        if not guess or not guess.isalpha():
            return Result("Type a letter, or the whole word.")
        if len(guess) > 1:
            if guess == self.word:
                points = 10 + 2 * (self.allowed - self.misses)
                self.score += points
                return self._after_round("Yes! The word is %s. %d points." % (self.word, points), "win")
            self.misses += 1
            if self.misses >= self.allowed:
                return self._after_round("No. The word was %s." % self.word, "lose")
            return Result("No, it is not %s. Wrong guesses left: %d." % (guess, self.allowed - self.misses), "wrong")
        if guess in self.guessed:
            return Result("You already tried %s." % guess.upper(), "bump")
        self.guessed.add(guess)
        if guess in self.word:
            n = self.word.count(guess)
            if all(c in self.guessed for c in self.word):
                points = 5 + 2 * (self.allowed - self.misses)
                self.score += points
                return self._after_round("Yes! You found %s. %d points." % (self.word, points), "win")
            return Result("Yes, %d %s. %s" % (n, guess.upper(), self.pattern_text()), "right")
        self.misses += 1
        if self.misses >= self.allowed:
            return self._after_round("No %s. The word was %s." % (guess.upper(), self.word), "lose")
        return Result("No %s. Wrong guesses left: %d." % (guess.upper(), self.allowed - self.misses), "wrong")


def scramble(rng, word):
    letters = list(word)
    for _ in range(20):
        rng.shuffle(letters)
        if "".join(letters) != word:
            break
    return "".join(letters)


class Jumble(Game):
    key = "jumble"
    name = "Jumble"
    rounds = 5
    input_label = "The word"
    help = ("The letters of a word are mixed up. Type the word they spell and press Enter. "
            "Type a question mark for a hint, or a single dash to skip.")

    def next_round(self):
        self.round += 1
        self.word = self.word_for_level()
        self.mixed = scramble(self.rng, self.word)
        self.hints = 0
        return Result("Round %d. %s" % (self.round, self.prompt()))

    def prompt(self):
        return "Unscramble: %s." % ", ".join(self.mixed.upper())

    def answer(self, text):
        guess = text.strip().lower()
        if guess == "?":
            self.hints += 1
            if self.hints == 1:
                pos, gloss = self.lex.gloss_for_quiz(self.word)
                if gloss:
                    return Result("Hint: it means %s." % gloss, "hint")
            shown = self.word[: min(self.hints, len(self.word) - 1)]
            return Result("Hint: it starts with %s." % ", ".join(shown.upper()), "hint")
        if guess == "-":
            return self._after_round("Skipped. The word was %s." % self.word, "lose")
        if not guess:
            return Result(self.prompt())
        if guess == self.word or (sorted(guess) == sorted(self.word) and self.lex.is_word(guess)
                                  and guess in self.lex.anagrams(self.word)):
            points = max(1, len(self.word) * 2 - self.hints * 2)
            self.score += points
            return self._after_round("Right! %s. %d points." % (guess, points), "right")
        return Result("Not quite. Try again.", "wrong")


class Anagrams(Game):
    key = "anagrams"
    name = "Anagrams"
    rounds = 4
    input_label = "An anagram"
    help = ("You get a word. Find other words that use exactly the same letters. "
            "Type one and press Enter. Type a single dash when you have found all you can. "
            "With Anagrams from some of the letters chosen in the Games menu, words made from part "
            "of the letters count too.")

    @property
    def some(self):
        """Some of the letters: words made from part of the letters count too."""
        return bool(self.options.get("some_letters"))

    def answers_for(self, w):
        if self.some:
            return [a for a in self.lex.words_from_letters(w, 3, 1) if a != w and a.isalpha()][:60]
        return [a for a in self.lex.anagrams(w) if a.isalpha() and a.islower()]

    def next_round(self):
        self.round += 1
        lo, hi, freq = self.sizes()
        lo = max(lo, 3)
        w, ans = None, []
        if self.my_words:
            mine = [m for m in self.my_words if len(m) >= 3 and self.answers_for(m)]
            if mine:
                w = self.word_for_level(lambda m: m in mine)
                ans = self.answers_for(w)
        if not ans:
            for _ in range(400):
                w = self.lex.pick_word(self.rng, lo, hi, max(1, freq // 2))
                ans = self.answers_for(w)
                if ans and w not in self.used:
                    break
            self.used.add(w)
        self.word, self.answers, self.found = w, ans, []
        return Result("Round %d. %s" % (self.round, self.prompt()))

    def prompt(self):
        left = len(self.answers) - len(self.found)
        if self.some:
            return "Find words made from some or all of the letters of %s. Its letters: %s. %d to find." % (
                self.word, ", ".join(self.word.upper()), left)
        return "Find %d %s of %s. Its letters: %s." % (
            left, "anagram" if left == 1 else "anagrams", self.word, ", ".join(self.word.upper()))

    def fits(self, guess):
        if not self.some:
            return sorted(guess) == sorted(self.word)
        pool = list(self.word)
        for ch in guess:
            if ch not in pool:
                return False
            pool.remove(ch)
        return len(guess) >= 3

    def answer(self, text):
        guess = text.strip().lower()
        if guess == "-":
            missed = [a for a in self.answers if a not in self.found]
            text = "Round over."
            if missed:
                text += " You could also have found: %s." % ", ".join(missed)
            return self._after_round(text, "lose" if missed else "right")
        if guess == self.word:
            return Result("That is the word itself. Find a different one.", "bump")
        if guess in self.found:
            return Result("You already found %s." % guess, "bump")
        if not self.fits(guess):
            if self.some and 0 < len(guess) < 3:
                return Result("Words need three letters or more.", "bump")
            return Result("%s does not use the same letters." % (guess or "That"), "wrong")
        if guess in self.answers or self.lex.is_word(guess):
            self.found.append(guess)
            if guess not in self.answers:
                self.answers.append(guess)
            self.score += 5 * len(guess)
            if len(self.found) == len(self.answers):
                return self._after_round("Yes, %s! You found them all." % guess, "win")
            return Result("Yes, %s! %d to go." % (guess, len(self.answers) - len(self.found)), "right")
        return Result("%s is not in the word list." % guess, "wrong")


class WordBuilder(Game):
    key = "builder"
    name = "Word Builder"
    rounds = 3
    input_label = "A word"
    help = ("You get a set of letters. Build as many words as you can from them, "
            "three letters or longer, using each letter only once. "
            "Longer words score more. Type a single dash to end the round.")
    SIZES = {"easy": (6, 6, 10), "medium": (7, 7, 3), "hard": (8, 9, 1)}

    def next_round(self):
        self.round += 1
        lo, hi, freq = self.SIZES[self.level]
        if self.length:
            lo = hi = max(4, self.length)
        best = None
        mine = [w for w in self.my_words if len(w) >= 4]
        if mine:
            base = self.word_for_level(lambda w: w in mine)
            best = (base, self.lex.words_from_letters(base, 3, 1))
        for _ in range(0 if mine else 12):
            base = self.lex.pick_word(self.rng, lo, hi, freq)
            words = self.lex.words_from_letters(base, 3, 1)
            if best is None or len(words) > len(best[1]):
                best = (base, words)
            if len(words) >= 12:
                break
        self.base, self.possible = best
        self.letters = scramble(self.rng, self.base)
        self.found = []
        return Result("Round %d. %s" % (self.round, self.prompt()))

    def prompt(self):
        return "Your letters: %s. Found %d of at least %d words." % (
            ", ".join(self.letters.upper()), len(self.found), len(self.possible))

    def answer(self, text):
        guess = text.strip().lower()
        if guess == "-":
            longest = sorted([w for w in self.possible if w not in self.found], key=len, reverse=True)[:5]
            text = "Round over. You found %d." % len(self.found)
            if longest:
                text += " Some you missed: %s." % ", ".join(longest)
            return self._after_round(text, "right")
        if len(guess) < 3:
            return Result("Words need three letters or more.", "bump")
        if guess in self.found:
            return Result("You already have %s." % guess, "bump")
        pool = list(self.letters)
        for ch in guess:
            if ch in pool:
                pool.remove(ch)
            else:
                return Result("%s needs letters you do not have." % guess, "wrong")
        if guess in self.possible or self.lex.is_word(guess):
            self.found.append(guess)
            points = {3: 1, 4: 2, 5: 4, 6: 6}.get(len(guess), 10)
            if guess == self.base or len(guess) == len(self.letters):
                points += 10
            self.score += points
            return Result("%s, %d %s." % (guess, points, "point" if points == 1 else "points"),
                          "win" if len(guess) == len(self.letters) else "right")
        return Result("%s is not in the word list." % guess, "wrong")


class SpellingBee(Game):
    key = "bee"
    name = "Spelling Bee"
    rounds = 8
    input_label = "Spelling"
    help = ("A word is said aloud, with its meaning. Type its spelling and press Enter. "
            "The repeat key says the word again. Type a question mark to hear it spelled "
            "in sound parts. You have two tries for each word.")

    def next_round(self):
        self.round += 1
        lo, hi, freq = WORD_SIZES[self.level]
        self.word = self.word_for_level()
        self.tries = 0
        return Result("Word %d of %d. %s" % (self.round, self.rounds, self.prompt()),
                      "start", speak_word=self.word)

    def prompt(self):
        pos, gloss = self.lex.gloss_for_quiz(self.word)
        text = "Spell the word you hear."
        if gloss:
            text += " It means: %s." % gloss
        return text

    def answer(self, text):
        guess = text.strip().lower()
        if guess == "?":
            parts = self.lex.sound_it_out(self.word)
            return Result("Said in parts: %s." % parts if parts else "No parts for this word.",
                          "hint", speak_word=self.word)
        if not guess:
            return Result(self.prompt(), speak_word=self.word)
        if guess == self.word:
            points = (3 if self.tries == 0 else 1) * (1 + len(self.word) // 4)
            self.score += points
            return self._after_round("Correct! %d points." % points, "right")
        self.tries += 1
        if self.tries >= 2:
            return self._after_round("Not quite. It is spelled %s." % ", ".join(self.word.upper()), "lose")
        return Result("Not quite. Try once more.", "wrong", speak_word=self.word)

    def repeat_hidden(self):
        return None if self.over else "The word is: %s." % self.word


class WordQuiz(Game):
    key = "quiz"
    name = "Word Quiz"
    rounds = 8
    input_label = "Your choice, 1 to 4"
    help = ("Each question gives a word and four meanings. Type the number of the right "
            "meaning and press Enter.")

    def next_round(self):
        self.round += 1
        for _ in range(200):
            word = self.word_for_level(lambda w: bool(self.lex.gloss_for_quiz(w)[1]))
            pos, gloss = self.lex.gloss_for_quiz(word)
            if gloss and len(gloss) < 120:
                break
        self.word, self.correct = word, gloss
        wrong = []
        while len(wrong) < 3:
            other = self.lex.pick_word(self.rng, *WORD_SIZES[self.level])
            if other == word:
                continue
            p, g = self.lex.gloss_for_quiz(other)
            if g and g != gloss and g not in wrong and len(g) < 120:
                wrong.append(g)
        self.choices = wrong + [gloss]
        self.rng.shuffle(self.choices)
        return Result("Question %d. %s" % (self.round, self.prompt()))

    def prompt(self):
        lines = ["What does %s mean?" % self.word]
        for n, c in enumerate(self.choices, 1):
            lines.append("%d: %s." % (n, c))
        return " ".join(lines)

    def answer(self, text):
        t = text.strip()
        if t not in ("1", "2", "3", "4"):
            return Result("Type a number from 1 to 4.", "bump")
        chosen = self.choices[int(t) - 1]
        if chosen == self.correct:
            self.score += 10
            return self._after_round("Right!", "right")
        right = self.choices.index(self.correct) + 1
        return self._after_round("No. %s means %s, choice %d." % (self.word, self.correct, right), "wrong")


class LetterRace(Game):
    """The quick letter game: one minute, one letter, as many words as you can."""

    key = "race"
    name = "Letter Race"
    rounds = 1
    timed = True
    uses_words = False
    input_label = "A word"
    help = ("You get one letter and a short time. Type as many words as you can that start "
            "with that letter, pressing Enter after each one. Longer words score more. "
            "Alt+P pauses the clock.")
    SECONDS = {"easy": 90, "medium": 60, "hard": 45}
    LETTERS = {"easy": "bcdfghlmprst", "medium": "abcdefghilmnoprstw", "hard": "aeijknoquvyz"}

    def next_round(self):
        self.round += 1
        self.letter = self.rng.choice(self.LETTERS[self.level])
        self.found = []
        self.seconds = self.SECONDS[self.level]
        self.started = self.now()
        self.told = None
        return Result("Words that start with %s. You have %d seconds. Go!" % (self.letter.upper(), self.seconds),
                      "start")

    def time_left(self):
        return max(0, int(round(self.seconds - (self.now() - self.started))))

    def tick(self):
        if self.over or self.paused:
            return None
        left = self.time_left()
        if left == self.told:
            return None
        self.told = left
        if left <= 0:
            return self.time_up()
        if left in (30, 10):
            return Result("%d seconds left." % left)
        if left <= 5:
            return Result("", "tick")
        return None

    def prompt(self):
        return "Letter %s. %d seconds left. %d words so far." % (self.letter.upper(), self.time_left(), len(self.found))

    def time_up(self):
        self.over = True
        return Result("Time is up! You found %d words. Your score is %d." % (len(self.found), self.score),
                      "win", True, True)

    def answer(self, text):
        if self.time_left() <= 0:
            return self.time_up()
        if self.paused:
            return Result("Paused. Press Alt+P to go on.")
        guess = text.strip().lower()
        if not guess:
            return Result(self.prompt())
        if not guess.startswith(self.letter):
            return Result("%s does not start with %s." % (guess, self.letter.upper()), "wrong")
        if guess in self.found:
            return Result("You already have %s." % guess, "bump")
        if len(guess) < 2 or not guess.isalpha() or not self.lex.is_word(guess):
            return Result("%s is not in the word list." % guess, "wrong")
        self.found.append(guess)
        points = max(1, len(guess) - 2)
        self.score += points
        return Result("%s, %d." % (guess, points), "right")


def edit_distance(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
        prev = cur
    return prev[-1]


def letters_text(letters):
    return ", ".join(c.upper() for c in letters)


def plural(n, one, many=None):
    return "%d %s" % (n, one if n == 1 else (many or one + "s"))


class Deduction(Game):
    """Guess a hidden word; told how many letters are right."""

    key = "deduction"
    name = "Deduction"
    rounds = 3
    input_label = "Your guess"
    help = ("A word is hidden. Guess a word of the same length and press Enter. You are told how "
            "many letters are right and in the right place, and how many are in the word but in "
            "another place. Type a question mark to hear your guesses so far, or a dash to give up the word.")
    LENGTHS = {"easy": 4, "medium": 5, "hard": 6}
    TRIES = {"easy": 12, "medium": 10, "hard": 8}

    def next_round(self):
        self.round += 1
        n = self.length or self.LENGTHS[self.level]
        lo, hi, freq = WORD_SIZES[self.level]
        mine = [w for w in self.my_words if not self.length or len(w) == self.length]
        if mine:
            self.word = self.word_for_level(lambda w: w in mine)
        else:
            self.word = self.lex.pick_word(self.rng, n, n, max(1, freq // 2))
        self.tries = self.TRIES[self.level]
        self.guesses = []
        return Result("Round %d. The hidden word has %d letters. You have %d tries." % (
            self.round, len(self.word), self.tries))

    @staticmethod
    def score_guess(secret, guess):
        """(right place, right letter in the wrong place), each letter
        counted only as often as it is in the word."""
        exact = sum(1 for a, b in zip(secret, guess) if a == b)
        common = sum(min(secret.count(c), guess.count(c)) for c in set(guess))
        return exact, common - exact

    @staticmethod
    def score_text(exact, near):
        if not exact and not near:
            return "no letters in the word"
        return "%d right and in the right place, %d right but in the wrong place" % (exact, near)

    def prompt(self):
        text = "The hidden word has %d letters. %s left." % (len(self.word), plural(self.tries, "try", "tries"))
        if self.guesses:
            text += " Your guesses: " + "; ".join("%s, %d and %d" % (g, e, n) for g, e, n in self.guesses) + "."
        return text

    def answer(self, text):
        guess = text.strip().lower()
        if guess == "?" or not guess:
            return Result(self.prompt())
        if guess == "-":
            return self._after_round("The word was %s." % self.word, "lose")
        if len(guess) != len(self.word) or not guess.isalpha():
            return Result("Guess a word of %d letters." % len(self.word), "bump")
        if guess != self.word and not self.lex.is_word(guess) and guess not in self.my_words:
            return Result("%s is not in the word list. That did not cost a try." % guess, "bump")
        self.tries -= 1
        if guess == self.word:
            points = 10 + 3 * self.tries
            self.score += points
            return self._after_round("Yes! The word is %s. %d points." % (self.word, points), "win")
        exact, near = self.score_guess(self.word, guess)
        self.guesses.append((guess, exact, near))
        if self.tries <= 0:
            return self._after_round("%s: %s. No tries left. The word was %s." % (
                guess, self.score_text(exact, near), self.word), "lose")
        return Result("%s: %s. %s left." % (guess, self.score_text(exact, near),
                                              plural(self.tries, "try", "tries")),
                      "right" if exact or near else "wrong")


class WordDeduction(Game):
    """Find a hidden word one letter place at a time, from clues."""

    key = "worddeduction"
    name = "Word Deduction"
    rounds = 3
    input_label = "A letter, or the whole word"
    help = ("A word is hidden, and you hear what it means. Find it one letter at a time, from the "
            "first letter to the last. Type a letter and press Enter: you are told if the right "
            "letter comes before or after it in the alphabet. You may type the whole word at any "
            "time. A question mark says the clue again.")
    MISSES = {"easy": 4.0, "medium": 3.0, "hard": 2.5}  # wrong guesses allowed for each letter

    def next_round(self):
        self.round += 1
        self.word = self.word_for_level(lambda w: bool(self.lex.gloss_for_quiz(w)[1]))
        self.place = 0
        self.low, self.high = "a", "z"
        self.misses = 0
        self.allowed = max(6, int(self.MISSES[self.level] * len(self.word)))
        return Result("Round %d. %s" % (self.round, self.prompt()))

    def clue(self):
        pos, gloss = self.lex.gloss_for_quiz(self.word)
        if gloss:
            return "It means: %s." % gloss
        return "It is one of your words."

    def place_text(self):
        c = self.word[self.place]
        kind = "a vowel" if c in "aeiou" else "a consonant"
        text = "Letter %d of %d is %s" % (self.place + 1, len(self.word), kind)
        if self.low != "a" or self.high != "z":
            text += ", from %s to %s" % (self.low.upper(), self.high.upper())
        return text + "."

    def prompt(self):
        found = self.word[:self.place]
        text = "A word of %d letters. %s" % (len(self.word), self.clue())
        if found:
            text += " Found so far: %s." % letters_text(found)
        return text + " " + self.place_text() + " Wrong guesses left: %d." % (self.allowed - self.misses)

    def answer(self, text):
        guess = text.strip().lower()
        if guess in ("?", ""):
            return Result(self.prompt())
        if guess == "-":
            return self._after_round("The word was %s." % self.word, "lose")
        if not guess.isalpha():
            return Result("Type a letter, or the whole word.", "bump")
        if len(guess) > 1:
            if guess == self.word:
                points = 5 + 2 * (len(self.word) - self.place) + (self.allowed - self.misses) // 2
                self.score += points
                return self._after_round("Yes! The word is %s. %d points." % (self.word, points), "win")
            self.misses += 2
            if self.misses >= self.allowed:
                return self._after_round("No. The word was %s." % self.word, "lose")
            return Result("No, it is not %s. That cost two guesses. %d left." % (
                guess, self.allowed - self.misses), "wrong")
        right = self.word[self.place]
        if guess == right:
            self.place += 1
            self.low, self.high = "a", "z"
            if self.place >= len(self.word):
                points = 5 + (self.allowed - self.misses) // 2
                self.score += points
                return self._after_round("Yes! The word is %s. %d points." % (self.word, points), "win")
            return Result("Yes, %s. %s" % (guess.upper(), self.place_text()), "right")
        self.misses += 1
        if self.misses >= self.allowed:
            return self._after_round("No. The word was %s." % self.word, "lose")
        if right > guess:
            self.low = max(self.low, chr(ord(guess) + 1))
            where = "after"
        else:
            self.high = min(self.high, chr(ord(guess) - 1))
            where = "before"
        return Result("No. The letter comes %s %s, from %s to %s. %d wrong guesses left." % (
            where, guess.upper(), self.low.upper(), self.high.upper(), self.allowed - self.misses), "wrong")


class Flashcards(Game):
    """Hear a word, recall its meaning, then hear it and say if you knew it."""

    key = "flashcards"
    name = "Flashcards"
    input_label = "Enter turns the card; then y or n"
    help = ("You get a word. Think of what it means, then press Enter to turn the card and hear the "
            "meaning. Then type y if you knew it or n if you did not, and press Enter. Cards you did "
            "not know come back once at the end. A dash ends the game. My words can be the cards.")
    CARDS = {"easy": 8, "medium": 10, "hard": 12}

    def start(self):
        n = self.CARDS[self.level]
        if self.my_words:
            n = min(max(n, len(self.my_words)), 20)
        self.deck = []
        for _ in range(n):
            w = self.word_for_level(lambda w: True)
            if w not in self.deck:
                self.deck.append(w)
        self.rounds = len(self.deck)
        self.known, self.missed, self.again = [], [], []
        self.turned = False
        return self.next_round()

    def next_round(self):
        self.round += 1
        if not self.deck:
            self.deck, self.again = self.again, []
        self.word = self.deck.pop(0)
        self.turned = False
        return Result("Card %d. %s" % (self.round, self.prompt()), "flip")

    def meaning(self):
        head, meanings = self.lex.define(self.word)
        for pos in ("n", "v", "a", "r"):
            if meanings.get(pos):
                return "%s, %s: %s." % (self.word, {"n": "a noun", "v": "a verb", "a": "an adjective",
                                                    "r": "an adverb"}[pos],
                                        meanings[pos][0].definition.rstrip("."))
        return "%s is not in the dictionary." % self.word

    def prompt(self):
        if self.turned:
            return self.meaning() + " Did you know it? Type y or n and press Enter."
        return "%s. Think of what it means, then press Enter to turn the card." % self.word

    def finish_text(self):
        text = "That is all the cards. You knew %d of %d." % (len(self.known), len(self.known) + len(self.missed))
        if self.missed:
            text += " Words to practise: %s." % ", ".join(self.missed)
        return text + " Your score is %d." % self.score

    def answer(self, text):
        t = text.strip().lower()
        if t == "-":
            self.over = True
            return Result(self.finish_text(), "lose", True, True)
        if not self.turned:
            self.turned = True
            return Result(self.prompt(), "flip")
        if t in ("y", "yes"):
            self.known.append(self.word)
            if self.word in self.missed:
                self.missed.remove(self.word)
                self.score += 5
            else:
                self.score += 10
            text = "Known."
        elif t in ("n", "no"):
            if self.word not in self.missed:
                self.missed.append(self.word)
                self.again.append(self.word)
                self.rounds += 1
            text = "Not yet. It comes back later." if self.word in self.again else "Not yet."
        else:
            return Result("Type y if you knew it, or n if you did not.", "bump")
        if not self.deck and not self.again:
            self.over = True
            return Result(text + " " + self.finish_text(), "win" if not self.missed else "right", True, True)
        nxt = self.next_round()
        return Result(text + " " + nxt.text, "right" if t.startswith("y") else "wrong", True)


class TimedGame(Game):
    timed = True


# How often each letter comes in Letris: English as it is written.
LETTER_BAG = ("e" * 12 + "a" * 9 + "i" * 9 + "o" * 8 + "n" * 6 + "r" * 6 + "t" * 6 + "l" * 4 + "s" * 4
              + "u" * 4 + "d" * 4 + "g" * 3 + "b" * 2 + "c" * 2 + "m" * 2 + "p" * 2 + "f" * 2 + "h" * 2
              + "v" * 2 + "w" * 2 + "y" * 2 + "k" + "j" + "x" + "q" + "z")


class Letris(TimedGame):
    """Falling letters, by ear: letters arrive over time; make words from
    them before too many pile up."""

    key = "letris"
    name = "Letris"
    rounds = 1
    uses_words = False
    input_label = "A word from the letters waiting"
    help = ("Letters arrive one at a time, each with a sound, and are said aloud. Type a word made from "
            "the letters waiting and press Enter: its letters are taken away. If too many letters pile up "
            "the game is over. Alt+R or a question mark says the letters waiting. Alt+P pauses. "
            "A dash ends the game. Longer words score more, and the letters come faster as you go.")
    # seconds between letters, most letters waiting, shortest word, letters at the start
    SETTINGS = {"easy": (8.0, 12, 3, 5), "medium": (6.0, 10, 3, 4), "hard": (4.5, 9, 4, 4)}
    POINTS = {2: 1, 3: 3, 4: 5, 5: 8, 6: 12}

    def start(self):
        self.interval, self.most, self.shortest, first = self.SETTINGS[self.level]
        self.pile = [self.new_letter() for _ in range(first)]
        self.words = 0
        self.round = 1
        self.next_at = self.now() + self.interval + 2  # time to hear the opening words
        return Result("%s Shortest word: %d letters. Room for %d letters. Letters waiting: %s." % (
            "Get ready.", self.shortest, self.most, letters_text(sorted(self.pile))), "start")

    def new_letter(self):
        bag = LETTER_BAG if self.level != "easy" else LETTER_BAG.replace("q", "").replace("x", "").replace("z", "")
        vowels = [c for c in getattr(self, "pile", []) if c in "aeiou"]
        if len(getattr(self, "pile", [])) >= 2 and not vowels:
            return self.rng.choice("aeiou")
        return self.rng.choice(bag)

    def prompt(self):
        if not self.pile:
            return "No letters waiting. Room for %d." % self.most
        return "Letters waiting: %s. %d of %d places used." % (
            letters_text(sorted(self.pile)), len(self.pile), self.most)

    def repeat_hidden(self):
        return None

    def tick(self):
        if self.over or self.paused or self.now() < self.next_at:
            return None
        c = self.new_letter()
        self.pile.append(c)
        self.next_at = self.now() + self.interval
        if len(self.pile) > self.most:
            self.over = True
            return Result("%s. The pile is full. Game over. You made %s. Your score is %d." % (
                c.upper(), plural(self.words, "word"), self.score), "lose", True, True)
        left = self.most - len(self.pile)
        text = "%s. %d waiting." % (c.upper(), len(self.pile))
        if left == 0:
            text += " The pile is full: one more and it is over!"
        elif left <= 2:
            text += " Only %s left." % plural(left, "place")
        return Result(text, "drop")

    def answer(self, text):
        guess = text.strip().lower()
        if self.over:
            return Result(self.finish_text())
        if guess in ("", "?"):
            return Result(self.prompt())
        if guess == "-":
            self.over = True
            return Result("You stopped. You made %s. Your score is %d." % (plural(self.words, "word"), self.score),
                          "win", True, True)
        if self.paused:
            return Result("Paused. Press Alt+P to go on.")
        if len(guess) < self.shortest:
            return Result("Words need %d letters or more." % self.shortest, "bump")
        pool = list(self.pile)
        for ch in guess:
            if ch not in pool:
                return Result("%s needs letters that are not waiting. %s" % (guess, self.prompt()), "wrong")
            pool.remove(ch)
        if not self.lex.is_word(guess):
            return Result("%s is not in the word list." % guess, "wrong")
        self.pile = pool
        self.words += 1
        points = self.POINTS.get(len(guess), 16)
        self.score += points
        if self.words % 4 == 0:
            self.interval = max(2.5, self.interval * 0.9)
        return Result("%s, %s. %s" % (guess, plural(points, "point"), self.prompt()), "right")


class WordBlaster(TimedGame):
    """Words come in one at a time; type each before it lands."""

    key = "blaster"
    name = "Word Blaster"
    input_label = "The word"
    help = ("Words come in one at a time, with a sound, and are said aloud. Type each word and press "
            "Enter before it lands. Ticks mean it is close. Alt+R or a question mark says the word "
            "again and spells it. Alt+P pauses. You have three lives.")
    FALL = {"easy": 12.0, "medium": 9.0, "hard": 6.0}
    WORDS = 15
    GAP = 2.5

    def start(self):
        self.fall = self.FALL[self.level]
        self.lives = 3
        self.done = 0
        self.word = None
        self.rounds = self.WORDS
        self.next_at = self.now() + self.GAP + 1
        self.last_tick = None
        return Result("Get ready. %d words are coming. Each one falls for %d seconds." % (
            self.WORDS, self.fall), "start")

    def seconds_left(self):
        return max(0.0, self.arrived + self.fall - self.now()) if self.word else 0.0

    def prompt(self):
        if not self.word:
            return "The next word is coming. %s left." % plural(self.lives, "life", "lives")
        return "The word is %s: %s. %d seconds left." % (self.word, letters_text(self.word),
                                                           int(self.seconds_left() + 0.5))

    def tick(self):
        if self.over or self.paused:
            return None
        t = self.now()
        if self.word is None:
            if t >= self.next_at:
                self.word = self.word_for_level()
                self.arrived = t
                self.last_tick = None
                return Result("Word %d: %s." % (self.done + 1, self.word), "drop")
            return None
        left = self.seconds_left()
        if left <= 0:
            word = self.word
            self.word = None
            self.lives -= 1
            self.done += 1
            text = "%s landed. It is spelled %s." % (word, letters_text(word))
            if self.lives <= 0 or self.done >= self.WORDS:
                self.over = True
                return Result(text + " " + self.finish_text(), "lose", True, True)
            self.next_at = t + self.GAP
            return Result(text + " %s left." % plural(self.lives, "life", "lives"), "land")
        if left <= 3 and int(left) != self.last_tick:
            self.last_tick = int(left)
            return Result("", "tick")
        return None

    def finish_text(self):
        return "Game over. You blasted %d of %d words. Your score is %d." % (
            self.blasted, self.done, self.score)

    @property
    def blasted(self):
        return self.done - (3 - self.lives)

    def answer(self, text):
        guess = text.strip().lower()
        if self.over:
            return Result(self.finish_text())
        if guess in ("", "?"):
            return Result(self.prompt())
        if self.paused:
            return Result("Paused. Press Alt+P to go on.")
        if not self.word:
            return Result("Wait for the next word.", "bump")
        if guess != self.word:
            return Result("No, not %s." % guess, "wrong")
        points = 5 + int(self.seconds_left())
        self.score += points
        self.word = None
        self.done += 1
        if self.done >= self.WORDS:
            self.over = True
            return Result("Blasted! %s. %s" % (plural(points, "point"), self.finish_text()), "win", True, True)
        self.next_at = self.now() + self.GAP
        return Result("Blasted! %s." % plural(points, "point"), "blast", True)


class WordTrain(Game):
    """Each word starts with the last letter of the one before."""

    key = "train"
    name = "Word Train"
    input_label = "A word"
    help = ("Take turns with the computer. Each word must start with the last letter of the word before "
            "it, and no word may be used twice. Type your word and press Enter; the computer answers "
            "with its own. Three wrong words and the train stops. A question mark repeats; a dash ends.")
    TURNS = 10
    SHORTEST = {"easy": 3, "medium": 4, "hard": 5}
    HARD_ENDS = {"easy": "jqxzvk", "medium": "qxz", "hard": ""}

    def start(self):
        self.rounds = self.TURNS
        self.chain = []
        self.misses = 0
        self.shortest = self.SHORTEST[self.level]
        self.last = self.computer_word("")
        if not self.last:
            self.last = self.word_for_level()
        self.chain.append(self.last)
        return Result("Your words need %d letters or more. I start: %s. %s" % (
            self.shortest, self.last, self.need()), "start")

    def letter(self):
        return [c for c in self.last if c.isalpha()][-1]

    def need(self):
        return "Your word starts with %s." % self.letter().upper()

    def prompt(self):
        return "The last word is %s. %s Turn %d of %d." % (self.last, self.need(), self.round + 1, self.TURNS)

    def computer_word(self, start):
        avoid = self.HARD_ENDS[self.level]

        def ok(w):
            return (w.startswith(start) and w not in self.chain and w[-1] not in avoid
                    and len(w) >= 3)
        mine = [w for w in self.my_words if ok(w)]
        if mine:
            return self.rng.choice(mine)
        lo, hi, freq = self.sizes()
        words = [w for w in self.lex.common_words(max(3, lo), max(hi, 8), freq) if ok(w)]
        if not words:
            words = [w for w in self.lex.common_words(3, 12, 0) if ok(w)]
        return self.rng.choice(words[:300]) if words else None

    def answer(self, text):
        guess = text.strip().lower()
        if guess in ("", "?"):
            return Result(self.prompt())
        if guess == "-":
            self.over = True
            return Result("The train stops here. " + self.finish_text(), "lose", True, True)
        if not guess.startswith(self.letter()):
            return self.miss("%s does not start with %s." % (guess, self.letter().upper()))
        if guess in self.chain:
            return Result("%s was used already." % guess, "bump")
        if len(guess) < self.shortest:
            return Result("Words need %d letters or more." % self.shortest, "bump")
        if not guess.isalpha() or not (self.lex.is_word(guess) or guess in self.my_words):
            return self.miss("%s is not in the word list." % guess)
        self.round += 1
        self.chain.append(guess)
        self.score += len(guess)
        if self.round >= self.TURNS:
            self.over = True
            self.score += 10
            return Result("%s, %d points. The train reaches the station! 10 more points. %s" % (
                guess, len(guess), self.finish_text()), "win", True, True)
        self.last = guess
        mine = self.computer_word(self.letter())
        if not mine:
            self.over = True
            self.score += 20
            return Result("%s. I cannot think of a word that starts with %s. You win! 20 more points. %s" % (
                guess, self.letter().upper(), self.finish_text()), "win", True, True)
        self.chain.append(mine)
        self.last = mine
        return Result("%s, %d points. My word: %s. %s" % (guess, len(guess), mine, self.need()), "right")

    def miss(self, text):
        self.misses += 1
        if self.misses >= 3:
            self.over = True
            return Result(text + " That is three. The train stops. " + self.finish_text(), "lose", True, True)
        return Result(text + " %s left." % plural(3 - self.misses, "try", "tries"), "wrong")


class MemoryChallenge(Game):
    """Repeat a string of letters or words that grows each round."""

    key = "memory"
    name = "Memory Challenge"
    input_label = "What you heard"
    help = ("Listen to a string of letters, or of words on the hard level, then type it back and press "
            "Enter. You may put spaces between them. Each time you are right, the string grows by one. "
            "A miss costs a life. On easy, Alt+R says the string again.")
    START = {"easy": 3, "medium": 4, "hard": 3}
    LIVES = {"easy": 3, "medium": 2, "hard": 2}
    LETTERS = "bcdfghjklmnprstvwyz"

    def start(self):
        self.lives = self.LIVES[self.level]
        self.words = self.level == "hard"
        self.items = [self.item() for _ in range(self.START[self.level])]
        self.rounds = 99
        return self.next_round()

    def item(self):
        if self.words:
            return self.word_for_level(lambda w: len(w) <= 6)
        return self.rng.choice(self.LETTERS)

    def next_round(self):
        self.round += 1
        return Result("Round %d. Listen: %s. Then type %s and press Enter." % (
            self.round, plural(len(self.items), "word" if self.words else "letter"),
            "them" if len(self.items) > 1 else "it"), "start", hidden=self.said())

    def said(self):
        if self.words:
            return ", ".join(self.items) + "."
        return spelled_spoken("".join(self.items)) + "."

    def shown(self):
        return ", ".join(self.items) if self.words else letters_text(self.items)

    def prompt(self):
        return "Type the %s you heard. %s left." % (
            plural(len(self.items), "word" if self.words else "letter"), plural(self.lives, "life", "lives"))

    def repeat_hidden(self):
        return self.said() if self.level == "easy" and not self.over else None

    def answer(self, text):
        if self.words:
            got = re.findall(r"[a-z]+", text.lower())
        else:
            got = list(re.sub(r"[^a-z]", "", text.lower()))
        if not got:
            return Result(self.prompt())
        if got == self.items:
            self.score += len(self.items)
            self.items.append(self.item())
            if len(self.items) > 15:
                self.over = True
                return Result("Right, all of them! You have a great memory. " + self.finish_text(),
                              "win", True, True)
            nxt = self.next_round()
            return Result("Right! " + nxt.text, "right", True, hidden=nxt.hidden)
        self.lives -= 1
        text = "Not quite. It was %s." % self.shown()
        if self.lives <= 0:
            self.over = True
            return Result(text + " " + self.finish_text(), "lose", True, True)
        n = len(self.items)
        self.items = [self.item() for _ in range(n)]
        nxt = self.next_round()
        return Result(text + " %s left. A new string. " % plural(self.lives, "life", "lives") + nxt.text,
                      "wrong", True, hidden=nxt.hidden)


SENTENCES = [
    "The quick brown fox jumps over the lazy dog.",
    "A small cat sat on the warm mat.",
    "We had soup and bread for lunch.",
    "Please close the door when you leave.",
    "The radio played my favorite song.",
    "It is cold, so wear a coat.",
    "My brother likes to play the drums.",
    "The train leaves at seven in the morning.",
    "She found a shell on the beach.",
    "Rain fell all night on the old roof.",
    "Can you hear the birds singing?",
    "The bakery sells fresh rolls every day.",
    "Turn left at the end of the street.",
    "He keeps his keys in a blue box.",
    "The garden is full of red roses.",
    "Pack a lunch for the long trip.",
    "Our team won the game by one point.",
    "The library is quiet in the evening.",
    "I like my tea with honey.",
    "The moon was bright over the lake.",
    "Five friends went for a walk.",
    "Water the plants before you go.",
    "The puppy chased its own tail.",
    "Bring a pencil and some paper.",
    "Jack quickly mixed the gray paint.",
    "The farmer grows corn and beans.",
    "A gentle wind moved the curtains.",
    "We waited for the bus in the rain.",
    "Typing every day makes you faster.",
    "The kettle whistled on the stove.",
]


class KeyboardWizard(Game):
    """Typing practice: hear it, type it; accuracy and speed."""

    key = "typing"
    name = "Keyboard Wizard"
    input_label = "Type what you hear"
    help = ("Typing practice. You hear a letter on easy, a word on medium, or a sentence on hard, "
            "and it is shown too. Type it and press Enter. You hear how right it was and how fast. "
            "Alt+R says it again. At the end you get your accuracy and your speed in words a minute.")
    ITEMS = {"easy": 12, "medium": 10, "hard": 6}

    def start(self):
        self.rounds = self.ITEMS[self.level]
        self.accuracy = []
        self.speeds = []
        return self.next_round()

    def next_round(self):
        self.round += 1
        if self.level == "easy":
            self.target = self.rng.choice("abcdefghijklmnopqrstuvwxyz")
        elif self.level == "medium":
            self.target = self.word_for_level()
        else:
            choices = [s for s in SENTENCES if s not in self.used]
            self.target = self.rng.choice(choices or SENTENCES)
            self.used.add(self.target)
        self.shown_at = self.clock()
        return Result("%d of %d. %s" % (self.round, self.rounds, self.prompt()), "start")

    def prompt(self):
        if self.level == "easy":
            return "Type the letter %s." % self.target.upper()
        if self.level == "medium":
            return "Type the word: %s." % self.target
        return "Type: %s" % self.target

    @staticmethod
    def tidy(text):
        return re.sub(r"\s+", " ", text.strip()).lower()

    def answer(self, text):
        typed = self.tidy(text)
        if not typed:
            return Result(self.prompt())
        seconds = max(0.2, self.clock() - self.shown_at)
        target = self.tidy(self.target)
        acc = max(0.0, 1.0 - edit_distance(typed, target) / max(len(target), 1))
        self.accuracy.append(acc)
        percent = int(round(acc * 100))
        if self.level == "easy":
            speed = "%.1f seconds" % seconds
        else:
            wpm = (len(typed) / 5.0) / (seconds / 60.0)
            self.speeds.append(wpm)
            speed = "%d words a minute" % int(round(wpm))
        self.score += int(round(acc * 10))
        if typed == target:
            return self._after_round("Right! %s." % speed, "right")
        return self._after_round("%d percent right, %s. You typed: %s. It was: %s" % (
            percent, speed, typed, self.target), "wrong")

    def finish_text(self):
        acc = int(round(100 * sum(self.accuracy) / max(len(self.accuracy), 1)))
        text = "Done. Accuracy %d percent." % acc
        if self.speeds:
            wpm = int(round(sum(self.speeds) / len(self.speeds)))
            text += " Speed %d words a minute." % wpm
            self.score += wpm // 5
        return text + " Your score is %d." % self.score


class GrammarQuiz(Game):
    """Questions on the Grammar Guide's topics."""

    key = "grammar"
    name = "Grammar Quiz"
    uses_words = False
    input_label = "Your choice, 1 to 3"
    help = ("Questions about the topics in the Grammar Guide. Each has three choices: type the number "
            "of the right one and press Enter. You hear why after each answer.")

    def start(self):
        pool = [q for q in QUESTIONS if q[0] == self.level]
        self.rng.shuffle(pool)
        self.questions = pool[:10]
        self.rounds = len(self.questions)
        return self.next_round()

    def next_round(self):
        self.round += 1
        self.q = self.questions[self.round - 1]
        return Result("Question %d of %d, on %s. %s" % (self.round, self.rounds, self.q[1], self.prompt()))

    def prompt(self):
        _, _, question, choices, _, _ = self.q
        return question + " " + " ".join("%d: %s." % (n, c.rstrip(".")) for n, c in enumerate(choices, 1))

    def answer(self, text):
        t = text.strip()
        _, _, _, choices, right, why = self.q
        if t not in [str(n) for n in range(1, len(choices) + 1)]:
            return Result("Type a number from 1 to %d." % len(choices), "bump")
        if int(t) == right:
            self.score += 10
            return self._after_round("Right! " + why, "right")
        return self._after_round("No, it is %d: %s. %s" % (right, choices[right - 1].rstrip("."), why), "wrong")


GAMES = [Hangman, Anagrams, WordBuilder, Jumble, SpellingBee, WordQuiz, LetterRace,
         Deduction, WordDeduction, Flashcards, Letris, MemoryChallenge, WordBlaster, WordTrain,
         KeyboardWizard, GrammarQuiz]
