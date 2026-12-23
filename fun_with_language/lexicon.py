# Fun with Language: looking words up in the word index.
#
# Copyright (C) 2026 Chase and the Sona team. GPL-3.0-or-later.

import os
import random
import re
import sqlite3

POS_NAMES = {"n": "noun", "v": "verb", "a": "adjective", "r": "adverb"}
POS_ORDER = ["n", "v", "a", "r"]

# WordNet's rules for taking endings off (its "morphy").
DETACH = {
    "n": [("s", ""), ("ses", "s"), ("xes", "x"), ("zes", "z"), ("ches", "ch"),
          ("shes", "sh"), ("men", "man"), ("ies", "y")],
    "v": [("s", ""), ("ies", "y"), ("es", "e"), ("es", ""), ("ed", "e"),
          ("ed", ""), ("ing", "e"), ("ing", "")],
    "a": [("er", ""), ("est", ""), ("er", "e"), ("est", "e")],
    "r": [],
}

# Words the games never pick by themselves (they still count when typed).
GAME_SKIP = set("""
murder kill killer killing rape slave slavery suicide drug drugs damn hell sex sexy
naked nude bloody blood gun guns bomb corpse dead death die dying devil satan torture
abuse whore bitch bastard nigger crap piss shit fuck penis vagina breast drunk beer
wine whisky whiskey cocaine heroin opium execute execution assassin slaughter massacre
""".split())

POINTER_NAMES = {
    "@": "broader", "@i": "broader", "~": "narrower", "&": "similar",
    "^": "see also", "=": "related", "\\": "related", "+": "related",
}


def default_db_path():
    env = os.environ.get("FWL_DB")
    if env:
        return env
    here = os.path.dirname(os.path.abspath(__file__))
    for path in (os.path.join(here, "words.sqlite"),
                 os.path.join(here, "..", "data", "words.sqlite")):
        if os.path.exists(path):
            return path
    return os.path.join(here, "words.sqlite")


class Meaning:
    def __init__(self, pos, definition, examples, synonyms, topic):
        self.pos = pos
        self.definition = definition
        self.examples = examples
        self.synonyms = synonyms
        self.topic = topic


def split_gloss(gloss):
    """WordNet writes 'definition; "example one"; "example two"'."""
    examples = re.findall(r'"([^"]+)"', gloss)
    definition = re.sub(r'"[^"]*"', "", gloss)
    definition = re.sub(r"[;\s]+$", "", definition).strip().strip(";").strip()
    definition = re.sub(r"\s*;\s*;+", ";", definition)
    return definition, examples


