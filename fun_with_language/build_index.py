# Fun with Language: builds the word index (one SQLite file) from free data.
#
#   python3 -m fun_with_language.build_index \
#       --wordnet WORDNET_DICT_FOLDER --cmudict cmudict.dict \
#       --hunspell en_US.dic --out words.sqlite
#
# WordNet 3.0 (Princeton University, WordNet License) gives the meanings,
# examples, parts of speech, synonyms, antonyms and broader words.
# The CMU Pronouncing Dictionary (BSD-style license) gives the sounds,
# syllables and rhymes. Hunspell's en_US word list (SCOWL, BSD-style and
# public-domain parts) adds everyday words. The package build runs this, so
# the program itself only reads the finished index.
#
# Copyright (C) 2026 Chase and the Sona team. GPL-3.0-or-later.

import argparse
import os
import re
import sqlite3
import sys

from .metaphone import double_metaphone

POS_FILES = {"n": "noun", "v": "verb", "a": "adj", "r": "adv"}
POS_NUM = {"n": 1, "v": 2, "a": 3, "s": 3, "r": 4}

SCHEMA = """
CREATE TABLE words (
    word TEXT PRIMARY KEY,
    in_wordnet INTEGER NOT NULL DEFAULT 0,
    in_cmu INTEGER NOT NULL DEFAULT 0,
    in_hunspell INTEGER NOT NULL DEFAULT 0,
    freq INTEGER NOT NULL DEFAULT 0,
    mp1 TEXT, mp2 TEXT, sorted TEXT, length INTEGER
);
CREATE TABLE synsets (
    id INTEGER PRIMARY KEY, pos TEXT, lexname TEXT, gloss TEXT, lemmas TEXT
);
CREATE TABLE senses (
    word TEXT, pos TEXT, synset INTEGER, rank INTEGER
);
CREATE TABLE pointers (src INTEGER, kind TEXT, dst INTEGER);
CREATE TABLE antonyms (word TEXT, pos TEXT, antonym TEXT);
CREATE TABLE exceptions (form TEXT, pos TEXT, base TEXT);
CREATE TABLE pron (word TEXT, variant INTEGER, phones TEXT, rhyme TEXT, syllables INTEGER);
CREATE TABLE info (key TEXT PRIMARY KEY, value TEXT);
"""

INDEXES = """
CREATE INDEX senses_word ON senses(word);
CREATE INDEX pointers_src ON pointers(src);
CREATE INDEX antonyms_word ON antonyms(word);
CREATE INDEX exceptions_form ON exceptions(form);
CREATE INDEX exceptions_base ON exceptions(base);
CREATE INDEX pron_word ON pron(word);
CREATE INDEX pron_rhyme ON pron(rhyme);
CREATE INDEX pron_phones ON pron(phones);
CREATE INDEX words_mp1 ON words(mp1);
CREATE INDEX words_mp2 ON words(mp2);
CREATE INDEX words_sorted ON words(sorted);
CREATE INDEX words_length ON words(length, freq);
"""

KEEP_POINTERS = {"@", "@i", "~", "&", "^", "+", "=", "\\", "*", ">", "#m", "#p", "%p", "%m"}


def lemma_text(raw):
    """WordNet writes multi-word lemmas with underscores, adjectives may
    carry a marker such as (a)."""
    raw = re.sub(r"\([a-z]+\)$", "", raw)
    return raw.replace("_", " ").lower()


def synset_id(offset, pos):
    return int(offset) * 10 + POS_NUM[pos]


def rhyme_part(phones):
    """The sounds from the last stressed vowel to the end: what rhymes."""
    parts = phones.split()
    last = None
    for i, p in enumerate(parts):
        if p[-1] in "12":
            last = i
    if last is None:
        for i, p in enumerate(parts):
            if p[-1].isdigit():
                last = i
    if last is None:
        return ""
    return " ".join(re.sub(r"\d", "", p) for p in parts[last:])


