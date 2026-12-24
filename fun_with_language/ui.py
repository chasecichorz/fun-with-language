# Fun with Language: the window.
#
# Every screen is a plain GTK window part that a screen reader reads:
# buttons, labelled text boxes, lists and read-only text. Keys:
#   letters and Alt+letter  the underlined letter of a menu item or button
#   Escape                  back one screen
#   F1                      help for this screen
#   Control+R               repeat what was last said or shown
#   Control+C               copy the definition (or the result shown)
#   Control+Q               quit
#   Enter in a result       look up the word at the caret
#
# Copyright (C) 2026 Chase and the Sona team. GPL-3.0-or-later.

import os
import random
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from . import __version__  # noqa: E402
from . import tools  # noqa: E402
from .games import GAMES, LEVEL_NAMES, LEVELS, Scores  # noqa: E402
from .grammar import TOPICS  # noqa: E402
from .lexicon import POS_NAMES, POS_ORDER, Lexicon  # noqa: E402
from .mixedup import MixedUp  # noqa: E402
from .sounds import SCHEMES, Player  # noqa: E402
from .speech import (KEYNOTE_MODULE, MODES, Settings, Speaker, phonetic,  # noqa: E402
                     spelled, spelled_spoken)

APP_NAME = "Fun with Language"

MAIN_HELP = """Fun with Language is a talking word tool with word games.
Choose a part with the arrow keys and Enter, or press its underlined letter.
D: Dictionary, meanings of a word.
T: Thesaurus, words that mean the same or the opposite.
S: Spelling Help, for a word you can only spell by ear.
I: Word Info, syllables, split points, forms, rhymes and sounds.
O: Sound by Sound, a word's sounds one at a time.
W: Wildcard Search, the crossword helper.
X: Mixed-up Words, words people often mix up.
M: My Word List, your own words, for the games too.
R: Recent Words, the last 50 words you looked up.
G: Grammar Guide.
A: Games.
E: Settings, the voice, the sounds and who reads the screens.
Keys everywhere: Escape goes back. F1 gives help. Control+R repeats. Control+C copies a definition. Control+Q quits.
In any result, move to a word and press Enter to look it up in the Dictionary."""

RESULT_KEYS = ("In the result, move to a word with the arrow keys and press Enter to look it up; "
               "Escape then comes back. Alt+I lists the words of the result. Alt+M adds the word "
               "at the caret, or the word looked up, to My Word List.")

LOOKUP_HELP = {
    "dictionary": "Type a word and press Enter to hear its meanings, sorted by part of speech, with examples "
                  "and its forms. Then read the meanings with the arrow keys. Alt+S spells the word letter by "
                  "letter, Alt+P spells it with the phonetic alphabet, Alt+A says it aloud. Alt+X shows words "
                  "it is easy to mix up with, and Alt+Y its word family, the words of the same kind. "
                  "Control+C copies the definition. " + RESULT_KEYS,
    "thesaurus": "Type a word and press Enter for words that mean the same, words that mean the opposite, "
                 "broader and narrower words, and its word family (Alt+Y). " + RESULT_KEYS,
    "spelling": "Type a word the way it sounds, and press Enter. If it is spelled right you are told so. "
                "If not, a list of words it may be comes up: choose one with the arrow keys and press Enter "
                "to look it up in the Dictionary.",
    "info": "Type a word and press Enter for its letters, its syllables, where it may be split, how it "
            "sounds in parts, its forms, words that sound the same, words that rhyme with it, and words "
            "made from the same letters. " + RESULT_KEYS,
}


def make_text_view(name):
    view = Gtk.TextView()
    view.set_editable(False)
    view.set_cursor_visible(True)
    view.set_wrap_mode(Gtk.WrapMode.WORD)
    view.set_left_margin(8)
    view.set_right_margin(8)
    view.get_accessible().set_name(name)
    scroller = Gtk.ScrolledWindow()
    scroller.set_vexpand(True)
    scroller.set_hexpand(True)
    scroller.add(view)
    return view, scroller


def set_text(view, text):
    buf = view.get_buffer()
    buf.set_text(text)
    buf.place_cursor(buf.get_start_iter())


def get_text(view):
    buf = view.get_buffer()
    return buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)


def caret_word(view):
    """The word at the caret of a text view."""
    buf = view.get_buffer()
    offset = buf.get_iter_at_mark(buf.get_insert()).get_offset()
    return tools.word_at(get_text(view), offset)


def is_enter(event):
    state = event.state & Gtk.accelerator_get_default_mod_mask()
    return event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and not state


def make_list(name):
    lst = Gtk.ListBox()
    lst.get_accessible().set_name(name)
    scroller = Gtk.ScrolledWindow()
    scroller.set_vexpand(True)
    scroller.set_hexpand(True)
    scroller.add(lst)
    return lst, scroller


def fill_list(lst, items):
    for child in lst.get_children():
        lst.remove(child)
    for text in items:
        label = Gtk.Label(label=text)
        label.set_xalign(0)
        row = Gtk.ListBoxRow()
        row.add(label)
        row.get_accessible().set_name(text)
        lst.add(row)
    lst.show_all()


def name_combo(combo, name):
    """A combo box is a button inside. Both get the name and the current
    choice ("Sound scheme: Soft, gentle tones"), kept up to date, so a
    screen reader says what is chosen (as Sona Manager does)."""
    def apply(*_):
        text = combo.get_active_text() or ""
        full = "%s: %s" % (name, text) if text else name
        combo.get_accessible().set_name(full)

        def each(w):
            if isinstance(w, Gtk.ToggleButton):
                w.get_accessible().set_name(full)
            elif isinstance(w, Gtk.Container):
                w.forall(each)
        combo.forall(each)
    apply()
    combo.connect("realize", apply)
    combo.connect("changed", apply)


def labelled(text, widget):
    row = Gtk.Box(spacing=6)
    label = Gtk.Label.new_with_mnemonic(text)
    label.set_mnemonic_widget(widget)
    row.pack_start(label, False, False, 0)
    row.pack_start(widget, True, True, 0)
    return row


class Page(Gtk.Box):
    title = ""
    help = ""
    is_menu = False

    def __init__(self, app):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.app = app
        self.name = ""
        self.set_border_width(12)
        self.last_said = ""
        self.mnemonics = {}
        self.returning = False  # True while Escape brings the page back

    def heading(self, text):
        label = Gtk.Label(label=text)
        label.set_xalign(0)
        label.get_style_context().add_class("title")
        attrs = "<span size='x-large' weight='bold'>%s</span>" % GLib.markup_escape_text(text)
        label.set_markup(attrs)
        self.pack_start(label, False, False, 0)
        return label

    def button(self, text, callback, box=None):
        b = Gtk.Button.new_with_mnemonic(text)
        b.connect("clicked", lambda *_: callback())
        (box or self).pack_start(b, False, False, 0)
        key = b.get_child().get_mnemonic_keyval() if b.get_child() else 0
        if key:
            self.mnemonics[Gdk.keyval_to_lower(key)] = b
        return b

    def word_keys(self, view):
        """Enter on a word in this text view looks it up."""
        view.connect("key-press-event", self._view_key)

    def _view_key(self, view, event):
        if is_enter(event):
            word = caret_word(view)
            if word:
                self.app.follow(word, self.name)
            else:
                self.app.sound("bump")
            return True
        return False

    def shown(self):
        """Called when the page comes up; returns the widget to focus."""
        return None

    def repeat_text(self):
        return self.last_said

    def copy_text(self):
        return ""


class MenuPage(Page):
    is_menu = True

    def __init__(self, app, title, items, help_text):
        super().__init__(app)
        self.title = title
        self.help = help_text
        self.heading(title)
        self.first = None
        self.buttons = []
        for text, cb in items:
            b = self.button(text, cb)
            self.buttons.append(b)
            if self.first is None:
                self.first = b
        self.focus_row = 0

    def shown(self):
        return self.first


