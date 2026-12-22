# Fun with Language: the word games, without any windows (so they can be
# tested by themselves). Each game gives back plain sentences; the window
# shows them, and speaks them when speech is on.
#
# Copyright (C) 2026 Chase and the Sona team. GPL-3.0-or-later.

import json
import os
import random
import time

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

    def __init__(self, text, sound=None, round_over=False, game_over=False, speak_word=None):
        self.text = text
        self.sound = sound
        self.round_over = round_over
        self.game_over = game_over
        self.speak_word = speak_word

    def __repr__(self):
        return "Result(%r, %r)" % (self.text, self.sound)


class Game:
    key = ""
    name = ""
    rounds = 5
    help = ""
    input_label = "Your answer"

    def __init__(self, lexicon, level="easy", rng=None):
        self.lex = lexicon
        self.level = level
        self.rng = rng or random.Random()
        self.score = 0
        self.round = 0
        self.over = False

    def word_for_level(self):
        lo, hi, freq = WORD_SIZES[self.level]
        return self.lex.pick_word(self.rng, lo, hi, freq)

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
            "Type one and press Enter. Type a single dash when you have found all you can.")

    def next_round(self):
        self.round += 1
        lo, hi, freq = WORD_SIZES[self.level]
        lo = max(lo, 3)
        for _ in range(400):
            w = self.lex.pick_word(self.rng, lo, hi, max(1, freq // 2))
            ans = [a for a in self.lex.anagrams(w) if a.isalpha() and a.islower()]
            if ans:
                break
        self.word, self.answers, self.found = w, ans, []
        return Result("Round %d. %s" % (self.round, self.prompt()))

    def prompt(self):
        left = len(self.answers) - len(self.found)
        return "Find %d %s of %s. Its letters: %s." % (
            left, "anagram" if left == 1 else "anagrams", self.word, ", ".join(self.word.upper()))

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
        if sorted(guess) != sorted(self.word):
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
        best = None
        for _ in range(12):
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
            word = self.word_for_level()
            pos, gloss = self.lex.gloss_for_quiz(word)
            if gloss and len(gloss) < 120:
                break
        self.word, self.correct = word, gloss
        wrong = []
        while len(wrong) < 3:
            other = self.word_for_level()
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
    input_label = "A word"
    help = ("You get one letter and a short time. Type as many words as you can that start "
            "with that letter, pressing Enter after each one. Longer words score more.")
    SECONDS = {"easy": 90, "medium": 60, "hard": 45}
    LETTERS = {"easy": "bcdfghlmprst", "medium": "abcdefghilmnoprstw", "hard": "aeijknoquvyz"}

    def __init__(self, *a, clock=time.monotonic, **k):
        super().__init__(*a, **k)
        self.clock = clock

    def next_round(self):
        self.round += 1
        self.letter = self.rng.choice(self.LETTERS[self.level])
        self.found = []
        self.seconds = self.SECONDS[self.level]
        self.started = self.clock()
        return Result("Words that start with %s. You have %d seconds. Go!" % (self.letter.upper(), self.seconds),
                      "start")

    def time_left(self):
        return max(0, int(round(self.seconds - (self.clock() - self.started))))

    def prompt(self):
        return "Letter %s. %d seconds left. %d words so far." % (self.letter.upper(), self.time_left(), len(self.found))

    def time_up(self):
        self.over = True
        return Result("Time is up! You found %d words. Your score is %d." % (len(self.found), self.score),
                      "win", True, True)

    def answer(self, text):
        if self.time_left() <= 0:
            return self.time_up()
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


GAMES = [Hangman, Anagrams, WordBuilder, Jumble, SpellingBee, WordQuiz, LetterRace]
