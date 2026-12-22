# Fun with Language: Double Metaphone.
#
# Written fresh for Fun with Language from Lawrence Philips' published
# description of the Double Metaphone algorithm (2000). It gives every word
# a primary and a secondary sound code, so that words that sound alike get
# the same code even when they are spelled very differently:
# "fonetik" and "phonetic" both come out as FNTK.
#
# Copyright (C) 2026 Chase and the Sona team. GPL-3.0-or-later.

VOWELS = set("AEIOUY")
SLAVO_GERMANIC = ("W", "K", "CZ", "WITZ")


class _Coder:
    def __init__(self, word):
        self.word = word.upper()
        self.length = len(self.word)
        self.last = self.length - 1
        # Padding so that look-ahead never runs off the end.
        self.padded = self.word + "     "
        self.primary = []
        self.secondary = []

    def at(self, start, *options):
        if start < 0:
            return False
        for opt in options:
            if self.padded[start:start + len(opt)] == opt:
                return True
        return False

    def ch(self, i):
        if 0 <= i < self.length:
            return self.word[i]
        return ""

    def vowel(self, i):
        return self.ch(i) in VOWELS and self.ch(i) != ""

    def add(self, main, alt=None):
        self.primary.append(main)
        self.secondary.append(main if alt is None else alt)

    def slavo_germanic(self):
        return any(s in self.word for s in SLAVO_GERMANIC)

    def code(self):
        w = self.word
        if not w:
            return "", ""
        i = 0
        if self.at(0, "GN", "KN", "PN", "WR", "PS"):
            i = 1
        if w[0] == "X":
            self.add("S")
            i = 1
        while i < self.length:
            c = w[i]
            if c in VOWELS:
                if i == 0:
                    self.add("A")
                i += 1
            elif c == "B":
                self.add("P")
                i += 2 if self.ch(i + 1) == "B" else 1
            elif c == "Ç":
                self.add("S")
                i += 1
            elif c == "C":
                i = self._c(i)
            elif c == "D":
                if self.at(i, "DG"):
                    if self.ch(i + 2) in ("I", "E", "Y") and self.ch(i + 2):
                        self.add("J")
                        i += 3
                    else:
                        self.add("TK")
                        i += 2
                elif self.at(i, "DT", "DD"):
                    self.add("T")
                    i += 2
                else:
                    self.add("T")
                    i += 1
            elif c == "F":
                self.add("F")
                i += 2 if self.ch(i + 1) == "F" else 1
            elif c == "G":
                i = self._g(i)
            elif c == "H":
                if (i == 0 or self.vowel(i - 1)) and self.vowel(i + 1):
                    self.add("H")
                    i += 2
                else:
                    i += 1
            elif c == "J":
                i = self._j(i)
            elif c == "K":
                self.add("K")
                i += 2 if self.ch(i + 1) == "K" else 1
            elif c == "L":
                if self.ch(i + 1) == "L":
                    if ((i == self.length - 3 and self.at(i - 1, "ILLO", "ILLA", "ALLE"))
                            or ((self.at(self.last - 1, "AS", "OS") or self.ch(self.last) in ("A", "O"))
                                and self.at(i - 1, "ALLE"))):
                        self.add("L", "")
                        i += 2
                        continue
                    i += 2
                else:
                    i += 1
                self.add("L")
            elif c == "M":
                self.add("M")
                if ((self.at(i - 1, "UMB") and (i + 1 == self.last or self.at(i + 2, "ER")))
                        or self.ch(i + 1) == "M"):
                    i += 2
                else:
                    i += 1
            elif c == "N":
                self.add("N")
                i += 2 if self.ch(i + 1) == "N" else 1
            elif c == "Ñ":
                self.add("N")
                i += 1
            elif c == "P":
                if self.ch(i + 1) == "H":
                    self.add("F")
                    i += 2
                else:
                    self.add("P")
                    i += 2 if self.ch(i + 1) in ("P", "B") else 1
            elif c == "Q":
                self.add("K")
                i += 2 if self.ch(i + 1) == "Q" else 1
            elif c == "R":
                if (i == self.last and not self.slavo_germanic()
                        and self.at(i - 2, "IE") and not self.at(i - 4, "ME", "MA")):
                    self.add("", "R")
                else:
                    self.add("R")
                i += 2 if self.ch(i + 1) == "R" else 1
            elif c == "S":
                i = self._s(i)
            elif c == "T":
                if self.at(i, "TION", "TIA", "TCH"):
                    self.add("X")
                    i += 3
                elif self.at(i, "TH", "TTH"):
                    if self.at(i + 2, "OM", "AM") or self.at(0, "VAN ", "VON ", "SCH"):
                        self.add("T")
                    else:
                        self.add("0", "T")
                    i += 2
                else:
                    self.add("T")
                    i += 2 if self.ch(i + 1) in ("T", "D") else 1
            elif c == "V":
                self.add("F")
                i += 2 if self.ch(i + 1) == "V" else 1
            elif c == "W":
                if self.at(i, "WR"):
                    self.add("R")
                    i += 2
                    continue
                if i == 0 and (self.vowel(i + 1) or self.at(i, "WH")):
                    if self.vowel(i + 1):
                        self.add("A", "F")
                    else:
                        self.add("A")
                if ((i == self.last and self.vowel(i - 1))
                        or self.at(i - 1, "EWSKI", "EWSKY", "OWSKI", "OWSKY")
                        or self.at(0, "SCH")):
                    self.add("", "F")
                    i += 1
                elif self.at(i, "WICZ", "WITZ"):
                    self.add("TS", "FX")
                    i += 4
                else:
                    i += 1
            elif c == "X":
                if not (i == self.last and (self.at(i - 3, "IAU", "EAU") or self.at(i - 2, "AU", "OU"))):
                    self.add("KS")
                i += 2 if self.ch(i + 1) in ("C", "X") else 1
            elif c == "Z":
                if self.ch(i + 1) == "H":
                    self.add("J")
                    i += 2
                    continue
                if self.at(i + 1, "ZO", "ZI", "ZA") or (self.slavo_germanic() and i > 0 and self.ch(i - 1) != "T"):
                    self.add("S", "TS")
                else:
                    self.add("S")
                i += 2 if self.ch(i + 1) == "Z" else 1
            else:
                i += 1
        return "".join(self.primary)[:6], "".join(self.secondary)[:6]

    def _c(self, i):
        w = self.word
        if (i > 1 and not self.vowel(i - 2) and self.at(i - 1, "ACH")
                and self.ch(i + 2) != "I" and (self.ch(i + 2) != "E" or self.at(i - 2, "BACHER", "MACHER"))):
            self.add("K")
            return i + 2
        if i == 0 and self.at(i, "CAESAR"):
            self.add("S")
            return i + 2
        if self.at(i, "CHIA"):
            self.add("K")
            return i + 2
        if self.at(i, "CH"):
            if i > 0 and self.at(i, "CHAE"):
                self.add("K", "X")
                return i + 2
            if (i == 0 and (self.at(i + 1, "HARAC", "HARIS") or self.at(i + 1, "HOR", "HYM", "HIA", "HEM"))
                    and not self.at(0, "CHORE")):
                self.add("K")
                return i + 2
            if (self.at(0, "VAN ", "VON ", "SCH") or self.at(i - 2, "ORCHES", "ARCHIT", "ORCHID")
                    or self.at(i + 2, "T", "S")
                    or ((self.at(i - 1, "A", "O", "U", "E") or i == 0)
                        and self.at(i + 2, "L", "R", "N", "M", "B", "H", "F", "V", "W", " "))):
                self.add("K")
            elif i > 0:
                if self.at(0, "MC"):
                    self.add("K")
                else:
                    self.add("X", "K")
            else:
                self.add("X")
            return i + 2
        if self.at(i, "CZ") and not self.at(i - 2, "WICZ"):
            self.add("S", "X")
            return i + 2
        if self.at(i + 1, "CIA"):
            self.add("X")
            return i + 3
        if self.at(i, "CC") and not (i == 1 and w[0] == "M"):
            if self.ch(i + 2) in ("I", "E", "H") and self.ch(i + 2) and not self.at(i + 2, "HU"):
                if (i == 1 and self.ch(i - 1) == "A") or self.at(i - 1, "UCCEE", "UCCES"):
                    self.add("KS")
                else:
                    self.add("X")
                return i + 3
            self.add("K")
            return i + 2
        if self.at(i, "CK", "CG", "CQ"):
            self.add("K")
            return i + 2
        if self.at(i, "CI", "CE", "CY"):
            if self.at(i, "CIO", "CIE", "CIA"):
                self.add("S", "X")
            else:
                self.add("S")
            return i + 2
        self.add("K")
        if self.at(i + 1, " C", " Q", " G"):
            return i + 3
        if self.at(i + 1, "C", "K", "Q") and not self.at(i + 1, "CE", "CI"):
            return i + 2
        return i + 1

    def _g(self, i):
        if self.ch(i + 1) == "H":
            if i > 0 and not self.vowel(i - 1):
                self.add("K")
                return i + 2
            if i == 0:
                if self.ch(i + 2) == "I":
                    self.add("J")
                else:
                    self.add("K")
                return i + 2
            if ((i > 1 and self.at(i - 2, "B", "H", "D"))
                    or (i > 2 and self.at(i - 3, "B", "H", "D"))
                    or (i > 3 and self.at(i - 4, "B", "H"))):
                return i + 2
            if i > 2 and self.ch(i - 1) == "U" and self.at(i - 3, "C", "G", "L", "R", "T"):
                self.add("F")
            elif i > 0 and self.ch(i - 1) != "I":
                self.add("K")
            return i + 2
        if self.ch(i + 1) == "N":
            if i == 1 and self.vowel(0) and not self.slavo_germanic():
                self.add("KN", "N")
            elif not self.at(i + 2, "EY") and self.ch(i + 1) != "Y" and not self.slavo_germanic():
                self.add("N", "KN")
            else:
                self.add("KN")
            return i + 2
        if self.at(i + 1, "LI") and not self.slavo_germanic():
            self.add("KL", "L")
            return i + 2
        if i == 0 and (self.ch(i + 1) == "Y" or self.at(i + 1, "ES", "EP", "EB", "EL", "EY", "IB", "IL", "IN", "IE", "EI", "ER")):
            self.add("K", "J")
            return i + 2
        if ((self.at(i + 1, "ER") or self.ch(i + 1) == "Y")
                and not self.at(0, "DANGER", "RANGER", "MANGER")
                and not self.at(i - 1, "E", "I") and not self.at(i - 1, "RGY", "OGY")):
            self.add("K", "J")
            return i + 2
        if self.at(i + 1, "E", "I", "Y") or self.at(i - 1, "AGGI", "OGGI"):
            if self.at(0, "VAN ", "VON ", "SCH") or self.at(i + 1, "ET"):
                self.add("K")
            elif self.at(i + 1, "IER "):
                self.add("J")
            else:
                self.add("J", "K")
            return i + 2
        self.add("K")
        return i + 2 if self.ch(i + 1) == "G" else i + 1

    def _j(self, i):
        if self.at(i, "JOSE") or self.at(0, "SAN "):
            if (i == 0 and self.ch(i + 4) == " ") or self.at(0, "SAN "):
                self.add("H")
            else:
                self.add("J", "H")
            return i + 1
        if i == 0 and not self.at(i, "JOSE"):
            self.add("J", "A")
        elif self.vowel(i - 1) and not self.slavo_germanic() and self.ch(i + 1) in ("A", "O") and self.ch(i + 1):
            self.add("J", "H")
        elif i == self.last:
            self.add("J", "")
        elif not self.at(i + 1, "L", "T", "K", "S", "N", "M", "B", "Z") and not self.at(i - 1, "S", "K", "L"):
            self.add("J")
        return i + 2 if self.ch(i + 1) == "J" else i + 1

    def _s(self, i):
        if self.at(i - 1, "ISL", "YSL"):
            return i + 1
        if i == 0 and self.at(i, "SUGAR"):
            self.add("X", "S")
            return i + 1
        if self.at(i, "SH"):
            if self.at(i + 1, "HEIM", "HOEK", "HOLM", "HOLZ"):
                self.add("S")
            else:
                self.add("X")
            return i + 2
        if self.at(i, "SIO", "SIA", "SIAN"):
            if self.slavo_germanic():
                self.add("S")
            else:
                self.add("S", "X")
            return i + 3
        if (i == 0 and self.at(i + 1, "M", "N", "L", "W")) or self.at(i + 1, "Z"):
            self.add("S", "X")
            return i + 2 if self.at(i + 1, "Z") else i + 1
        if self.at(i, "SC"):
            if self.ch(i + 2) == "H":
                if self.at(i + 3, "OO", "ER", "EN", "UY", "ED", "EM"):
                    if self.at(i + 3, "ER", "EN"):
                        self.add("X", "SK")
                    else:
                        self.add("SK")
                    return i + 3
                if i == 0 and not self.vowel(3) and self.ch(3) != "W":
                    self.add("X", "S")
                else:
                    self.add("X")
                return i + 3
            if self.ch(i + 2) in ("I", "E", "Y") and self.ch(i + 2):
                self.add("S")
                return i + 3
            self.add("SK")
            return i + 3
        if i == self.last and self.at(i - 2, "AI", "OI"):
            self.add("", "S")
        else:
            self.add("S")
        return i + 2 if self.ch(i + 1) in ("S", "Z") and self.ch(i + 1) else i + 1


def double_metaphone(word):
    """Return (primary, secondary) sound codes for an English word."""
    letters = "".join(ch for ch in word if ch.isalpha() or ch == " ")
    return _Coder(letters.strip()).code()