class LookupPage(Page):
    """A word box and a result. Dictionary, Thesaurus and Word Info."""

    kind = ""
    result_name = "Result"
    has_family = False

    def __init__(self, app, title):
        super().__init__(app)
        self.title = title
        self.help = LOOKUP_HELP[self.kind]
        self.heading(title)
        self.entry = Gtk.Entry()
        self.entry.set_activates_default(False)
        self.entry.connect("activate", lambda *_: self.look_up())
        self.entry.get_accessible().set_name("Word")
        self.pack_start(labelled("_Word:", self.entry), False, False, 0)
        buttons = Gtk.Box(spacing=6)
        self.button("_Look up", self.look_up, buttons)
        self.button("_Spell it", self.spell, buttons)
        self.button("_Phonetic", self.spell_phonetic, buttons)
        self.button("Say it _aloud", self.say_aloud, buttons)
        self.pack_start(buttons, False, False, 0)
        more = Gtk.Box(spacing=6)
        self.button("Add to _my words", self.add_word, more)
        self.button("Words _in it", self.words_in_it, more)
        self.button("Mi_xed-up words", self.mixed_up, more)
        if self.has_family:
            self.button("Word famil_y", self.family, more)
        self.pack_start(more, False, False, 0)
        self.result, scroller = make_text_view(self.result_name)
        self.word_keys(self.result)
        self.pack_start(scroller, True, True, 0)
        self.word = ""
        self.headword = ""
        self.text = ""

    def shown(self):
        if self.returning and self.text:
            return self.result
        return self.entry

    def current_word(self):
        return self.entry.get_text().strip() or self.headword

    def look_up(self, word=None):
        if word is not None:
            self.entry.set_text(word)
        word = self.entry.get_text().strip()
        if not word:
            self.app.tell("Type a word first.")
            return
        self.word = word
        text, found = self.compute(word)
        self.text = text
        set_text(self.result, text)
        self.last_said = text
        self.app.sound("open" if found else "bump")
        self.app.say(text)
        if found:
            if self.app.lex.is_word(self.headword or word):
                self.app.recent.add(self.headword or word)
            self.result.grab_focus()

    def compute(self, word):
        raise NotImplementedError

    def spell(self):
        w = self.current_word()
        if w:
            self.show_line("%s is spelled %s." % (w, spelled(w)),
                           "%s is spelled: %s." % (w, spelled_spoken(w)))

    def spell_phonetic(self):
        w = self.current_word()
        if w:
            text = "%s: %s." % (w, phonetic(w))
            self.show_line(text, text)

    def say_aloud(self):
        w = self.current_word()
        if w:
            self.app.speaker.say(w, force=True)

    def show_line(self, shown, spoken):
        """Adds a line at the top of the result and reads it."""
        set_text(self.result, shown + ("\n\n" + self.text if self.text else ""))
        self.last_said = shown
        self.app.say(spoken, kind="game")
        self.result.grab_focus()

    def chosen_word(self):
        """The word at the caret when the result has the focus, otherwise
        the word looked up (or typed)."""
        if self.app.window.get_focus() is self.result:
            w = caret_word(self.result)
            if w:
                return w
        return self.headword or self.entry.get_text().strip()

    def add_word(self):
        self.app.add_to_my_words(self.chosen_word())

    def words_in_it(self):
        text = get_text(self.result)
        words = tools.words_in(text)
        if not words:
            self.app.tell("Look up a word first.")
            return
        self.app.show_words("Words in the result", words,
                            "The words of the result, each once. Press Enter on one to look it up.",
                            self.name)

    def mixed_up(self):
        w = self.current_word()
        if not w:
            self.app.tell("Type a word first.")
            return
        self.app.open_page("mixedup", return_to=self.name)
        self.app.pages["mixedup"].find(w)

    def family(self):
        w = self.current_word()
        groups = self.app.lex.family(w) if w else []
        if not groups:
            self.app.tell("No word family was found for %s." % (w or "that"))
            return
        words = []
        for _, ws in groups:
            words += [x for x in ws if x not in words]
        kinds = ", ".join(k for k, _ in groups)
        self.app.show_words("Word family of %s" % w, words,
                            "Words of the same kind as %s: other kinds of %s. Press Enter on one to look it up."
                            % (w, kinds), self.name)

    def family_line(self, word):
        groups = self.app.lex.family(word)
        if not groups:
            return None
        kind, words = groups[0]
        return "Word family, other kinds of %s: %s. Alt+Y lists them all." % (kind, ", ".join(words[:8]))

    def mixed_line(self, word):
        others = self.app.mixedup.others(word)
        if not others:
            return None
        return "This word is easy to mix up with %s: press Alt+X." % ", ".join(others[:4])

    def copy_text(self):
        return self.text


class DictionaryPage(LookupPage):
    kind = "dictionary"
    result_name = "Meanings"
    has_family = True

    def compute(self, word):
        lex = self.app.lex
        head, meanings = lex.define(word)
        if not head:
            sugg = self.app.speller.suggest(word, 5)
            text = "%s is not in the dictionary." % word
            if sugg:
                text += " Did you mean: %s? Spelling Help on the main menu finds more." % ", ".join(sugg)
            self.headword = ""
            return text, False
        self.headword = head
        lines = []
        if head != lex.clean(word):
            lines.append("%s is a form of %s." % (word, head))
        lines.append(head)
        count = sum(len(v) for v in meanings.values())
        parts = [POS_NAMES[p] for p in POS_ORDER if p in meanings]
        lines.append("%d %s, as %s." % (count, "meaning" if count == 1 else "meanings", ", ".join(parts)))
        mixed = self.mixed_line(head)
        if mixed:
            lines.append(mixed)
        for pos in POS_ORDER:
            if pos not in meanings:
                continue
            lines.append("")
            lines.append("%s:" % POS_NAMES[pos].capitalize())
            for n, m in enumerate(meanings[pos], 1):
                lines.append("%d. %s." % (n, m.definition.rstrip(".")))
                for ex in m.examples:
                    lines.append("    For example: %s." % ex.rstrip("."))
                if m.synonyms:
                    lines.append("    Same meaning: %s." % ", ".join(m.synonyms[:6]))
        extra = []
        forms = tools.forms_text(lex, head, self.app.speller.is_correct)
        if forms:
            extra.append("Forms: " + forms)
        homs = lex.homophones(head)
        if homs:
            extra.append("Sounds like: %s." % ", ".join(homs[:6]))
        fam = self.family_line(head)
        if fam:
            extra.append(fam)
        if extra:
            lines.append("")
            lines += extra
        return "\n".join(lines), True

    def back(self):
        """Escape after following a word goes back to where it came from."""
        return self.app.trail_back()

    def copy_text(self):
        if self.headword:
            return self.app.lex.definition_text(self.word or self.headword)
        return self.text


class ThesaurusPage(LookupPage):
    kind = "thesaurus"
    result_name = "Related words"
    has_family = True
    GROUPS = [("synonyms", "Same meaning"), ("similar", "Similar"), ("antonyms", "Opposite"),
              ("broader", "Broader"), ("narrower", "Narrower")]

    def compute(self, word):
        head, groups = self.app.lex.thesaurus(word)
        if not head:
            self.headword = ""
            return "%s is not in the thesaurus." % word, False
        self.headword = head
        lines = [head]
        for pos in POS_ORDER:
            if pos not in groups:
                continue
            g = groups[pos]
            if not any(g[k] for k, _ in self.GROUPS):
                continue
            lines.append("")
            lines.append("As a %s:" % POS_NAMES[pos])
            for key, name in self.GROUPS:
                if g[key]:
                    lines.append("%s: %s." % (name, ", ".join(g[key][:20])))
        if len(lines) == 1:
            lines.append("No related words were found.")
        fam = self.family_line(head)
        mixed = self.mixed_line(head)
        if fam or mixed:
            lines.append("")
            lines += [x for x in (fam, mixed) if x]
        return "\n".join(lines), True