class Lexicon:
    def __init__(self, path=None):
        path = path or default_db_path()
        if not os.path.exists(path):
            raise FileNotFoundError("The word index is missing: " + path)
        self.db = sqlite3.connect("file:%s?mode=ro" % path, uri=True, check_same_thread=False)
        self.db.execute("PRAGMA query_only = 1")
        self._common = {}

    def close(self):
        self.db.close()

    # ---- words -------------------------------------------------------
    @staticmethod
    def clean(word):
        return re.sub(r"\s+", " ", word.strip().lower())

    def has_entry(self, word):
        return self.db.execute("SELECT 1 FROM words WHERE word = ?", (word,)).fetchone() is not None

    def base_forms(self, word, pos=None):
        """The dictionary forms of a word: 'ran' -> 'run', 'geese' -> 'goose'."""
        word = self.clean(word)
        found = []
        for p in ([pos] if pos else POS_ORDER):
            cands = [r[0] for r in self.db.execute(
                "SELECT base FROM exceptions WHERE form = ? AND pos = ?", (word, p))]
            if self._in_pos(word, p):
                cands.insert(0, word)
            for ending, repl in DETACH[p]:
                if word.endswith(ending) and len(word) > len(ending):
                    cands.append(word[: len(word) - len(ending)] + repl)
            for c in cands:
                if c not in found and self._in_pos(c, p):
                    found.append(c)
        return found

    def _in_pos(self, word, pos):
        return self.db.execute("SELECT 1 FROM senses WHERE word = ? AND pos = ? LIMIT 1",
                               (word, pos)).fetchone() is not None

    def is_word(self, word):
        """Whether a word is a real English word (games and spelling)."""
        word = self.clean(word)
        if not word:
            return False
        row = self.db.execute("SELECT in_wordnet, in_hunspell FROM words WHERE word = ?",
                              (word,)).fetchone()
        if row and (row[0] or row[1]):
            return True
        return bool(self.base_forms(word))

    # ---- dictionary --------------------------------------------------
    def define(self, word):
        """Meanings, grouped by part of speech in WordNet's order (most
        common sense first). Returns (headword, {pos: [Meaning]})."""
        word = self.clean(word)
        if self._has_senses(word):
            forms_for = {p: [word] for p in POS_ORDER}
            head = word
        else:
            forms_for = {p: self.base_forms(word, p) for p in POS_ORDER}
            firsts = [f[0] for f in forms_for.values() if f]
            if not firsts:
                return None, {}
            head = firsts[0]
        result = {}
        for pos in POS_ORDER:
            forms = forms_for[pos]
            rows = []
            for form in forms:
                rows += self.db.execute(
                    "SELECT s.synset, y.gloss, y.lemmas, y.lexname FROM senses s "
                    "JOIN synsets y ON y.id = s.synset WHERE s.word = ? AND s.pos = ? "
                    "ORDER BY s.rank", (form, pos)).fetchall()
            seen = set()
            for sid, gloss, lemmas, lexname in rows:
                if sid in seen:
                    continue
                seen.add(sid)
                definition, examples = split_gloss(gloss)
                syn = [l for l in lemmas.split("\t") if l not in forms]
                result.setdefault(pos, []).append(
                    Meaning(pos, definition, examples, syn, lexname))
        return head, result

    def _has_senses(self, word):
        return self.db.execute("SELECT 1 FROM senses WHERE word = ? LIMIT 1", (word,)).fetchone() is not None

    def definition_text(self, word):
        """A plain text definition, for reading, copying and the clipboard."""
        head, meanings = self.define(word)
        if not head:
            return ""
        lines = [head]
        for pos in POS_ORDER:
            if pos not in meanings:
                continue
            lines.append("")
            lines.append(POS_NAMES[pos].capitalize())
            for n, m in enumerate(meanings[pos], 1):
                lines.append("%d. %s." % (n, m.definition.rstrip(".")))
                for ex in m.examples:
                    lines.append("   Example: %s" % ex)
        return "\n".join(lines)

    # ---- thesaurus ---------------------------------------------------
    def thesaurus(self, word):
        """Returns (headword, {pos: {"synonyms": [...], "antonyms": [...],
        "broader": [...], "similar": [...]}})."""
        word = self.clean(word)
        forms = [word] if self._has_senses(word) else self.base_forms(word)
        if not forms:
            return None, {}
        head = forms[0]
        out = {}
        for pos in POS_ORDER:
            groups = {"synonyms": [], "similar": [], "antonyms": [], "broader": [], "narrower": []}
            sids = [r[0] for r in self.db.execute(
                "SELECT synset FROM senses WHERE word = ? AND pos = ? ORDER BY rank", (head, pos))]
            if not sids:
                continue
            for sid in sids:
                lemmas = self.db.execute("SELECT lemmas FROM synsets WHERE id = ?", (sid,)).fetchone()[0]
                for l in lemmas.split("\t"):
                    if l != head and l not in groups["synonyms"]:
                        groups["synonyms"].append(l)
                for kind, dst in self.db.execute(
                        "SELECT kind, dst FROM pointers WHERE src = ? AND kind IN ('&', '@', '@i', '~')", (sid,)):
                    key = {"&": "similar", "@": "broader", "@i": "broader", "~": "narrower"}[kind]
                    row = self.db.execute("SELECT lemmas FROM synsets WHERE id = ?", (dst,)).fetchone()
                    if row:
                        for l in row[0].split("\t")[:3]:
                            if l != head and l not in groups[key] and l not in groups["synonyms"]:
                                groups[key].append(l)
            for (a,) in self.db.execute(
                    "SELECT DISTINCT antonym FROM antonyms WHERE word = ? AND pos = ?", (head, pos)):
                if a not in groups["antonyms"]:
                    groups["antonyms"].append(a)
            groups["narrower"] = groups["narrower"][:15]
            out[pos] = groups
        return head, out

    # ---- sounds ------------------------------------------------------
    def pronunciations(self, word):
        word = self.clean(word)
        return [r[0] for r in self.db.execute(
            "SELECT phones FROM pron WHERE word = ? ORDER BY variant", (word,))]

    def syllable_count(self, word):
        row = self.db.execute("SELECT syllables FROM pron WHERE word = ? ORDER BY variant LIMIT 1",
                              (self.clean(word),)).fetchone()
        if row:
            return row[0]
        return guess_syllables(word)

    def rhymes(self, word, limit=60):
        word = self.clean(word)
        row = self.db.execute("SELECT rhyme FROM pron WHERE word = ? ORDER BY variant LIMIT 1",
                              (word,)).fetchone()
        if not row or not row[0]:
            return []
        rows = self.db.execute(
            "SELECT DISTINCT p.word, w.freq, w.in_wordnet + w.in_hunspell AS known FROM pron p "
            "JOIN words w ON w.word = p.word WHERE p.rhyme = ? AND p.word != ? "
            "AND p.word NOT LIKE '%''%' AND p.word NOT LIKE '%.%'", (row[0], word)).fetchall()
        rows = [r for r in rows if r[2] > 0 and not r[0].endswith(word)]
        rows.sort(key=lambda r: (-r[1], len(r[0]), r[0]))
        return [r[0] for r in rows[:limit]]

    def sound_it_out(self, word):
        """A spoken-style breakdown: 'fuh NET ik' (stressed part in capitals)."""
        prons = self.pronunciations(word)
        if not prons:
            return ""
        return respell(prons[0])

    # ---- game words --------------------------------------------------
    def common_words(self, min_len=3, max_len=12, min_freq=1):
        key = (min_len, max_len, min_freq)
        if key not in self._common:
            rows = self.db.execute(
                "SELECT word, freq FROM words WHERE length BETWEEN ? AND ? AND freq >= ? "
                "AND in_wordnet = 1 AND in_cmu = 1 AND in_hunspell = 1 AND sorted IS NOT NULL "
                "ORDER BY freq DESC", (min_len, max_len, min_freq)).fetchall()
            self._common[key] = [r[0] for r in rows if r[0] not in GAME_SKIP]
        return self._common[key]

    def pick_word(self, rng, min_len, max_len, min_freq=3):
        words = self.common_words(min_len, max_len, min_freq)
        if not words:
            words = self.common_words(min_len, max_len, 0)
        return rng.choice(words)

    def anagrams(self, word):
        word = self.clean(word)
        key = "".join(sorted(word))
        rows = self.db.execute(
            "SELECT word FROM words WHERE sorted = ? AND word != ? AND (in_wordnet = 1 OR in_hunspell = 1) "
            "ORDER BY freq DESC", (key, word)).fetchall()
        return [r[0] for r in rows]

    def words_from_letters(self, letters, min_len=3, min_freq=0):
        """Every known word that can be made from these letters, each letter
        used at most as often as it appears."""
        letters = letters.lower()
        counts = {}
        for ch in letters:
            counts[ch] = counts.get(ch, 0) + 1
        found = []
        for word in self.common_words(min_len, len(letters), min_freq):
            need = {}
            ok = True
            for ch in word:
                need[ch] = need.get(ch, 0) + 1
                if need[ch] > counts.get(ch, 0):
                    ok = False
                    break
            if ok:
                found.append(word)
        return found

    def gloss_for_quiz(self, word):
        """The main short meaning of a word, without the word itself in it."""
        head, meanings = self.define(word)
        for pos in POS_ORDER:
            for m in meanings.get(pos, []):
                if word not in m.definition.lower():
                    return pos, m.definition
        return None, None

    # ---- word tools --------------------------------------------------
    def in_pos(self, word, pos):
        return self._in_pos(word, pos)

    def parts_of_speech(self, word):
        return [p for p in POS_ORDER if self._in_pos(word, p)]

    def inflections(self, base, pos):
        """WordNet's irregular forms of a base word: run -> ran, running."""
        return [r[0] for r in self.db.execute(
            "SELECT DISTINCT form FROM exceptions WHERE base = ? AND pos = ? ORDER BY rowid", (base, pos))]

    def homophones(self, word):
        """Words said exactly the same way (from the CMU Pronouncing
        Dictionary): flour and flower. Spelling variants (disc, disk) are
        left out, as they are one word."""
        word = self.clean(word)
        out = []
        for phones in self.pronunciations(word):
            for (w,) in self.db.execute(
                    "SELECT DISTINCT p.word FROM pron p JOIN words w ON w.word = p.word "
                    "WHERE p.phones = ? AND p.word != ? AND w.in_hunspell = 1 "
                    "AND p.word NOT LIKE '%.%' ORDER BY w.freq DESC", (phones, word)):
                if len(w) > 1 and w not in out and not self.same_meaning(word, w):
                    out.append(w)
        return out

    def same_meaning(self, a, b):
        return self.db.execute(
            "SELECT 1 FROM senses x JOIN senses y ON x.synset = y.synset WHERE x.word = ? AND y.word = ? LIMIT 1",
            (a, b)).fetchone() is not None

    def sound_alike_groups(self, min_freq=1):
        """Groups of common words that sound the same, for Mixed-up Words."""
        rows = self.db.execute(
            "SELECT p.phones, group_concat(DISTINCT p.word) FROM pron p JOIN words w ON w.word = p.word "
            "WHERE w.in_hunspell = 1 AND w.freq >= ? AND length(p.word) > 1 AND p.word NOT LIKE '%.%' "
            "GROUP BY p.phones HAVING count(DISTINCT p.word) > 1", (min_freq,)).fetchall()
        groups = []
        for _, words in rows:
            ws = sorted(set(words.split(",")))
            kept = []
            for w in ws:
                if not any(self.same_meaning(w, k) for k in kept):
                    kept.append(w)
            if len(kept) > 1 and kept not in groups:
                groups.append(kept)
        groups.sort()
        return groups

    def wildcard(self, pattern, limit=500):
        """Words that fit a pattern: ? is one letter, * any number of
        letters (none too). "c?t" finds cat and cut; "*tion" words ending
        in tion; "un*able" unbelievable. Most common words first."""
        p = self.clean(pattern)
        if not p or not re.fullmatch(r"[a-z?*' -]+", p) or not re.search(r"[a-z?]", p):
            return []
        sql = ("SELECT word FROM words WHERE word GLOB ? AND (in_hunspell = 1 OR (in_wordnet = 1 AND freq > 0))")
        args = [p]
        if "*" not in p:
            sql += " AND length = ?"
            args.append(len(p))
        sql += " ORDER BY freq DESC, word"
        out = []
        extra = set(" '-") - set(p)
        for (w,) in self.db.execute(sql, args):
            if extra & set(w):
                continue
            out.append(w)
            if len(out) >= limit:
                break
        return out

    def family(self, word, limit=40):
        """Words of the same kind: the other kinds of what the word is a kind
        of (WordNet sister terms). apple -> pear, quince. Returns
        [(what they are, [words])], one group for each of the first senses."""
        word = self.clean(word)
        head = word if self._has_senses(word) else (self.base_forms(word) or [None])[0]
        if not head:
            return []
        groups = []
        seen = {head}
        for pos in ("n", "v"):
            sids = [r[0] for r in self.db.execute(
                "SELECT synset FROM senses WHERE word = ? AND pos = ? ORDER BY rank LIMIT 3", (head, pos))]
            for sid in sids:
                for (parent,) in self.db.execute(
                        "SELECT dst FROM pointers WHERE src = ? AND kind IN ('@', '@i')", (sid,)):
                    prow = self.db.execute("SELECT lemmas FROM synsets WHERE id = ?", (parent,)).fetchone()
                    if not prow:
                        continue
                    words = []
                    for (child,) in self.db.execute(
                            "SELECT dst FROM pointers WHERE src = ? AND kind IN ('~', '~i')", (parent,)):
                        if child == sid:
                            continue
                        row = self.db.execute("SELECT lemmas FROM synsets WHERE id = ?", (child,)).fetchone()
                        if row:
                            w = row[0].split("\t")[0]
                            if w not in seen and w not in GAME_SKIP:
                                seen.add(w)
                                words.append(w)
                    if words:
                        words.sort(key=lambda w: (-self.freq(w), w))
                        groups.append((prow[0].split("\t")[0], words[:limit]))
        return groups

    def freq(self, word):
        row = self.db.execute("SELECT freq FROM words WHERE word = ?", (word,)).fetchone()
        return row[0] if row else 0

    def random_rng(self, seed=None):
        return random.Random(seed)


