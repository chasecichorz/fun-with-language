# Fun with Language: word tools without windows, so they can be tested by
# themselves. Word forms, split points, sound by sound, the word under the
# caret, My Word List and Recent Words.
#
# Copyright (C) 2026 Chase and the Sona team. GPL-3.0-or-later.

import json
import os
import re

from .lexicon import POS_NAMES, POS_ORDER

try:
    import pyphen  # free en_US hyphenation patterns (BSD-style), see DATA-LICENSES.txt
except Exception:  # pragma: no cover - the package always has it
    pyphen = None


def data_dir():
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "fun-with-language")


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".new"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    os.replace(tmp, path)


def load_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


# ---- word forms --------------------------------------------------------
VOWELS = "aeiou"


def _short_end(word):
    """Ends in one consonant after one vowel (stop, run): it doubles."""
    return (len(word) >= 3 and word[-1] not in VOWELS + "wxy" and word[-2] in VOWELS
            and word[-3] not in VOWELS)


def _s_form(word):
    if word.endswith(("s", "x", "z", "ch", "sh")):
        return word + "es"
    if word.endswith("y") and len(word) > 1 and word[-2] not in VOWELS:
        return word[:-1] + "ies"
    return word + "s"


def _ending(word, end, one_syllable):
    """Adds ed, ing, er or est the way English spelling does."""
    if word.endswith("e") and end[0] in "ei":
        if end == "ing" and word.endswith(("ee", "ye", "oe")):
            return word + end
        if end == "ing" and word.endswith("ie"):
            return word[:-2] + "ying"
        return word[:-1] + end
    if word.endswith("y") and len(word) > 1 and word[-2] not in VOWELS and end != "ing":
        return word[:-1] + "i" + end
    if one_syllable and _short_end(word):
        return word + word[-1] + end
    return word + end


SPECIAL_VERBS = {
    "be": ["am", "is", "are", "was", "were", "been", "being"],
    "have": ["has", "had", "having"],
    "do": ["does", "did", "done", "doing"],
    "go": ["goes", "went", "gone", "going"],
}


def word_forms(lex, word, ok=None):
    """The forms of a word, together: run, runs, ran, running. Uses
    WordNet's list of irregular forms, then the usual spelling rules.
    ok, when given, is a spelling check (Hunspell): a rule-made form it does
    not know is left out. Returns (base, [(pos, [forms])]) with the base
    first in each list."""
    word = lex.clean(word)
    out = []
    first = None
    for pos in POS_ORDER:
        bases = lex.base_forms(word, pos)
        if not bases:
            continue
        base = bases[0]
        first = first or base
        if " " in base:
            continue
        forms = _forms_for(lex, base, pos, ok)
        if len(forms) > 1:
            out.append((pos, forms))
    return first, out


def _forms_for(lex, base, pos, ok):
    exc = [f for f in lex.inflections(base, pos) if f != base]
    one = lex.syllable_count(base) <= 1

    def good(form):
        # Rules are not used on two-letter words (be, go): their forms are irregular.
        return len(base) > 2 and (ok is None or ok(form))

    forms = [base]

    def add(f):
        if f and f not in forms:
            forms.append(f)

    if pos == "v":
        if base in SPECIAL_VERBS:
            return [base] + SPECIAL_VERBS[base]
        s = base + "es" if base.endswith("o") and not base.endswith("oo") else _s_form(base)
        if good(s):
            add(s)
        past = [f for f in exc if not f.endswith("ing") and f != s]
        ing = [f for f in exc if f.endswith("ing")]
        if not past:
            p = _ending(base, "ed", one)
            past = [p] if good(p) else ([base + "ed"] if good(base + "ed") else [])
        if not ing:
            g = _ending(base, "ing", one)
            ing = [g] if good(g) else ([base + "ing"] if good(base + "ing") else [])
        for f in past + ing:
            add(f)
    elif pos == "n":
        plural = exc or [_s_form(base)]
        for f in plural:
            if f in exc or good(f):
                add(f)
    elif pos == "a":
        if exc:
            for f in sorted(exc, key=lambda f: (not f.endswith("er"), f)):
                add(f)
        elif one or (base.endswith("y") and lex.syllable_count(base) == 2):
            er, est = _ending(base, "er", one), _ending(base, "est", one)
            if ok is not None and good(er) and good(est):
                add(er)
                add(est)
    elif pos == "r":
        for f in exc:
            add(f)
    return forms