class InfoPage(LookupPage):
    kind = "info"
    result_name = "Word information"

    def compute(self, word):
        lex = self.app.lex
        w = lex.clean(word)
        self.headword = w
        lines = [w]
        letters = [c for c in w if c.isalpha()]
        lines.append("%d letters: %s." % (len(letters), spelled(w)))
        n = lex.syllable_count(w)
        lines.append("%d %s." % (n, "syllable" if n == 1 else "syllables"))
        split = tools.split_points(w)
        if split:
            lines.append("Split points, where it may break at the end of a line: %s." % split)
        parts = lex.sound_it_out(w)
        if parts:
            lines.append("Said in parts: %s. The part in capitals is said strongest." % parts)
        prons = lex.pronunciations(w)
        if len(prons) > 1:
            lines.append("It can be said %d ways." % len(prons))
        forms = tools.forms_text(lex, w, self.app.speller.is_correct)
        if forms:
            lines.append("Forms: " + forms)
        homs = lex.homophones(w)
        if homs:
            lines.append("Sounds the same as: %s." % ", ".join(homs[:8]))
        rhymes = lex.rhymes(w, 40)
        lines.append("Rhymes: %s." % (", ".join(rhymes) if rhymes else "none found"))
        ana = [a for a in lex.anagrams(w) if a.islower()][:15]
        if ana:
            lines.append("Same letters: %s." % ", ".join(ana))
        mixed = self.mixed_line(w)
        if mixed:
            lines.append(mixed)
        if not self.app.speller.is_correct(w):
            sugg = self.app.speller.suggest(w, 3)
            lines.append("This is not a known word." + (" Maybe: %s." % ", ".join(sugg) if sugg else ""))
        return "\n".join(lines), True


class SpellingPage(Page):
    title = "Spelling Help"
    help = LOOKUP_HELP["spelling"]

    def __init__(self, app):
        super().__init__(app)
        self.heading(self.title)
        self.entry = Gtk.Entry()
        self.entry.connect("activate", lambda *_: self.check())
        self.pack_start(labelled("_Word as it sounds:", self.entry), False, False, 0)
        buttons = Gtk.Box(spacing=6)
        self.button("_Check", self.check, buttons)
        self.pack_start(buttons, False, False, 0)
        self.status = Gtk.Label(label="")
        self.status.set_xalign(0)
        self.status.set_line_wrap(True)
        self.status.set_selectable(True)
        self.pack_start(self.status, False, False, 0)
        self.list, scroller = make_list("Suggestions")
        self.list.connect("row-activated", self.chosen)
        self.pack_start(scroller, True, True, 0)
        self.words = []

    def shown(self):
        return self.entry

    def check(self):
        word = self.entry.get_text().strip()
        fill_list(self.list, [])
        self.words = []
        if not word:
            self.app.tell("Type a word first.")
            return
        sp = self.app.speller
        if sp.is_correct(word):
            text = "%s is spelled correctly: %s." % (word, spelled(word))
            self.status.set_text(text)
            self.last_said = text
            self.app.sound("right")
            self.app.say("%s is spelled correctly: %s." % (word, spelled_spoken(word)))
            return
        self.words = sp.suggest(word, 12)
        if not self.words:
            text = "No suggestions for %s." % word
            self.status.set_text(text)
            self.last_said = text
            self.app.sound("bump")
            self.app.say(text)
            return
        fill_list(self.list, self.words)
        text = "%d suggestions for %s. The first is %s." % (len(self.words), word, self.words[0])
        self.status.set_text(text + " Press Enter on one to look it up.")
        self.last_said = text + " " + ", ".join(self.words)
        self.app.sound("hint")
        self.app.say(self.last_said)
        first = self.list.get_row_at_index(0)
        self.list.select_row(first)
        first.grab_focus()

    def chosen(self, _list, row):
        word = self.words[row.get_index()]
        self.app.open_page("dictionary")
        self.app.pages["dictionary"].look_up(word)

    def copy_text(self):
        row = self.list.get_selected_row()
        if row is not None and self.words:
            return self.words[row.get_index()]
        return self.status.get_text()


class WordListPage(Page):
    """A list of words; Enter looks one up, Alt+M adds it to My Word List.
    Used for the words of a result, a word family and Recent Words."""

    def __init__(self, app, title="Words", help_text=""):
        super().__init__(app)
        self.title = title
        self.help = help_text or ("Choose a word with the arrow keys and press Enter to look it up in the "
                                  "Dictionary. Alt+M adds it to My Word List. Escape goes back.")
        self.title_label = self.heading(title)
        self.intro = Gtk.Label(label="")
        self.intro.set_xalign(0)
        self.intro.set_line_wrap(True)
        self.pack_start(self.intro, False, False, 0)
        self.list, scroller = make_list(title)
        self.list.connect("row-activated", self.chosen)
        self.pack_start(scroller, True, True, 0)
        self.buttons = Gtk.Box(spacing=6)
        self.button("_Look up", self.look_up, self.buttons)
        self.button("Add to _my words", self.add_word, self.buttons)
        self.pack_start(self.buttons, False, False, 0)
        self.words = []

    def set_words(self, title, words, intro):
        self.title = title
        self.title_label.set_markup("<span size='x-large' weight='bold'>%s</span>" % GLib.markup_escape_text(title))
        self.list.get_accessible().set_name(title)
        self.words = list(words)
        fill_list(self.list, self.words)
        self.intro.set_text(intro)
        self.last_said = intro + (" The words: %s." % ", ".join(self.words[:30]) if self.words else "")

    def shown(self):
        row = self.list.get_selected_row() or self.list.get_row_at_index(0)
        if row is None:
            return self.buttons.get_children()[0]
        self.list.select_row(row)
        return row

    def selected(self):
        row = self.list.get_selected_row()
        return self.words[row.get_index()] if row is not None and self.words else ""

    def chosen(self, _list, row):
        self.app.follow(self.words[row.get_index()], self.name)

    def look_up(self):
        w = self.selected()
        if w:
            self.app.follow(w, self.name)

    def add_word(self):
        self.app.add_to_my_words(self.selected())

    def copy_text(self):
        return "\n".join(self.words)


class RecentPage(WordListPage):
    def __init__(self, app):
        super().__init__(app, "Recent Words",
                         "The last 50 words you looked up, newest first. Press Enter on one to look it up "
                         "again. Alt+M adds it to My Word List. Alt+C clears the list.")
        self.button("_Clear the list", self.clear, self.buttons)

    def shown(self):
        words = self.app.recent.words
        self.set_words("Recent Words", words, "%s looked up lately." % (
            "%d words" % len(words) if words else "No words"))
        return super().shown()

    def clear(self):
        if self.app.confirm("Clear the list of recent words?"):
            self.app.recent.clear()
            self.shown()
            self.app.notify("Recent Words is cleared.")