VOWEL_SOUNDS = {
    "AA": "ah", "AE": "a", "AH": "uh", "AO": "aw", "AW": "ow", "AY": "eye",
    "EH": "e", "ER": "er", "EY": "ay", "IH": "i", "IY": "ee", "OW": "oh",
    "OY": "oy", "UH": "oo", "UW": "oo",
}
CONSONANT_SOUNDS = {
    "B": "b", "CH": "ch", "D": "d", "DH": "th", "F": "f", "G": "g", "HH": "h",
    "JH": "j", "K": "k", "L": "l", "M": "m", "N": "n", "NG": "ng", "P": "p",
    "R": "r", "S": "s", "SH": "sh", "T": "t", "TH": "th", "V": "v", "W": "w",
    "Y": "y", "Z": "z", "ZH": "zh",
}
ONSETS = {"", "B", "CH", "D", "DH", "F", "G", "HH", "JH", "K", "L", "M", "N", "P", "R", "S",
          "SH", "T", "TH", "V", "W", "Y", "Z", "ZH",
          "B L", "B R", "D R", "D W", "F L", "F R", "G L", "G R", "G W", "K L", "K R", "K W",
          "P L", "P R", "S K", "S L", "S M", "S N", "S P", "S T", "S W", "SH R", "T R", "T W",
          "TH R", "S K R", "S P R", "S T R", "S K W", "S P L", "K Y", "P Y", "B Y", "F Y",
          "HH Y", "M Y", "V Y"}