def read_wordnet(folder, db, words):
    lexnames = {}
    path = os.path.join(folder, "lexnames")
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            bits = line.split()
            if len(bits) >= 2:
                lexnames[int(bits[0])] = bits[1].split(".", 1)[-1]
    for pos, name in POS_FILES.items():
        with open(os.path.join(folder, "data." + name), encoding="latin-1") as f:
            for line in f:
                if line.startswith("  "):
                    continue
                head, _, gloss = line.partition(" | ")
                bits = head.split()
                offset, lexfile, sstype = bits[0], int(bits[1]), bits[2]
                wcount = int(bits[3], 16)
                lemmas = [lemma_text(bits[4 + 2 * k]) for k in range(wcount)]
                k = 4 + 2 * wcount
                pcount = int(bits[k])
                k += 1
                sid = synset_id(offset, sstype)
                for _ in range(pcount):
                    sym, dst, dpos, st = bits[k:k + 4]
                    k += 4
                    if sym == "!":
                        s, t = int(st[:2], 16), int(st[2:], 16)
                        db.execute("INSERT INTO antonyms VALUES (?, ?, ?)",
                                   (lemmas[s - 1], pos, "\0%s %s %d" % (dst, dpos, t)))
                    elif sym in KEEP_POINTERS:
                        db.execute("INSERT INTO pointers VALUES (?, ?, ?)",
                                   (sid, sym, synset_id(dst, dpos)))
                db.execute("INSERT INTO synsets VALUES (?, ?, ?, ?, ?)",
                           (sid, "a" if sstype == "s" else pos,
                            lexnames.get(lexfile, ""), gloss.strip(), "\t".join(lemmas)))
        with open(os.path.join(folder, "index." + name), encoding="latin-1") as f:
            for line in f:
                if line.startswith("  "):
                    continue
                bits = line.split()
                lemma = lemma_text(bits[0])
                count = int(bits[2])
                offsets = bits[-count:]
                for rank, off in enumerate(offsets):
                    # Satellite adjectives are stored as "s" in data.adj.
                    db.execute("INSERT INTO senses VALUES (?, ?, ?, ?)",
                               (lemma, pos, int(off) * 10 + POS_NUM[pos], rank))
                words.setdefault(lemma, {})["wn"] = 1
        exc = os.path.join(folder, name + ".exc")
        if os.path.exists(exc):
            for line in open(exc, encoding="latin-1"):
                bits = line.split()
                for base in bits[1:]:
                    db.execute("INSERT INTO exceptions VALUES (?, ?, ?)",
                               (lemma_text(bits[0]), pos, lemma_text(base)))
    # Antonyms were stored as "offset pos word-number": turn into words.
    rows = db.execute("SELECT rowid, antonym FROM antonyms").fetchall()
    for rowid, ref in rows:
        off, dpos, t = ref[1:].split()
        got = db.execute("SELECT lemmas FROM synsets WHERE id = ?",
                         (synset_id(off, dpos),)).fetchone()
        if got:
            name = got[0].split("\t")[int(t) - 1]
            db.execute("UPDATE antonyms SET antonym = ? WHERE rowid = ?", (name, rowid))
        else:
            db.execute("DELETE FROM antonyms WHERE rowid = ?", (rowid,))
    # How often each word was seen in the tagged texts WordNet counted.
    cnt = os.path.join(folder, "cntlist.rev")
    if os.path.exists(cnt):
        for line in open(cnt, encoding="latin-1"):
            bits = line.split()
            if len(bits) == 3:
                lemma = lemma_text(bits[0].split("%")[0])
                if lemma in words:
                    words[lemma]["freq"] = words[lemma].get("freq", 0) + int(bits[2])


def read_cmudict(path, db, words):
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.split("#")[0].strip()
            if not line or line.startswith(";;;"):
                continue
            head, _, phones = line.partition(" ")
            m = re.match(r"^(.*?)(?:\((\d+)\))?$", head)
            word, variant = m.group(1).lower(), int(m.group(2) or 1)
            if not re.match(r"^[a-z][a-z'\-.]*$", word):
                continue
            phones = phones.strip()
            syll = sum(1 for p in phones.split() if p[-1].isdigit())
            db.execute("INSERT INTO pron VALUES (?, ?, ?, ?, ?)",
                       (word, variant, phones, rhyme_part(phones), syll))
            words.setdefault(word, {})["cmu"] = 1


def read_hunspell(path, words):
    with open(path, encoding="utf-8", errors="replace") as f:
        first = True
        for line in f:
            line = line.strip()
            if first:
                first = False
                if line.isdigit():
                    continue
            word = line.split("/")[0].strip()
            if word and not word.startswith("#"):
                key = word.lower() if word.islower() else word
                words.setdefault(key, {})["hun"] = 1


def build(wordnet, cmudict, hunspell, out):
    if os.path.exists(out):
        os.unlink(out)
    db = sqlite3.connect(out)
    db.executescript(SCHEMA)
    words = {}
    read_wordnet(wordnet, db, words)
    read_cmudict(cmudict, db, words)
    if hunspell:
        read_hunspell(hunspell, words)
    for word, w in words.items():
        letters = re.sub(r"[^a-z]", "", word.lower())
        mp1, mp2 = double_metaphone(letters) if letters else ("", "")
        db.execute("INSERT OR REPLACE INTO words VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                   (word, w.get("wn", 0), w.get("cmu", 0), w.get("hun", 0), w.get("freq", 0),
                    mp1, mp2, "".join(sorted(letters)) if letters == word else None,
                    len(word)))
    db.executescript(INDEXES)
    db.execute("INSERT INTO info VALUES ('sources', 'WordNet 3.0; CMU Pronouncing Dictionary; Hunspell en_US')")
    db.commit()
    db.execute("VACUUM")
    db.close()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build the Fun with Language word index.")
    ap.add_argument("--wordnet", required=True, help="WordNet dict folder")
    ap.add_argument("--cmudict", required=True, help="cmudict.dict")
    ap.add_argument("--hunspell", help="en_US.dic")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    build(a.wordnet, a.cmudict, a.hunspell, a.out)
    print("Wrote", a.out, os.path.getsize(a.out) // 1024, "KB", file=sys.stderr)


if __name__ == "__main__":
    main()
