# Fun with Language

Fun with Language is a talking word tool with word games, made for Sona.
It has a dictionary, a thesaurus, spelling help for words you can only
spell by ear, word facts such as syllables and rhymes, a short grammar
guide, and seven word games.

It was inspired by the talking pocket dictionaries many blind people grew
up with, but it is its own program: its own name, menus, words and
sounds. Its word data comes only from free sources (see Licenses below).

## Starting it

On Sona: Games or Education in the menu, Fun with Language; or type
`fun-with-language` in a terminal. `fun-with-language WORD` opens the
Dictionary on that word.

Install it on Sona with Sona Manager (Popular Software, Made by the Sona
team) or `sona add fun-with-language`; remove it the same way
(`sona remove fun-with-language`).

## Keys

- Main menu: arrow keys and Enter, or the underlined letter alone:
  D Dictionary, T Thesaurus, S Spelling Help, I Word Info, G Grammar Guide,
  A Games, E Settings, Q Quit.
- Escape goes back one screen. F1 gives help for the screen you are on.
- Control+R repeats what was last said or shown.
- Control+C copies the definition (or the result shown). With text
  selected, it copies the selection as usual.
- Control+Q quits.
- In the Dictionary, Thesaurus and Word Info: type a word and press Enter.
  Alt+S spells the word letter by letter, Alt+P spells it with the
  phonetic alphabet (C as in Charlie), Alt+A says it aloud.
- Games menu: H Hangman, A Anagrams, B Word Builder, J Jumble,
  S Spelling Bee, Q Word Quiz, L Letter Race; Alt+V chooses the level.
  In a game, type your answer and press Enter. Alt+R repeats, Alt+N
  starts a new game.

## Speech and the screen reader

Every screen is an ordinary accessible window, so your screen reader
(Linda, Orca) reads it. Fun with Language also has its own voice, through
Speech Dispatcher, with its own rate and pitch. It uses Sona's Keynote
Gold retro voice when Sona's Retro voices are installed
(`sona add retro-voices`), and the default voice otherwise.

In Settings, "Who reads the screens" is one of:

- Let my screen reader read (the default). Its own voice then speaks only
  game words, game answers and sounds, unless you uncheck "Speak game
  words and answers with its own voice". The Spelling Bee always says its
  word, because the word is never shown.
- Speak by itself.
- Both.

## Tools

- Dictionary: meanings grouped by part of speech, most common first, with
  examples and words of the same meaning. "ran" finds "run", "geese"
  finds "goose".
- Thesaurus: same meaning, similar, opposite, broader and narrower words.
- Spelling Help: type a word the way it sounds. Hunspell and Double
  Metaphone sound codes together find even bad misspellings: "fonetik"
  finds "phonetic", "nolij" finds "knowledge", "numonia" finds
  "pneumonia". Enter on a suggestion looks it up.
- Word Info: letters, syllables, the word said in parts ("fuh NE tik",
  the strongest part in capitals), rhymes, and words with the same
  letters.
- Grammar Guide: twelve short topics, from nouns to commas to words that
  sound alike.

## Games

Each game has easy, medium and hard levels. Best scores are kept for each
game and level in `~/.local/share/fun-with-language/scores.json`.
Settings are in `~/.config/fun-with-language/settings.json`.

- Hangman: guess the word one letter at a time.
- Anagrams: find the other words made of exactly the same letters.
- Word Builder: build as many words as you can from a set of letters.
- Jumble: unscramble a mixed-up word. ? gives a hint, - skips.
- Spelling Bee: hear a word and its meaning, then spell it.
- Word Quiz: choose the right meaning of a word out of four.
- Letter Race (the quick letter game): one letter, a minute or so, as
  many words starting with it as you can.

## Licenses

The program is free software under the GNU General Public License,
version 3 or later (LICENSE).

Its word index is built when the package is built, from:

- WordNet 3.0, Princeton University: meanings, examples, parts of speech
  and the thesaurus. WordNet License (permissive, BSD-like).
- The CMU Pronouncing Dictionary, Carnegie Mellon University: sounds,
  syllables and rhymes. BSD 2-clause style license.
- Hunspell's en_US dictionary, from SCOWL by Kevin Atkinson and others:
  spelling. SCOWL license (permissive; BSD-like, MIT-like and
  public-domain parts).

Their full notices are in DATA-LICENSES.txt, and are installed with the
package in share/licenses/fun-with-language.

The sounds are made by `fun_with_language/sounds.py` (plain tones, no
recordings) and are under the program's license. The Grammar Guide and
all other text were written for Fun with Language. No Franklin or
Merriam-Webster names, sounds, screens or data are used.

## Building and testing

    nix build            # builds the word index, runs the unit tests
    nix flake check      # also the keyboard walk on a hidden display

The keyboard walk (tests/ui_test.py) runs inside the Nix build sandbox,
with its own hidden display, home folder, runtime folder and D-Bus, no
accessibility bus, a stand-in for speech and stand-in sound players.

Without Nix, build the index yourself and point the program at it:

    python3 -m fun_with_language.build_index --wordnet WORDNET/dict \
        --cmudict cmudict.dict --hunspell en_US.dic --out data/words.sqlite
    FWL_DB=data/words.sqlite python3 -m unittest discover -s tests