def syllables_of(phones):
    """Splits CMU sounds into syllables: [(sounds, stress), ...]."""
    parts = phones.split()
    nuclei = [i for i, p in enumerate(parts) if p[-1].isdigit()]
    if not nuclei:
        return [(parts, 0)]
    bounds = [0]
    for a, b in zip(nuclei, nuclei[1:]):
        cons = [re.sub(r"\d", "", p) for p in parts[a + 1:b]]
        split = len(cons)
        for k in range(len(cons) + 1):
            if " ".join(cons[k:]) in ONSETS:
                split = k
                break
        # Keep one consonant with the first syllable after a short stressed vowel.
        bounds.append(a + 1 + split)
    bounds.append(len(parts))
    out = []
    for k in range(len(nuclei)):
        seg = parts[bounds[k]:bounds[k + 1]]
        stress = int(parts[nuclei[k]][-1])
        out.append((seg, stress))
    return out


def respell(phones):
    pieces = []
    for seg, stress in syllables_of(phones):
        text = ""
        for p in seg:
            base = re.sub(r"\d", "", p)
            if base in VOWEL_SOUNDS:
                text += VOWEL_SOUNDS[base] if p[-1] != "0" or base != "AH" else "uh"
            else:
                text += CONSONANT_SOUNDS.get(base, base.lower())
        pieces.append(text.upper() if stress == 1 else text)
    return " ".join(pieces)


def guess_syllables(word):
    word = re.sub(r"[^a-z]", "", word.lower())
    if not word:
        return 0
    groups = re.findall(r"[aeiouy]+", word)
    n = len(groups)
    if word.endswith("e") and not word.endswith(("le", "ee")) and n > 1:
        n -= 1
    return max(1, n)