class MixedUpPage(Page):
    title = "Mixed-up Words"
    help = ("Words people often mix up, such as affect and effect, with each meaning and an example. "
            "Type a word and press Enter to find it, or choose a pair from the list and press Enter. "
            "The list also has words that sound the same, from the CMU Pronouncing Dictionary. "
            "In the text, move to a word and press Enter to look it up, Alt+M adds the word at the "
            "caret to My Word List, and Alt+I lists the words of the text. Escape goes back to the list.")

    def __init__(self, app):
        super().__init__(app)
        self.heading(self.title)
        self.entry = Gtk.Entry()
        self.entry.connect("activate", lambda *_: self.find())
        self.entry.get_accessible().set_name("Word")
        self.pack_start(labelled("_Word:", self.entry), False, False, 0)
        self.list, scroller = make_list("Words often mixed up")
        scroller.set_min_content_height(160)
        self.list.connect("row-activated", self.chosen)
        self.pack_start(scroller, True, True, 0)
        buttons = Gtk.Box(spacing=6)
        self.button("_Find", self.find, buttons)
        self.button("Add to _my words", self.add_word, buttons)
        self.button("Words _in it", self.words_in_it, buttons)
        self.pack_start(buttons, False, False, 0)
        self.view, vscroller = make_text_view("About these words")
        self.word_keys(self.view)
        self.pack_start(vscroller, True, True, 0)
        self.refs = None
        self.reading = False

    def fill(self):
        if self.refs is None:
            names = self.app.mixedup.all_names()
            self.refs = [r for _, r in names]
            fill_list(self.list, [n for n, _ in names])

    def shown(self):
        self.fill()
        if self.returning and self.reading:
            return self.view
        self.reading = False
        return self.entry

    def show_text(self, text):
        set_text(self.view, text)
        self.last_said = text
        self.reading = True
        self.app.say(text)
        self.view.grab_focus()

    def find(self, word=None):
        self.fill()
        if word is not None:
            self.entry.set_text(word)
        word = self.entry.get_text().strip()
        if not word:
            self.app.tell("Type a word first.")
            return
        groups = self.app.mixedup.find(word)
        if not groups:
            self.app.sound("bump")
            self.show_text("%s is not in the list, and no common word sounds the same." % word)
            return
        self.app.sound("open")
        self.show_text("\n\n".join(g.text() for g in groups))

    def chosen(self, _list, row):
        self.app.sound("open")
        self.show_text(self.app.mixedup.group(self.refs[row.get_index()]).text())

    def back(self):
        if self.reading and self.app.window.get_focus() is self.view:
            self.reading = False
            row = self.list.get_selected_row()
            (row or self.entry).grab_focus()
            return True
        return False

    def add_word(self):
        w = caret_word(self.view) if self.app.window.get_focus() is self.view else ""
        if not w:
            row = self.list.get_selected_row()
            w = self.entry.get_text().strip()
            if not w and row is not None:
                w = self.app.mixedup.group(self.refs[row.get_index()]).words[0]
        self.app.add_to_my_words(w)

    def words_in_it(self):
        words = tools.words_in(get_text(self.view))
        if words:
            self.app.show_words("Words in the text", words,
                                "The words of the text, each once. Press Enter on one to look it up.", self.name)
        else:
            self.app.tell("Choose a pair first.")

    def copy_text(self):
        return get_text(self.view)


class WildcardPage(Page):
    title = "Wildcard Search"
    help = ("The crossword and pattern helper. Type a pattern and press Enter. A question mark stands for "
            "one letter, and a star for any number of letters, none too. c?t finds cat, cot and cut. "
            "*tion finds words that end in tion, un* words that start with un, and un*able words like "
            "unbelievable. The most common words come first. Press Enter on a word to look it up; "
            "Alt+M adds it to My Word List.")

    def __init__(self, app):
        super().__init__(app)
        self.heading(self.title)
        self.entry = Gtk.Entry()
        self.entry.connect("activate", lambda *_: self.search())
        self.entry.get_accessible().set_name("Pattern")
        self.pack_start(labelled("_Pattern:", self.entry), False, False, 0)
        buttons = Gtk.Box(spacing=6)
        self.button("_Search", self.search, buttons)
        self.button("Add to _my words", self.add_word, buttons)
        self.pack_start(buttons, False, False, 0)
        self.status = Gtk.Label(label="? is one letter, * is any number of letters.")
        self.status.set_xalign(0)
        self.status.set_line_wrap(True)
        self.status.set_selectable(True)
        self.pack_start(self.status, False, False, 0)
        self.list, scroller = make_list("Matching words")
        self.list.connect("row-activated", self.chosen)
        self.pack_start(scroller, True, True, 0)
        self.words = []

    def shown(self):
        return self.entry

    def search(self):
        pattern = self.entry.get_text().strip()
        if not pattern:
            self.app.tell("Type a pattern first, such as c?t or *tion.")
            return
        self.words = self.app.lex.wildcard(pattern, 500)
        fill_list(self.list, self.words)
        if not self.words:
            text = "No words match %s." % pattern
            self.status.set_text(text)
            self.last_said = text
            self.app.sound("bump")
            self.app.say(text)
            return
        n = len(self.words)
        text = "%s%d %s match %s. The first: %s." % (
            "At least " if n >= 500 else "", n, "word" if n == 1 else "words", pattern,
            ", ".join(self.words[:15]))
        self.status.set_text(text + " Press Enter on one to look it up.")
        self.last_said = text
        self.app.sound("hint")
        self.app.say(text)
        first = self.list.get_row_at_index(0)
        self.list.select_row(first)
        first.grab_focus()

    def selected(self):
        row = self.list.get_selected_row()
        return self.words[row.get_index()] if row is not None and self.words else ""

    def chosen(self, _list, row):
        self.app.follow(self.words[row.get_index()], self.name)

    def add_word(self):
        self.app.add_to_my_words(self.selected())

    def copy_text(self):
        return "\n".join(self.words)


class SoundPage(Page):
    title = "Sound by Sound"
    help = ("Type a word and press Enter. Its sounds come up in a list, one sound to a line, each with "
            "a word that has the same sound, such as w, as in wet. Move through them with the up and "
            "down arrow keys; each one is said. Alt+S says the sound again, Alt+H says the whole word.")

    def __init__(self, app):
        super().__init__(app)
        self.heading(self.title)
        self.entry = Gtk.Entry()
        self.entry.connect("activate", lambda *_: self.load())
        self.entry.get_accessible().set_name("Word")
        self.pack_start(labelled("_Word:", self.entry), False, False, 0)
        buttons = Gtk.Box(spacing=6)
        self.button("Say the _sound", self.say_sound, buttons)
        self.button("Say the w_hole word", self.say_word, buttons)
        self.pack_start(buttons, False, False, 0)
        self.list, scroller = make_list("Sounds")
        self.list.connect("row-selected", self.selected)
        self.list.connect("row-activated", lambda *_: self.say_sound())
        self.list.connect("key-press-event", self.list_key)
        self.pack_start(scroller, True, True, 0)
        self.sounds = []
        self.word = ""
        self.loading = False

    def shown(self):
        return self.entry

    def load(self):
        word = self.entry.get_text().strip()
        if not word:
            self.app.tell("Type a word first.")
            return
        self.sounds = tools.sounds_of(self.app.lex, word)
        self.loading = True
        if not self.sounds:
            fill_list(self.list, [])
            self.loading = False
            text = "%s is not in the pronouncing dictionary." % word
            self.last_said = text
            self.app.sound("bump")
            self.app.tell(text)
            return
        self.word = word
        n = len(self.sounds)
        fill_list(self.list, ["%d of %d: %s" % (i, n, s.shown()) for i, s in enumerate(self.sounds, 1)])
        text = "%s has %d sounds. Use the arrow keys to hear them one by one." % (word, n)
        self.last_said = text
        self.app.sound("open")
        self.app.say(text, kind="game")
        first = self.list.get_row_at_index(0)
        self.list.select_row(first)
        first.grab_focus()
        self.loading = False

    def current(self):
        row = self.list.get_selected_row()
        return self.sounds[row.get_index()] if row is not None and self.sounds else None

    def selected(self, _list, row):
        if row is not None and not self.loading and self.sounds:
            self.say_sound()

    def say_sound(self):
        s = self.current()
        if s:
            self.last_said = s.shown()
            self.app.say(s.spoken(), kind="game")

    def say_word(self):
        if self.word:
            self.app.speaker.say(self.word, force=True)

    def list_key(self, _w, event):
        if event.keyval == Gdk.KEY_space:
            self.say_sound()
            return True
        return False


