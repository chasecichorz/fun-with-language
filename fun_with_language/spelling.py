# Fun with Language: Spelling Help.
#
# Suggestions come from two places and are put in one list:
#   - Hunspell (through pyenchant), which is good at typing slips:
#     "recieve" -> "receive";
#   - the word index's Double Metaphone sound codes, which find words from
#     a spelling by ear, even a very bad one: "fonetik" -> "phonetic",
#     "nolij" -> "knowledge".
# They are ranked by how close the word sounds and looks, and by how
# common it is.
#
# Copyright (C) 2026 Chase and the Sona team. GPL-3.0-or-later.

import os
import re

from .metaphone import double_metaphone

try:
    import enchant  # pyenchant, with Hunspell's en_US dictionary
except Exception:  # pragma: no cover - the package always has it
    enchant = None

# Spellings that sound the same, made alike before comparing.
SOUND_RULES = [
    (r"ph", "f"), (r"gh(?=t)", ""), (r"ck", "k"), (r"c(?=[eiy])", "s"), (r"c", "k"),
    (r"q", "k"), (r"x", "ks"), (r"wr", "r"), (r"kn", "n"), (r"gn$", "n"), (r"mb$", "m"),
    (r"dg", "j"), (r"tch", "ch"), (r"tion", "shun"), (r"sion", "shun"), (r"ough", "o"),
    (r"z", "s"), (r"y$", "ee"), (r"ie$", "ee"), (r"ea", "ee"), (r"oo", "u"),
    (r"([a-z])\1", r"\1"),
]


def sound_spelling(word):
    w = word.lower()
    for pat, rep in SOUND_RULES:
        w = re.sub(pat, rep, w)
    w = re.sub(r"e$", "", w) if len(w) > 3 else w
    return w


def distance(a, b):
    """Edit distance, with a swap of two letters counted as one."""
    if a == b:
        return 0
    prev2 = None
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            if i > 1 and j > 1 and ca == b[j - 2] and a[i - 2] == cb and prev2 is not None:
                cur[j] = min(cur[j], prev2[j - 2] + 1)
        prev2, prev = prev, cur
    return prev[-1]


class Speller:
    def __init__(self, lexicon):
        self.lex = lexicon
        self.hunspell = None
        if enchant is not None and not os.environ.get("FWL_NO_HUNSPELL"):
            try:
                self.hunspell = enchant.Dict("en_US")
            except Exception:
                self.hunspell = None

    def is_correct(self, word):
        word = word.strip()
        if not word:
            return False
        if self.hunspell is not None:
            try:
                if self.hunspell.check(word):
                    return True
            except Exception:
                pass
        return self.lex.is_word(word)

    def suggest(self, word, limit=10):
        typed = re.sub(r"[^a-z' -]", "", word.strip().lower())
        if not typed:
            return []
        letters = re.sub(r"[^a-z]", "", typed)
        cands = {}

        def add(w, source):
            w = w.strip()
            if not w or w.lower() == typed:
                return
            key = w.lower() if w.islower() else w
            cands.setdefault(key, set()).add(source)

        if self.hunspell is not None:
            try:
                for w in self.hunspell.suggest(typed)[:15]:
                    add(w, "hunspell")
            except Exception:
                pass
        mp1, mp2 = double_metaphone(letters)
        codes = {c for c in (mp1, mp2) if c}
        for code in codes:
            for (w,) in self.lex.db.execute(
                    "SELECT word FROM words WHERE (mp1 = ? OR mp2 = ?) AND (in_wordnet = 1 OR in_hunspell = 1) "
                    "AND word NOT LIKE '% %' ORDER BY freq DESC LIMIT 400", (code, code)):
                add(w, "sound")
        # Words a letter or two away that sound a little different.
        if len(letters) >= 3:
            for (w,) in self.lex.db.execute(
                    "SELECT word FROM words WHERE length BETWEEN ? AND ? AND word >= ? AND word < ? "
                    "AND (in_wordnet = 1 OR in_hunspell = 1) AND sorted IS NOT NULL",
                    (len(letters) - 2, len(letters) + 2, letters[:2], letters[:2] + "{")):
                if distance(letters, w) <= 2:
                    add(w, "near")

        typed_sound = sound_spelling(letters)
        scored = []
        for w, sources in cands.items():
            lw = w.lower()
            row = self.lex.db.execute("SELECT freq, mp1, mp2 FROM words WHERE word = ?", (lw,)).fetchone()
            freq = row[0] if row else 0
            d_letters = distance(letters, re.sub(r"[^a-z]", "", lw))
            d_sound = distance(typed_sound, sound_spelling(re.sub(r"[^a-z]", "", lw)))
            same_code = bool(row and codes & {row[1], row[2]})
            score = min(d_letters, d_sound + 0.5) + (0 if same_code else 1.5)
            if "hunspell" in sources:
                score -= 0.75
            if w != lw:
                score += 1.5  # names and places after ordinary words
            score -= min(freq, 200) / 200.0
            if d_letters > max(3, len(letters) // 2 + 1) and d_sound > 2:
                continue
            scored.append((score, -freq, w))
        scored.sort()
        return [w for _, _, w in scored[:limit]]