def forms_text(lex, word, ok=None):
    """'As a verb: run, runs, ran, running. As a noun: run, runs.'"""
    base, groups = word_forms(lex, word, ok)
    parts = []
    for pos, forms in groups:
        name = POS_NAMES[pos]
        parts.append("As %s %s: %s." % ("an" if name[0] in "aeiou" else "a", name, ", ".join(forms)))
    return " ".join(parts)


# ---- split points ------------------------------------------------------
_hyphenator = None


def split_points(word):
    """Where a written word may be split at the end of a line: pho-net-ic.
    Empty when it cannot be split, or the patterns are missing."""
    global _hyphenator
    word = word.strip()
    if pyphen is None or not word or " " in word:
        return ""
    if _hyphenator is None:
        try:
            _hyphenator = pyphen.Pyphen(lang="en_US")
        except Exception:
            return ""
    done = _hyphenator.inserted(word, hyphen="-")
    return done if "-" in done.strip("-") else ""


# ---- sound by sound ----------------------------------------------------
# Each sound of the CMU Pronouncing Dictionary: how it is shown, how it is
# said (so a synthesizer makes the sound, not a letter name), and an
# everyday word that has it.
PHONEMES = {
    "AA": ("ah", "ah", "father"), "AE": ("a", "a", "cat"), "AH": ("uh", "uh", "cup"),
    "AO": ("aw", "aw", "saw"), "AW": ("ow", "ow", "cow"), "AY": ("eye", "eye", "ride"),
    "EH": ("e", "eh", "bed"), "ER": ("er", "er", "her"), "EY": ("ay", "ay", "day"),
    "IH": ("i", "ih", "sit"), "IY": ("ee", "ee", "see"), "OW": ("oh", "oh", "go"),
    "OY": ("oy", "oy", "boy"), "UH": ("oo", "uh", "book"), "UW": ("oo", "oo", "food"),
    "B": ("b", "buh", "bat"), "CH": ("ch", "chuh", "chin"), "D": ("d", "duh", "dog"),
    "DH": ("th", "thuh", "this"), "F": ("f", "fff", "fan"), "G": ("g", "guh", "go"),
    "HH": ("h", "huh", "hat"), "JH": ("j", "juh", "jam"), "K": ("k", "kuh", "kite"),
    "L": ("l", "lll", "leg"), "M": ("m", "mmm", "man"), "N": ("n", "nnn", "net"),
    "NG": ("ng", "ng", "sing"), "P": ("p", "puh", "pen"), "R": ("r", "rrr", "red"),
    "S": ("s", "sss", "sun"), "SH": ("sh", "shh", "ship"), "T": ("t", "tuh", "top"),
    "TH": ("th", "th", "thin"), "V": ("v", "vvv", "van"), "W": ("w", "wuh", "wet"),
    "Y": ("y", "yuh", "yes"), "Z": ("z", "zzz", "zoo"), "ZH": ("zh", "zh", "measure"),
}


class Sound:
    def __init__(self, code, stress):
        self.code = code
        self.stress = stress  # None for consonants, 0, 1 or 2 for vowels
        self.shown_name, self.spoken_name, self.example = PHONEMES[code]

    def shown(self):
        text = "%s, as in %s" % (self.shown_name, self.example)
        if self.stress == 1:
            text += ", said strongest"
        return text

    def spoken(self):
        return "%s, as in %s" % (self.spoken_name, self.example)


