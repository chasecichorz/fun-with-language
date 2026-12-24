# Fun with Language

Fun with Language is a talking word tool with word games, made for Sona.
It has a dictionary, a thesaurus, spelling help for words you can only
spell by ear, word facts such as syllables, split points, forms and
rhymes, a sound-by-sound phonics key, a wildcard search for crosswords,
a list of words people often mix up, your own word lists, a short
grammar guide, and sixteen word games.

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
  D Dictionary, T Thesaurus, S Spelling Help, I Word Info,
  O Sound by Sound, W Wildcard Search, X Mixed-up Words,
  M My Word List, R Recent Words, G Grammar Guide, A Games,
  E Settings, Q Quit.
- Escape goes back one screen. F1 gives help for the screen you are on.
- Control+R repeats what was last said or shown.
- Control+C copies the definition (or the result shown). With text
  selected, it copies the selection as usual.
- Control+Q quits.
- In the Dictionary, Thesaurus and Word Info: type a word and press Enter.
  Alt+W goes back to the word box. Alt+S spells the word letter by
  letter, Alt+P spells it with the phonetic alphabet (C as in Charlie),
  Alt+A says it aloud. Alt+M adds it to My Word List, Alt+X shows the
  words it is easy to mix up with, Alt+I lists the words of the result.
  In the Dictionary and Thesaurus, Alt+Y lists its word family.
- Looking up a word inside a result: in any result (Dictionary,
  Thesaurus, Word Info, Mixed-up Words, the Grammar Guide), move the
  caret to a word with the arrow keys and press Enter: the Dictionary
  looks it up. Escape comes back. Alt+M there adds the word at the
  caret to My Word List. Alt+I gives a list of the result's words
  instead, for those who prefer a list.
- Lists of words (Spelling Help, Wildcard Search, Recent Words, a word
  family, the words of a result): Enter looks the word up, Alt+M adds it
  to My Word List.
- Sound by Sound: type a word and press Enter, then the up and down
  arrows step through its sounds. Space or Alt+S says the sound again,
  Alt+H says the whole word.
- My Word List: Alt+A goes to the box for a new word, Enter on a word
  looks it up, Alt+R reads the list, Alt+V or Delete removes a word,
  Alt+C clears the list, Alt+S splits it into two lists, Alt+J joins
  them, Alt+W chooses which of the two you see.
- Games menu: H Hangman, A Anagrams, B Word Builder, J Jumble,
  S Spelling Bee, Q Word Quiz, L Letter Race, D Deduction,
  W Word Deduction, F Flashcards, T Letris, M Memory Challenge,
  E Word Blaster, R Word Train, K Keyboard Wizard, G Grammar Quiz.
  V chooses the level, U the words (the level's own, or My Word List),
  N the word length, and O lets Anagrams take words made from some of
  the letters.
- In a game, type your answer and press Enter. Alt+R repeats, Alt+N
  starts a new game, Alt+P pauses a game with a clock.
- Settings: Alt+R who reads the screens, Alt+G game speech, Alt+V voice, Alt+T rate,
  Alt+P pitch, Alt+U volume, Alt+S sounds, Alt+C sound scheme, Alt+H hear a
  test of the voice, Alt+O hear the sounds.

## Speech and the screen reader

Every screen is an ordinary accessible window, so your screen reader
(Linda, Orca) reads it. Fun with Language also has its own voice, through
Speech Dispatcher, with its own rate and pitch. It uses Sona's Keynote
Gold retro voice when Sona's Retro voices are installed
(`sona add retro-voices`), and the default voice otherwise.

Rate, pitch and volume in Settings change only its own voice, through
Speech Dispatcher; your screen reader keeps its own.

In Settings, "Who reads the screens" is one of:

- Let my screen reader read (the default). Its own voice then speaks only
  game words, game answers and sounds, unless you uncheck "Speak game
  words and answers with its own voice". The Spelling Bee always says its
  word, because the word is never shown.
- Speak by itself.
- Both.

Games with a clock (Letter Race, Letris, Word Blaster) always say their
news with the program's own voice, so the focus can stay in the answer
box while you type. Their clocks stop while help is open, and Alt+P
pauses them.

## Sounds

Short sounds go with right and wrong answers, a win, a hint, the clock,
and the falling letters and words of Letris and Word Blaster. There are
two sound schemes, with a sound for each of those:

- Soft (the default): gentle tones.
- 8-bit: like an old game console. Square and pulse waves, a triangle
  bass, short bursts of noise, a fast arpeggio for a win and a quick
  falling sweep for a drop.

To choose: Settings (E on the main menu), then Alt+C, Sound scheme, and
the up and down arrow keys. Each choice plays a short sample at once and
is saved. The button Hear the sounds (Alt+O) plays the sample again. The
8-bit sounds are as loud as the soft ones. Play sounds (Alt+S) turns
all the sounds off.

## Tools

- Dictionary: meanings grouped by part of speech, most common first, with
  examples and words of the same meaning. "ran" finds "run", "geese"
  finds "goose". It also gives the word's forms (run, runs, ran,
  running; goose, geese), words that sound the same, its word family,
  and says when the word is easy to mix up with another.