class MyWordsPage(Page):
    title = "My Word List"
    help = ("Your own words. Any word may go in, names too, and the games can use them: choose My words in "
            "the Games menu. Alt+A goes to the box for adding a word; type it and press Enter. In the "
            "Dictionary, Thesaurus, Word Info and the other lists, Alt+M adds a word. Enter on a word "
            "looks it up. Alt+R reads the list. Alt+V or the Delete key removes the chosen word, Alt+C "
            "clears the list. Alt+S splits it into two lists and Alt+J joins them again; with two lists, "
            "Alt+W chooses which one you see, and words are added to the one you see.")

    def __init__(self, app):
        super().__init__(app)
        self.heading(self.title)
        self.which = Gtk.ComboBoxText()
        self.which.connect("changed", lambda *_: self.refresh())
        self.pack_start(labelled("Sho_wing:", self.which), False, False, 0)
        self.list, scroller = make_list("My words")
        self.list.connect("row-activated", self.chosen)
        self.list.connect("key-press-event", self.list_key)
        self.pack_start(scroller, True, True, 0)
        self.entry = Gtk.Entry()
        self.entry.get_accessible().set_name("Add a word")
        self.entry.connect("activate", lambda *_: self.add())
        self.pack_start(labelled("_Add a word:", self.entry), False, False, 0)
        buttons = Gtk.Box(spacing=6)
        self.button("_Look up", self.look_up, buttons)
        self.button("_Read the list", self.read, buttons)
        self.button("Remo_ve", self.remove, buttons)
        self.button("_Clear the list", self.clear, buttons)
        self.split_button = self.button("_Split into two lists", self.split, buttons)
        self.join_button = self.button("_Join the two lists", self.join, buttons)
        self.pack_start(buttons, False, False, 0)
        self.words = []
        self.filling = False

    @property
    def n(self):
        return int(self.which.get_active_id() or 0) if self.app.mywords.is_split else 0

    def set_choices(self):
        self.filling = True
        keep = self.which.get_active_id() or "0"
        self.which.remove_all()
        if self.app.mywords.is_split:
            self.which.append("0", "List 1")
            self.which.append("1", "List 2")
        else:
            self.which.append("0", "My words")
        self.which.set_active_id(keep if self.app.mywords.is_split else "0")
        self.which.set_sensitive(self.app.mywords.is_split)
        self.split_button.set_sensitive(not self.app.mywords.is_split)
        self.join_button.set_sensitive(self.app.mywords.is_split)
        self.filling = False

    def list_name(self):
        return ("List %d" % (self.n + 1)) if self.app.mywords.is_split else "My words"

    def refresh(self):
        if self.filling:
            return
        row = self.list.get_selected_row()
        keep = row.get_index() if row is not None else 0
        self.words = self.app.mywords.words(self.n)
        fill_list(self.list, self.words)
        row = self.list.get_row_at_index(min(keep, len(self.words) - 1)) if self.words else None
        if row is not None:
            self.list.select_row(row)
        self.list.get_accessible().set_name("%s, %d words" % (self.list_name(), len(self.words)))
        self.last_said = self.summary()

    def summary(self):
        if not self.words:
            return "%s is empty." % self.list_name()
        return "%s, %d %s: %s." % (self.list_name(), len(self.words),
                                   "word" if len(self.words) == 1 else "words", ", ".join(self.words))

    def shown(self):
        self.set_choices()
        self.refresh()
        row = self.list.get_row_at_index(0)
        if row is None:
            return self.entry
        self.list.select_row(row)
        return row

    def selected(self):
        row = self.list.get_selected_row()
        return self.words[row.get_index()] if row is not None and self.words else ""

    def chosen(self, _list, row):
        self.app.follow(self.words[row.get_index()], self.name)

    def look_up(self):
        w = self.selected()
        if w:
            self.app.follow(w, self.name)

    def add(self):
        w = tools.tidy(self.entry.get_text())
        if not w:
            self.app.tell("Type a word first.")
            return
        if self.app.mywords.add(w, self.n):
            self.entry.set_text("")
            self.refresh()
            self.app.sound("right")
            self.app.notify("%s is added. %d words." % (w, len(self.words)))
        else:
            self.app.sound("bump")
            self.app.notify("%s is already in your list." % w)

    def read(self):
        self.last_said = self.summary()
        self.app.speaker.say(self.last_said, force=True)

    def remove(self):
        w = self.selected()
        if not w:
            self.app.tell("Choose a word first.")
            return
        row = self.list.get_selected_row().get_index()
        self.app.mywords.remove(w, self.n)
        self.refresh()
        self.app.notify("%s is removed." % w)
        nxt = self.list.get_row_at_index(min(row, len(self.words) - 1))
        if nxt is not None:
            self.list.select_row(nxt)
            nxt.grab_focus()
        else:
            self.entry.grab_focus()

    def clear(self):
        if not self.words:
            self.app.tell("%s is already empty." % self.list_name())
            return
        if self.app.confirm("Clear %s? Its %d words are removed." % (self.list_name(), len(self.words))):
            self.app.mywords.clear(self.n)
            self.set_choices()
            self.refresh()
            self.app.notify("%s is cleared." % self.list_name())
            self.entry.grab_focus()

    def split(self):
        if self.app.mywords.split():
            self.set_choices()
            self.refresh()
            self.app.notify("Split. List 1 has %d words, list 2 has %d." % (
                len(self.app.mywords.words(0)), len(self.app.mywords.words(1))))
        else:
            self.app.tell("A list needs two words or more to split.")

    def join(self):
        if self.app.mywords.join():
            self.set_choices()
            self.refresh()
            self.app.notify("Joined. One list of %d words." % len(self.words))

    def list_key(self, _w, event):
        if event.keyval == Gdk.KEY_Delete:
            self.remove()
            return True
        return False

    def copy_text(self):
        return "\n".join(self.words)


class GrammarPage(Page):
    title = "Grammar Guide"
    help = ("Choose a topic with the arrow keys and press Enter to read it. Escape goes back to the topics. "
            "The Grammar Quiz in the Games asks about these topics.")

    def __init__(self, app):
        super().__init__(app)
        self.heading(self.title)
        self.list = Gtk.ListBox()
        self.list.get_accessible().set_name("Topics")
        for name, _ in TOPICS:
            row = Gtk.ListBoxRow()
            label = Gtk.Label(label=name)
            label.set_xalign(0)
            row.add(label)
            row.get_accessible().set_name(name)
            self.list.add(row)
        self.list.connect("row-activated", self.chosen)
        self.pack_start(self.list, False, False, 0)
        self.view, scroller = make_text_view("Topic")
        self.word_keys(self.view)
        self.pack_start(scroller, True, True, 0)
        self.reading = False

    def shown(self):
        self.reading = False
        row = self.list.get_selected_row() or self.list.get_row_at_index(0)
        self.list.select_row(row)
        return row

    def chosen(self, _list, row):
        name, text = TOPICS[row.get_index()]
        set_text(self.view, name + "\n\n" + text)
        self.last_said = name + ". " + text
        self.reading = True
        self.app.say(self.last_said)
        self.view.grab_focus()

    def back(self):
        """Escape while reading a topic goes back to the topic list."""
        if self.reading:
            self.reading = False
            row = self.list.get_selected_row()
            if row:
                row.grab_focus()
            return True
        return False

    def copy_text(self):
        return get_text(self.view)


GAME_LABELS = {
    "hangman": "_Hangman", "anagrams": "_Anagrams", "builder": "Word _Builder", "jumble": "_Jumble",
    "bee": "_Spelling Bee", "quiz": "Word _Quiz", "race": "_Letter Race", "deduction": "_Deduction",
    "worddeduction": "_Word Deduction", "flashcards": "_Flashcards", "letris": "Le_tris",
    "memory": "_Memory Challenge", "blaster": "Word Blast_er", "train": "Word T_rain",
    "typing": "_Keyboard Wizard", "grammar": "_Grammar Quiz",
}

GAMES_HELP = ("Choose a game with the arrow keys and Enter, or press its underlined letter: "
              "H Hangman, A Anagrams, B Word Builder, J Jumble, S Spelling Bee, Q Word Quiz, L Letter Race, "
              "D Deduction, W Word Deduction, F Flashcards, T Letris, M Memory Challenge, E Word Blaster, "
              "R Word Train, K Keyboard Wizard, G Grammar Quiz. "
              "V chooses the level: easy, medium or hard. U chooses the words: the level's own, or your "
              "My Word List. N chooses the word length. O lets Anagrams take words made from some of the "
              "letters. Best scores are shown for the level. In a game, Alt+R repeats, Alt+N starts a new "
              "game, and Alt+P pauses a game with a clock.")