def sounds_of(lex, word):
    """The sounds of a word, one by one, from the CMU Pronouncing
    Dictionary. Empty when the word is not in it."""
    prons = lex.pronunciations(word)
    if not prons:
        return []
    out = []
    for p in prons[0].split():
        code = re.sub(r"\d", "", p)
        if code in PHONEMES:
            out.append(Sound(code, int(p[-1]) if p[-1].isdigit() else None))
    return out


# ---- words in a text ---------------------------------------------------
WORD_RE = re.compile(r"[A-Za-z]+(?:['-][A-Za-z]+)*")


def word_at(text, offset):
    """The word at a caret position (or just before it), or ""."""
    for m in WORD_RE.finditer(text):
        if m.start() <= offset <= m.end():
            return m.group(0)
        if m.start() > offset:
            break
    return ""


def words_in(text):
    """The words of a text, each once, in the order they come."""
    out = []
    seen = set()
    for m in WORD_RE.finditer(text):
        w = m.group(0)
        key = w.lower()
        if len(key) < 2 or key in seen:
            continue
        seen.add(key)
        out.append(key)
    return out


# ---- My Word List ------------------------------------------------------
def tidy(word):
    return re.sub(r"\s+", " ", word.strip())


class MyWords:
    """Your own words, in ~/.local/share/fun-with-language/my-words.json.
    Any word may go in, names too. The list can be split into two lists
    and joined again."""

    def __init__(self, path=None):
        self.path = path or os.path.join(data_dir(), "my-words.json")
        data = load_json(self.path)
        lists = data.get("lists") if isinstance(data, dict) else None
        if not isinstance(lists, list) or not lists:
            lists = [[]]
        self.lists = [[tidy(w) for w in l if isinstance(w, str) and tidy(w)] for l in lists[:2]
                      if isinstance(l, list)] or [[]]

    def save(self):
        save_json(self.path, {"lists": self.lists})

    @property
    def is_split(self):
        return len(self.lists) > 1

    def words(self, n=0):
        return list(self.lists[n]) if n < len(self.lists) else []

    def all_words(self):
        return [w for l in self.lists for w in l]

    def has(self, word):
        return any(w.lower() == tidy(word).lower() for w in self.all_words())

    def add(self, word, n=0):
        """Adds a word; False if it is already there or empty."""
        word = tidy(word)
        if not word or self.has(word):
            return False
        self.lists[min(n, len(self.lists) - 1)].append(word)
        self.save()
        return True

    def remove(self, word, n=0):
        word = tidy(word).lower()
        lst = self.lists[n]
        for w in lst:
            if w.lower() == word:
                lst.remove(w)
                self.save()
                return True
        return False

    def clear(self, n=0):
        self.lists[n] = []
        if self.is_split and n == 1:
            self.lists.pop()
        self.save()

    def split(self):
        """The second half of the list becomes list 2."""
        if self.is_split or len(self.lists[0]) < 2:
            return False
        words = self.lists[0]
        half = (len(words) + 1) // 2
        self.lists = [words[:half], words[half:]]
        self.save()
        return True

    def join(self):
        """List 2 goes on the end of list 1."""
        if not self.is_split:
            return False
        self.lists = [self.lists[0] + [w for w in self.lists[1] if w not in self.lists[0]]]
        self.save()
        return True

    def game_words(self, n=0):
        """The words a game can use: one word each, letters only."""
        return [w.lower() for w in self.words(n) if w.isalpha()]


class RecentWords:
    """The last 50 words looked up, newest first, kept in recent.json."""

    LIMIT = 50

    def __init__(self, path=None):
        self.path = path or os.path.join(data_dir(), "recent.json")
        data = load_json(self.path)
        self.words = [w for w in data if isinstance(w, str)][:self.LIMIT] if isinstance(data, list) else []

    def add(self, word):
        word = tidy(word).lower()
        if not word:
            return
        self.words = [word] + [w for w in self.words if w != word]
        del self.words[self.LIMIT:]
        save_json(self.path, self.words)

    def clear(self):
        self.words = []
        save_json(self.path, self.words)
