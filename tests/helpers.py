import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from fun_with_language.lexicon import Lexicon  # noqa: E402

DB = os.environ.get("FWL_DB", os.path.join(os.path.dirname(HERE), "data", "words.sqlite"))


def lexicon():
    if not os.path.exists(DB):
        raise unittest.SkipTest("No word index; build it first (see README, Building).")
    return Lexicon(DB)