class GamesPage(MenuPage):
    def __init__(self, app):
        items = []
        for cls in GAMES:
            items.append((GAME_LABELS[cls.key], (lambda c=cls: app.start_game(c))))
        super().__init__(app, "Games", items, GAMES_HELP)
        grid = Gtk.Grid(row_spacing=6, column_spacing=8)
        s = app.settings
        self.ready = False
        self.level = Gtk.ComboBoxText()
        for lv in LEVELS:
            self.level.append(lv, LEVEL_NAMES[lv])
        self.level.set_active_id(s.get("level", "easy"))
        self.level.connect("changed", self.changed)
        self._row(grid, 0, "Le_vel:", self.level, Gdk.KEY_v)
        self.source = Gtk.ComboBoxText()
        self.source.connect("changed", self.changed)
        self._row(grid, 1, "Words to _use:", self.source, Gdk.KEY_u)
        self.length = Gtk.ComboBoxText()
        self.length.append("0", "Right for the level")
        for n in range(3, 11):
            self.length.append(str(n), "%d letters" % n)
        self.length.set_active_id(str(s.get("length", 0)))
        if self.length.get_active_id() is None:
            self.length.set_active_id("0")
        self.length.connect("changed", self.changed)
        self._row(grid, 2, "Word le_ngth:", self.length, Gdk.KEY_n)
        self.some = Gtk.CheckButton.new_with_mnemonic("Anagrams from s_ome of the letters")
        self.some.set_active(s.get("some_letters", False))
        self.some.connect("toggled", self.changed)
        grid.attach(self.some, 0, 3, 2, 1)
        self.mnemonics[Gdk.KEY_o] = self.some
        self.pack_start(grid, False, False, 0)
        self.ready = True

    def _row(self, grid, y, text, widget, key):
        label = Gtk.Label.new_with_mnemonic(text)
        label.set_xalign(0)
        label.set_mnemonic_widget(widget)
        grid.attach(label, 0, y, 1, 1)
        grid.attach(widget, 1, y, 1, 1)
        self.mnemonics[key] = widget

    def set_sources(self):
        self.ready = False
        self.source.remove_all()
        self.source.append("level", "Words for the level")
        mw = self.app.mywords
        if mw.is_split:
            self.source.append("mine", "My Word List 1, %d words" % len(mw.words(0)))
            self.source.append("mine2", "My Word List 2, %d words" % len(mw.words(1)))
        else:
            self.source.append("mine", "My words, %d" % len(mw.words(0)))
        want = self.app.settings.get("source", "level")
        if want == "mine2" and not mw.is_split:
            want = "mine"
        self.source.set_active_id(want)
        self.ready = True

    def changed(self, *_):
        if not self.ready:
            return
        s = self.app.settings
        s["level"] = self.level.get_active_id() or "easy"
        s["source"] = self.source.get_active_id() or "level"
        s["length"] = int(self.length.get_active_id() or 0)
        s["some_letters"] = self.some.get_active()
        s.save()
        self.refresh()

    def refresh(self):
        level = self.app.settings.get("level", "easy")
        for cls, b in zip(GAMES, self.buttons):
            best = self.app.scores.get(cls.key, level)
            text = GAME_LABELS[cls.key]
            if best:
                text += ", best %d" % best
            b.set_label(text)
            b.set_use_underline(True)

    def shown(self):
        self.set_sources()
        self.refresh()
        return self.first