- Thesaurus: same meaning, similar, opposite, broader and narrower words,
  and the word family.
- Word family: the words of the same kind, from WordNet. For apple:
  pear, fig, banana and other kinds of edible fruit.
- Spelling Help: type a word the way it sounds. Hunspell and Double
  Metaphone sound codes together find even bad misspellings: "fonetik"
  finds "phonetic", "nolij" finds "knowledge", "numonia" finds
  "pneumonia". Enter on a suggestion looks it up.
- Word Info: letters, syllables, split points (where a written word may
  break at the end of a line: pho-net-ic), the word said in parts
  ("fuh NE tik", the strongest part in capitals), its forms, words that
  sound the same, rhymes, and words with the same letters.
- Sound by Sound: a word's sounds one at a time, each with an everyday
  word that has it: w, as in wet; e, as in bed; t, as in top.
- Wildcard Search, the crossword and pattern helper: ? stands for one
  letter and * for any number. "c?t" finds cat, cot and cut; "*tion",
  "un*" and "un*able" find endings, beginnings and middles. Most common
  words first.
- Mixed-up Words: words people often mix up, such as affect and effect,
  their, there and they're, accept and except, with each meaning, an
  example and often a tip. Over 160 written groups, and more words that
  sound the same from the CMU Pronouncing Dictionary.
- My Word List: your own words, names too. Kept in
  `~/.local/share/fun-with-language/my-words.json`. It can be split
  into two lists and joined again, and each game can use either list.
- Recent Words: the last 50 words you looked up, kept in
  `~/.local/share/fun-with-language/recent.json`.
- Grammar Guide: twelve short topics, from nouns to commas to words that
  sound alike.

## Games

Each game has easy, medium and hard levels. Best scores are kept for each
game and level in `~/.local/share/fun-with-language/scores.json`.
Settings are in `~/.config/fun-with-language/settings.json`. Games that
use words can take them from My Word List instead of the level's own,
and can keep to one word length.

- Hangman: guess the word one letter at a time.
- Anagrams: find the other words made of exactly the same letters, or,
  with "some of the letters" chosen, words made from part of them.
- Word Builder: build as many words as you can from a set of letters.
- Jumble: unscramble a mixed-up word. ? gives a hint, - skips.
- Spelling Bee: hear a word and its meaning, then spell it.
- Word Quiz: choose the right meaning of a word out of four.
- Letter Race (the quick letter game): one letter, a minute or so, as
  many words starting with it as you can.
- Deduction: guess a hidden word. Each guess tells how many letters are
  right and in the right place, and how many are right but elsewhere.
- Word Deduction: find a hidden word one letter at a time from its
  meaning, with clues: a vowel or a consonant, and before or after in
  the alphabet.
- Flashcards: hear a word, think of its meaning, press Enter to hear
  it, then say whether you knew it. Missed cards come back once.
- Letris: falling letters, by ear. Letters arrive one at a time, with
  a sound, and are said. Type words from the letters waiting before
  too many pile up. Alt+R says the letters waiting; there is time to
  hear, and Alt+P pauses.
- Memory Challenge: repeat a string of letters (or words, on hard) that
  grows by one each time.
- Word Blaster: words come in one at a time with a sound; type each
  before it lands.
- Word Train: each word starts with the last letter of the word before;
  you and the computer take turns.
- Keyboard Wizard: typing practice with letters, words or sentences,
  with accuracy and words a minute.
- Grammar Quiz: questions on the Grammar Guide's topics.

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

Split points use the en_US hyphenation patterns of the Hyphen library
(BSD-style), read through Pyphen.

Their full notices are in DATA-LICENSES.txt, and are installed with the
package in share/licenses/fun-with-language.

The sounds of both schemes are made by `fun_with_language/sounds.py`
(plain tones and console-style waves, no recordings) and are under the
program's license. The Grammar Guide, the
Grammar Quiz, the Mixed-up Words list and all other text were written for
Fun with Language. No Franklin or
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

The sounds are written when the package is built, both schemes at once:

    python3 -m fun_with_language.sounds fun_with_language/sounds

writes fun_with_language/sounds/soft and fun_with_language/sounds/8-bit.
Without them, the program writes them once into
~/.cache/fun-with-language/sounds. The tests compare the sounds by
numbers (length, peak, loudness, spectrum); they never play them.