class GamePage(Page):
    def __init__(self, app):
        super().__init__(app)
        self.title_label = self.heading("Game")
        self.status, scroller = make_text_view("Game")
        self.status.connect("key-press-event", self.status_key)
        self.pack_start(scroller, True, True, 0)
        row = Gtk.Box(spacing=6)
        self.prompt_label = Gtk.Label.new_with_mnemonic("_Answer:")
        self.entry = Gtk.Entry()
        self.entry.connect("activate", lambda *_: self.submit())
        self.prompt_label.set_mnemonic_widget(self.entry)
        row.pack_start(self.prompt_label, False, False, 0)
        row.pack_start(self.entry, True, True, 0)
        self.pack_start(row, False, False, 0)
        buttons = Gtk.Box(spacing=6)
        self.button("_Repeat", self.repeat, buttons)
        self.button("_New game", self.restart, buttons)
        self.pause_button = self.button("_Pause", self.pause, buttons)
        self.pack_start(buttons, False, False, 0)
        self.game = None
        self.timer = None
        self.history = []

    def start(self, cls):
        s = self.app.settings
        level = s.get("level", "easy")
        self.cls = cls
        self.stop_timer()
        note = ""
        words = None
        if cls.uses_words and s.get("source") in ("mine", "mine2"):
            n = 1 if s.get("source") == "mine2" else 0
            words = self.app.mywords.game_words(n)
            if not words:
                note = " Your word list has no words a game can use, so the level's words are used."
        self.game = cls(self.app.lex, level, self.app.rng, words=words,
                        length=s.get("length", 0) if cls.uses_words else 0,
                        options={"some_letters": s.get("some_letters", False)})
        self.title = "%s, %s" % (cls.name, LEVEL_NAMES[level])
        self.help = cls.help + " Alt+R repeats, Alt+N starts a new game. Escape goes back to the games."
        self.title_label.set_markup("<span size='x-large' weight='bold'>%s</span>"
                                    % GLib.markup_escape_text(self.title))
        self.prompt_label.set_text_with_mnemonic("_" + cls.input_label + ":")
        self.entry.get_accessible().set_name(cls.input_label)
        self.pause_button.set_visible(cls.timed)
        self.history = []
        first = self.game.start()
        self.show(cls.name + ". " + cls.help + note + " " + first.text, first)
        if self.game.timed:
            self.timer = GLib.timeout_add(200, self.tick)

    def restart(self):
        if self.game:
            self.start(self.cls)
            self.entry.grab_focus()

    def show(self, text, result=None, from_clock=False):
        self.last_said = text
        self.history.insert(0, text)
        set_text(self.status, "\n\n".join(self.history[:30]))
        if result is not None and result.sound:
            self.app.sound(result.sound)
        hidden = result.hidden if result is not None else None
        self.speak(text, hidden, from_clock)

    def speak(self, text, hidden=None, from_clock=False):
        """Game news in its own voice. Hidden words (a word to spell) are
        always said, as they are never shown. In a game with a clock the
        focus stays in the answer box, so its news is always said."""
        if self.app.speaker.wants("game"):
            self.app.say(text + (" " + hidden if hidden else ""), kind="game", interrupt=not from_clock)
            return
        if self.game is not None and self.game.timed:
            self.app.speaker.say(text, force=True, interrupt=not from_clock)
            return
        if hidden:
            self.app.speaker.say(hidden, force=True)
        # Its own voice is off: let the screen reader read the news.
        self.status.grab_focus()

    def status_key(self, _w, event):
        if event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_Tab):
            self.entry.grab_focus()
            return True
        return False

    def submit(self):
        if not self.game:
            return
        text = self.entry.get_text()
        self.entry.set_text("")
        if self.game.over:
            self.show("The game is over. Press Alt+N for a new game, or Escape for the games.")
            return
        result = self.game.answer(text)
        self.show(result.text, result)
        if result.game_over:
            self.finished()

    def finished(self):
        self.stop_timer()
        if self.app.scores.offer(self.game.key, self.game.level, self.game.score):
            self.show("A new best score for %s, %s: %d." % (self.game.name, LEVEL_NAMES[self.game.level],
                                                          self.game.score))
            self.app.sound("win")

    def tick(self):
        if not self.game or self.game.over or self.app.current is not self:
            self.timer = None
            return False
        r = self.game.tick()
        if r is not None:
            if r.text:
                self.show(r.text, r, from_clock=True)
            elif r.sound:
                self.app.sound(r.sound)
            if r.game_over:
                self.timer = None
                self.finished()
                return False
        return True

    def pause(self):
        if not self.game:
            return
        r = self.game.pause()
        self.show(r.text, r)
        self.entry.grab_focus()

    def stop_timer(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None

    def repeat(self):
        if not self.game:
            return
        text = self.game.prompt() if not self.game.over else self.last_said
        self.last_said = text
        set_text(self.status, "\n\n".join([text] + self.history[:30]))
        self.speak(text, self.game.repeat_hidden())

    def repeat_text(self):
        return None  # handled by repeat()

    def shown(self):
        return self.entry

    def copy_text(self):
        return self.last_said


class SettingsPage(Page):
    title = "Settings"
    help = ("Who reads the screens: Let my screen reader read (your screen reader reads everything, "
            "and Fun with Language speaks only game words and answers, if the next box is checked), "
            "Speak by itself, or Both. The voice is Keynote Gold when Sona's Retro voices are installed. "
            "Rate, pitch and volume change only this program's own voice, through Speech Dispatcher. "
            "Alt+S turns the sounds on or off. Alt+C chooses the sound scheme: Soft, gentle tones, "
            "or 8-bit, like an old game console. Choose one with the up and down arrow keys; each "
            "plays a short sample. Alt+O plays the sample again, Alt+H a test of the voice. "
            "Changes are saved at once.")

    def __init__(self, app):
        super().__init__(app)
        self.heading(self.title)
        grid = Gtk.Grid(row_spacing=6, column_spacing=8)
        s = app.settings
        self.mode = Gtk.ComboBoxText()
        for k, v in MODES.items():
            self.mode.append(k, v)
        self.mode.set_active_id(s["mode"])
        self.mode.connect("changed", self.changed)
        self._row(grid, 0, "Who _reads the screens:", self.mode)
        self.game_speech = Gtk.CheckButton.new_with_mnemonic("Speak _game words and answers with its own voice")
        self.game_speech.set_active(s["game_speech"])
        self.game_speech.connect("toggled", self.changed)
        grid.attach(self.game_speech, 0, 1, 2, 1)
        self.voice = Gtk.ComboBoxText()
        self.voice.append("auto", "Keynote Gold when installed, otherwise the default voice"
                          if not app.speaker.keynote_available() else "Keynote Gold")
        self.voice.append("default", "The default voice")
        for m in app.speaker.modules:
            if m not in ("dummy",):
                self.voice.append(m, m)
        self.voice.set_active_id(s["voice"] if s["voice"] in ("auto", "default") + tuple(app.speaker.modules) else "auto")
        self.voice.connect("changed", self.changed)
        self._row(grid, 2, "_Voice:", self.voice)
        self.rate = Gtk.SpinButton.new_with_range(-100, 100, 10)
        self.rate.set_value(s["rate"])
        self.rate.connect("value-changed", self.changed)
        self._row(grid, 3, "Ra_te:", self.rate)
        self.pitch = Gtk.SpinButton.new_with_range(-100, 100, 10)
        self.pitch.set_value(s["pitch"])
        self.pitch.connect("value-changed", self.changed)
        self._row(grid, 4, "_Pitch:", self.pitch)
        self.volume = Gtk.SpinButton.new_with_range(-100, 100, 10)
        self.volume.set_value(s["volume"])
        self.volume.connect("value-changed", self.changed)
        self._row(grid, 5, "Vol_ume:", self.volume)
        self.sounds = Gtk.CheckButton.new_with_mnemonic("Play _sounds")
        self.sounds.set_active(s["sounds"])
        self.sounds.connect("toggled", self.changed)
        grid.attach(self.sounds, 0, 6, 2, 1)
        self.scheme = Gtk.ComboBoxText()
        for k, v in SCHEMES.items():
            self.scheme.append(k, v)
        self.scheme.set_active_id(s["sound_scheme"])
        name_combo(self.scheme, "Sound scheme")
        self.scheme.connect("changed", self.scheme_changed)
        self._row(grid, 7, "Sound s_cheme:", self.scheme)
        self.pack_start(grid, False, False, 0)
        buttons = Gtk.Box(spacing=6)
        self.button("_Hear a test", self.test, buttons)
        self.button("Hear the s_ounds", self.app.sample_sounds, buttons)
        self.pack_start(buttons, False, False, 0)
        self.ready = True

    def _row(self, grid, y, text, widget):
        label = Gtk.Label.new_with_mnemonic(text)
        label.set_xalign(0)
        label.set_mnemonic_widget(widget)
        grid.attach(label, 0, y, 1, 1)
        grid.attach(widget, 1, y, 1, 1)

    def shown(self):
        return self.mode

    def changed(self, *_):
        if not getattr(self, "ready", False):
            return
        s = self.app.settings
        s["mode"] = self.mode.get_active_id() or "reader"
        s["game_speech"] = self.game_speech.get_active()
        s["voice"] = self.voice.get_active_id() or "auto"
        s["rate"] = int(self.rate.get_value())
        s["pitch"] = int(self.pitch.get_value())
        s["volume"] = int(self.volume.get_value())
        s["sounds"] = self.sounds.get_active()
        s.save()
        self.app.player.enabled = s["sounds"]
        self.app.speaker.apply()

    def scheme_changed(self, *_):
        if not getattr(self, "ready", False):
            return
        s = self.app.settings
        s["sound_scheme"] = self.scheme.get_active_id() or "soft"
        s.save()
        self.app.player.set_scheme(s["sound_scheme"])
        self.app.log("SCHEME %s (%s)" % (s["sound_scheme"], self.scheme.get_accessible().get_name()))
        self.app.sample_sounds()

    def test(self):
        engine = "Keynote Gold" if self.app.speaker.engine == KEYNOTE_MODULE else "this voice"
        self.app.speaker.say("This is %s, at this rate, pitch and volume. Have fun with language!" % engine,
                             force=True)


class App:
    def __init__(self, lexicon=None):
        self.settings = Settings()
        self.speaker = Speaker(self.settings)
        self.player = Player(self.settings["sounds"], self.settings["sound_scheme"])
        self.scores = Scores()
        self.mywords = tools.MyWords()
        self.recent = tools.RecentWords()
        self.rng = random.Random(os.environ.get("FWL_SEED"))
        self.lex = lexicon or Lexicon()
        self.mixedup = MixedUp(self.lex)
        from .spelling import Speller
        self.speller = Speller(self.lex)
        self.window = Gtk.Window(title=APP_NAME)
        self.window.set_default_size(800, 600)
        self.window.set_icon_name("accessories-dictionary")
        self.window.connect("destroy", self.quit)
        self.window.connect("key-press-event", self.on_key)
        self.stack = Gtk.Stack()
        self.window.add(self.stack)
        self.pages = {}
        self.parents = {}
        self.return_to = {}
        self.trail = []
        self.history = []
        self.current = None

        def go(name):
            return lambda: self.open_page(name)

        self.add("main", MenuPage(self, APP_NAME, [
            ("_Dictionary", go("dictionary")),
            ("_Thesaurus", go("thesaurus")),
            ("_Spelling Help", go("spelling")),
            ("Word _Info", go("info")),
            ("S_ound by Sound", go("sounds")),
            ("_Wildcard Search", go("wildcard")),
            ("Mi_xed-up Words", go("mixedup")),
            ("_My Word List", go("mywords")),
            ("_Recent Words", go("recent")),
            ("_Grammar Guide", go("grammar")),
            ("G_ames", go("games")),
            ("S_ettings", go("settings")),
            ("_Quit", self.quit),
        ], MAIN_HELP), None)
        self.add("dictionary", DictionaryPage(self, "Dictionary"), "main")
        self.add("thesaurus", ThesaurusPage(self, "Thesaurus"), "main")
        self.add("spelling", SpellingPage(self), "main")
        self.add("info", InfoPage(self, "Word Info"), "main")
        self.add("sounds", SoundPage(self), "main")
        self.add("wildcard", WildcardPage(self), "main")
        self.add("mixedup", MixedUpPage(self), "main")
        self.add("mywords", MyWordsPage(self), "main")
        self.add("recent", RecentPage(self), "main")
        self.add("words", WordListPage(self), "main")
        self.add("grammar", GrammarPage(self), "main")
        self.add("games", GamesPage(self), "main")
        self.add("game", GamePage(self), "games")
        self.add("settings", SettingsPage(self), "main")
        self.window.show_all()
        self.pages["game"].pause_button.set_visible(False)
        self.open_page("main", first=True)

    def add(self, name, page, parent):
        page.name = name
        self.pages[name] = page
        self.parents[name] = parent
        self.stack.add_named(page, name)

    def log(self, line):
        path = os.environ.get("FWL_SPEECH_LOG")
        if path:
            with open(path, "a", encoding="utf-8") as f:
                f.write(line + "\n")

    def open_page(self, name, first=False, return_to=None, keep=False):
        """Shows a page. return_to: where Escape goes from it (its usual
        parent when None). keep: coming back, so keep where it returns to
        and the trail of followed words."""
        page = self.pages[name]
        if not keep:
            self.return_to[name] = return_to
            if name == "dictionary":
                self.trail = []
        self.current = page
        page.returning = keep
        self.stack.set_visible_child_name(name)
        title = page.title or APP_NAME
        self.window.set_title(APP_NAME if name == "main" else "%s - %s" % (title, APP_NAME))
        widget = page.shown()
        if widget is not None:
            widget.grab_focus()
        self.log("PAGE " + name)
        self.say(("Fun with Language. " if first else "") + title + ".", interrupt=not first)

    def follow(self, word, source):
        """Looks a word up in the Dictionary from a result or a list;
        Escape then goes back to where it came from."""
        d = self.pages["dictionary"]
        self.trail.append((source, d.word if source == "dictionary" else None))
        trail = self.trail
        self.open_page("dictionary")
        self.trail = trail
        d.look_up(word)

    def trail_back(self):
        if not self.trail:
            return False
        source, word = self.trail.pop()
        self.speaker.stop()
        if source == "dictionary":
            self.pages["dictionary"].look_up(word)
        else:
            self.open_page(source, keep=True)
        return True

    def show_words(self, title, words, intro, source):
        page = self.pages["words"]
        page.set_words(title, words, intro)
        self.open_page("words", return_to=source)
        self.say(page.last_said, kind="game", interrupt=False)

    def add_to_my_words(self, word):
        word = tools.tidy(word or "")
        if not word:
            self.tell("There is no word to add.")
            return
        n = self.pages["mywords"].n if self.mywords.is_split else 0
        if self.mywords.add(word, n):
            self.sound("right")
            self.notify("%s is added to My Word List." % word)
        else:
            self.sound("bump")
            self.notify("%s is already in My Word List." % word)

    def start_game(self, cls):
        self.open_page("game")
        self.pages["game"].start(cls)
        self.pages["game"].entry.grab_focus()

    def name_of(self, page):
        for name, p in self.pages.items():
            if p is page:
                return name
        return None

    def back(self):
        page = self.current
        if hasattr(page, "back") and page.back():
            return
        if isinstance(page, GamePage):
            page.stop_timer()
        name = self.name_of(page)
        parent = self.return_to.get(name) or self.parents.get(name)
        if parent:
            self.speaker.stop()
            self.open_page(parent, keep=True)

    def say(self, text, kind="screen", interrupt=True):
        self.speaker.say(text, kind=kind, interrupt=interrupt)

    def tell(self, text):
        """A short message: spoken by own speech when it is on, and shown in
        a notice the screen reader reads otherwise."""
        self.current.last_said = text
        self.log("TELL " + text)
        if self.speaker.wants("screen"):
            self.say(text)
        else:
            self.message(text)

    def notify(self, text):
        """A short note on something just done: said with its own voice when
        game speech is on (the usual), otherwise shown like tell()."""
        self.current.last_said = text
        self.log("NOTE " + text)
        if self.speaker.wants("game"):
            self.say(text, kind="game")
        else:
            self.message(text)

    def sound(self, name):
        self.player.play(name)
        self.log("SOUND " + name)

    def sample_sounds(self):
        """A short sample of the sound scheme, even with the sounds off."""
        self.player.sample()
        self.log("SAMPLE " + self.player.scheme)

    def message(self, text, title=None):
        dialog = Gtk.MessageDialog(transient_for=self.window, modal=True,
                                   message_type=Gtk.MessageType.INFO,
                                   buttons=Gtk.ButtonsType.CLOSE, text=title or text)
        if title:
            dialog.format_secondary_text(text)
        dialog.set_title(title or APP_NAME)
        dialog.run()
        dialog.destroy()

    def confirm(self, question):
        dialog = Gtk.MessageDialog(transient_for=self.window, modal=True,
                                   message_type=Gtk.MessageType.QUESTION,
                                   buttons=Gtk.ButtonsType.YES_NO, text=question)
        dialog.set_title("Are you sure? - " + APP_NAME)
        dialog.set_default_response(Gtk.ResponseType.NO)
        self.log("ASK " + question)
        self.say(question + " Yes or no.")
        answer = dialog.run()
        dialog.destroy()
        return answer == Gtk.ResponseType.YES

    def show_help(self):
        page = self.current
        text = page.help or MAIN_HELP
        game = getattr(page, "game", None)
        paused_here = bool(game is not None and game.timed and not game.over and not game.paused)
        if paused_here:
            game.pause()  # the clock stops while help is open
        self.log("HELP " + (page.title or "main"))
        self.say(text)
        self.message(text, "Help: %s" % (page.title or APP_NAME))
        if paused_here:
            game.pause()

    def repeat(self):
        page = self.current
        if isinstance(page, GamePage):
            page.repeat()
            return
        text = page.repeat_text() or page.title
        if self.speaker.wants("screen"):
            self.say(text)
        else:
            focus = getattr(page, "result", None)
            if focus is not None and text == getattr(page, "text", None):
                focus.grab_focus()
            else:
                self.speaker.say(text, force=True)

    def copy(self):
        focus = self.window.get_focus()
        if isinstance(focus, Gtk.Entry) and focus.get_selection_bounds():
            return False  # the normal copy of the selected text
        if isinstance(focus, Gtk.TextView) and focus.get_buffer().get_has_selection():
            return False
        text = self.current.copy_text()
        if not text:
            return True
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(text, -1)
        self.log("COPY " + text.split("\n")[0])
        self.tell("Copied.")
        return True

    def on_key(self, _w, event):
        key = event.keyval
        state = event.state & Gtk.accelerator_get_default_mod_mask()
        ctrl = state == Gdk.ModifierType.CONTROL_MASK
        if key == Gdk.KEY_Escape and not state:
            self.back()
            return True
        if key == Gdk.KEY_F1 and not state:
            self.show_help()
            return True
        if ctrl and key in (Gdk.KEY_r, Gdk.KEY_R):
            self.repeat()
            return True
        if ctrl and key in (Gdk.KEY_c, Gdk.KEY_C):
            return self.copy()
        if ctrl and key in (Gdk.KEY_q, Gdk.KEY_Q):
            self.quit()
            return True
        page = self.current
        if page is not None and page.is_menu and not state:
            focus = self.window.get_focus()
            if not isinstance(focus, (Gtk.Entry, Gtk.ComboBox)):
                b = page.mnemonics.get(Gdk.keyval_to_lower(key))
                if b is not None:
                    if isinstance(b, Gtk.Button) and not isinstance(b, Gtk.ToggleButton):
                        b.clicked()
                    else:
                        b.grab_focus()
                    return True
        return False

    def quit(self, *_):
        self.speaker.close()
        Gtk.main_quit()


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in ("--version", "-V"):
        print("fun-with-language", __version__)
        return 0
    if argv and argv[0] in ("--help", "-h"):
        print("Usage: fun-with-language [WORD]\n"
              "Opens Fun with Language. With a WORD, opens the Dictionary on that word.")
        return 0
    try:
        lex = Lexicon()
    except FileNotFoundError as e:
        print(e, file=sys.stderr)
        return 1
    app = App(lex)
    words = [a for a in argv if not a.startswith("-")]
    if words:
        app.open_page("dictionary")
        app.pages["dictionary"].look_up(" ".join(words))
    Gtk.main()
    return 0
