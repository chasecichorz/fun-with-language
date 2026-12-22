# Fun with Language: the window.
#
# Every screen is a plain GTK window part that a screen reader reads:
# buttons, labelled text boxes and read-only text. Keys:
#   letters and Alt+letter  the underlined letter of a menu item or button
#   Escape                  back one screen
#   F1                      help for this screen
#   Control+R               repeat what was last said or shown
#   Control+C               copy the definition (or the result shown)
#   Control+Q               quit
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
from .games import GAMES, LEVEL_NAMES, LEVELS, LetterRace, Scores  # noqa: E402
from .grammar import TOPICS  # noqa: E402
from .lexicon import POS_NAMES, POS_ORDER, Lexicon  # noqa: E402
from .sounds import Player  # noqa: E402
from .speech import (KEYNOTE_MODULE, MODES, Settings, Speaker, phonetic,  # noqa: E402
                     spelled, spelled_spoken)

APP_NAME = "Fun with Language"

MAIN_HELP = """Fun with Language is a talking word tool with word games.
Choose a part with the arrow keys and Enter, or press its underlined letter.
D: Dictionary, meanings of a word.
T: Thesaurus, words that mean the same or the opposite.
S: Spelling Help, for a word you can only spell by ear.
I: Word Info, syllables, rhymes and sounds.
G: Grammar Guide.
A: Games.
E: Settings, the voice and who reads the screens.
Keys everywhere: Escape goes back. F1 gives help. Control+R repeats. Control+C copies a definition. Control+Q quits."""

LOOKUP_HELP = {
    "dictionary": "Type a word and press Enter to hear its meanings, sorted by part of speech, with examples. "
                  "Then read the meanings with the arrow keys. Alt+S spells the word letter by letter, "
                  "Alt+P spells it with the phonetic alphabet, Alt+A says it aloud. Control+C copies the definition.",
    "thesaurus": "Type a word and press Enter for words that mean the same, words that mean the opposite, "
                 "and broader and narrower words.",
    "spelling": "Type a word the way it sounds, and press Enter. If it is spelled right you are told so. "
                "If not, a list of words it may be comes up: choose one with the arrow keys and press Enter "
                "to look it up in the Dictionary.",
    "info": "Type a word and press Enter for its letters, its syllables, how it sounds in parts, "
            "words that rhyme with it, and words made from the same letters.",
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


class Page(Gtk.Box):
    title = ""
    help = ""
    is_menu = False

    def __init__(self, app):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.app = app
        self.set_border_width(12)
        self.last_said = ""
        self.mnemonics = {}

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

    def __init__(self, app, title):
        super().__init__(app)
        self.title = title
        self.help = LOOKUP_HELP[self.kind]
        self.heading(title)
        row = Gtk.Box(spacing=6)
        label = Gtk.Label.new_with_mnemonic("_Word:")
        self.entry = Gtk.Entry()
        self.entry.set_activates_default(False)
        self.entry.connect("activate", lambda *_: self.look_up())
        label.set_mnemonic_widget(self.entry)
        row.pack_start(label, False, False, 0)
        row.pack_start(self.entry, True, True, 0)
        self.pack_start(row, False, False, 0)
        buttons = Gtk.Box(spacing=6)
        self.button("_Look up", self.look_up, buttons)
        self.button("_Spell it", self.spell, buttons)
        self.button("_Phonetic", self.spell_phonetic, buttons)
        self.button("Say it _aloud", self.say_aloud, buttons)
        self.pack_start(buttons, False, False, 0)
        self.result, scroller = make_text_view(self.result_name)
        self.pack_start(scroller, True, True, 0)
        self.word = ""
        self.headword = ""
        self.text = ""

    def shown(self):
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

    def copy_text(self):
        return self.text


class DictionaryPage(LookupPage):
    kind = "dictionary"
    result_name = "Meanings"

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
        return "\n".join(lines), True

    def copy_text(self):
        if self.headword:
            return self.app.lex.definition_text(self.word or self.headword)
        return self.text


class ThesaurusPage(LookupPage):
    kind = "thesaurus"
    result_name = "Related words"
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
        parts = lex.sound_it_out(w)
        if parts:
            lines.append("Said in parts: %s. The part in capitals is said strongest." % parts)
        prons = lex.pronunciations(w)
        if len(prons) > 1:
            lines.append("It can be said %d ways." % len(prons))
        rhymes = lex.rhymes(w, 40)
        lines.append("Rhymes: %s." % (", ".join(rhymes) if rhymes else "none found"))
        ana = [a for a in lex.anagrams(w) if a.islower()][:15]
        if ana:
            lines.append("Same letters: %s." % ", ".join(ana))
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
        row = Gtk.Box(spacing=6)
        label = Gtk.Label.new_with_mnemonic("_Word as it sounds:")
        self.entry = Gtk.Entry()
        self.entry.connect("activate", lambda *_: self.check())
        label.set_mnemonic_widget(self.entry)
        row.pack_start(label, False, False, 0)
        row.pack_start(self.entry, True, True, 0)
        self.pack_start(row, False, False, 0)
        buttons = Gtk.Box(spacing=6)
        self.button("_Check", self.check, buttons)
        self.pack_start(buttons, False, False, 0)
        self.status = Gtk.Label(label="")
        self.status.set_xalign(0)
        self.status.set_line_wrap(True)
        self.status.set_selectable(True)
        self.pack_start(self.status, False, False, 0)
        self.list = Gtk.ListBox()
        self.list.get_accessible().set_name("Suggestions")
        self.list.connect("row-activated", self.chosen)
        scroller = Gtk.ScrolledWindow()
        scroller.set_vexpand(True)
        scroller.add(self.list)
        self.pack_start(scroller, True, True, 0)
        self.words = []

    def shown(self):
        return self.entry

    def check(self):
        word = self.entry.get_text().strip()
        for child in self.list.get_children():
            self.list.remove(child)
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
        for w in self.words:
            label = Gtk.Label(label=w)
            label.set_xalign(0)
            row = Gtk.ListBoxRow()
            row.add(label)
            row.get_accessible().set_name(w)
            self.list.add(row)
        self.list.show_all()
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


class GrammarPage(Page):
    title = "Grammar Guide"
    help = "Choose a topic with the arrow keys and press Enter to read it. Escape goes back to the topics."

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


class GamesPage(MenuPage):
    def __init__(self, app):
        items = []
        for cls in GAMES:
            items.append((self.label_for(cls), (lambda c=cls: app.start_game(c))))
        super().__init__(app, "Games", items,
                         "Choose a game with the arrow keys and Enter, or press its underlined letter. "
                         "Alt+L chooses the level: easy, medium or hard. Best scores are shown for the level.")
        row = Gtk.Box(spacing=6)
        label = Gtk.Label.new_with_mnemonic("Le_vel:")
        self.level = Gtk.ComboBoxText()
        for lv in LEVELS:
            self.level.append(lv, LEVEL_NAMES[lv])
        self.level.set_active_id(app.settings.get("level", "easy"))
        self.level.connect("changed", self.level_changed)
        label.set_mnemonic_widget(self.level)
        row.pack_start(label, False, False, 0)
        row.pack_start(self.level, False, False, 0)
        self.pack_start(row, False, False, 0)
        self.mnemonics[Gdk.KEY_v] = self.level

    @staticmethod
    def label_for(cls):
        return {"hangman": "_Hangman", "anagrams": "_Anagrams", "builder": "Word _Builder",
                "jumble": "_Jumble", "bee": "_Spelling Bee", "quiz": "Word _Quiz",
                "race": "_Letter Race"}[cls.key]

    def level_changed(self, *_):
        self.app.settings["level"] = self.level.get_active_id() or "easy"
        self.app.settings.save()
        self.refresh()

    def refresh(self):
        level = self.app.settings.get("level", "easy")
        for cls, b in zip(GAMES, self.buttons):
            best = self.app.scores.get(cls.key, level)
            text = self.label_for(cls)
            if best:
                text += ", best %d" % best
            b.set_label(text)
            b.set_use_underline(True)

    def shown(self):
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
        self.pack_start(buttons, False, False, 0)
        self.game = None
        self.timer = None
        self.history = []

    def start(self, cls):
        level = self.app.settings.get("level", "easy")
        self.cls = cls
        self.stop_timer()
        self.game = cls(self.app.lex, level, self.app.rng)
        self.title = "%s, %s" % (cls.name, LEVEL_NAMES[level])
        self.help = cls.help + " Control+R repeats. Escape goes back to the games."
        self.title_label.set_markup("<span size='x-large' weight='bold'>%s</span>"
                                    % GLib.markup_escape_text(self.title))
        self.prompt_label.set_text_with_mnemonic("_" + cls.input_label + ":")
        self.entry.get_accessible().set_name(cls.input_label)
        self.history = []
        first = self.game.start()
        self.show(cls.name + ". " + cls.help + " " + first.text, first)
        if isinstance(self.game, LetterRace):
            self.timer = GLib.timeout_add_seconds(1, self.tick)

    def restart(self):
        if self.game:
            self.start(self.cls)
            self.entry.grab_focus()

    def show(self, text, result=None):
        self.last_said = text
        self.history.insert(0, text)
        set_text(self.status, "\n\n".join(self.history[:30]))
        if result is not None and result.sound:
            self.app.sound(result.sound)
        word = result.speak_word if result is not None else None
        self.speak(text, word)

    def speak(self, text, word=None):
        """Game news in its own voice; a word to spell is always said, as
        it is never shown."""
        if self.app.speaker.wants("game"):
            self.app.say(text + (" The word is: %s." % word if word else ""), kind="game")
            return
        if word:
            self.app.speaker.say("The word is: %s." % word, force=True)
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
        left = self.game.time_left()
        if left <= 0:
            self.timer = None
            r = self.game.time_up()
            self.show(r.text, r)
            self.finished()
            return False
        if left in (30, 10):
            self.show("%d seconds left." % left)
        elif left <= 5:
            self.app.sound("tick")
        return True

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
        word = getattr(self.game, "word", None) if self.game.key == "bee" and not self.game.over else None
        self.speak(text, word)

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
            "Rate and pitch change only this program's own voice. Changes are saved at once.")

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
        self.sounds = Gtk.CheckButton.new_with_mnemonic("Play _sounds")
        self.sounds.set_active(s["sounds"])
        self.sounds.connect("toggled", self.changed)
        grid.attach(self.sounds, 0, 5, 2, 1)
        self.pack_start(grid, False, False, 0)
        self.button("Test the _voice", self.test)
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
        s["sounds"] = self.sounds.get_active()
        s.save()
        self.app.player.enabled = s["sounds"]
        self.app.speaker.apply()

    def test(self):
        engine = "Keynote Gold" if self.app.speaker.engine == KEYNOTE_MODULE else "this voice"
        self.app.speaker.say("This is %s, at this rate and pitch. Have fun with language!" % engine, force=True)


class App:
    def __init__(self, lexicon=None):
        self.settings = Settings()
        self.speaker = Speaker(self.settings)
        self.player = Player(self.settings["sounds"])
        self.scores = Scores()
        self.rng = random.Random(os.environ.get("FWL_SEED"))
        self.lex = lexicon or Lexicon()
        from .spelling import Speller
        self.speller = Speller(self.lex)
        self.window = Gtk.Window(title=APP_NAME)
        self.window.set_default_size(760, 560)
        self.window.set_icon_name("accessories-dictionary")
        self.window.connect("destroy", self.quit)
        self.window.connect("key-press-event", self.on_key)
        self.stack = Gtk.Stack()
        self.window.add(self.stack)
        self.pages = {}
        self.parents = {}
        self.history = []
        self.current = None

        def go(name):
            return lambda: self.open_page(name)

        self.add("main", MenuPage(self, APP_NAME, [
            ("_Dictionary", go("dictionary")),
            ("_Thesaurus", go("thesaurus")),
            ("_Spelling Help", go("spelling")),
            ("Word _Info", go("info")),
            ("_Grammar Guide", go("grammar")),
            ("G_ames", go("games")),
            ("S_ettings", go("settings")),
            ("_Quit", self.quit),
        ], MAIN_HELP), None)
        self.add("dictionary", DictionaryPage(self, "Dictionary"), "main")
        self.add("thesaurus", ThesaurusPage(self, "Thesaurus"), "main")
        self.add("spelling", SpellingPage(self), "main")
        self.add("info", InfoPage(self, "Word Info"), "main")
        self.add("grammar", GrammarPage(self), "main")
        self.add("games", GamesPage(self), "main")
        self.add("game", GamePage(self), "games")
        self.add("settings", SettingsPage(self), "main")
        self.window.show_all()
        self.open_page("main", first=True)

    def add(self, name, page, parent):
        self.pages[name] = page
        self.parents[name] = parent
        self.stack.add_named(page, name)

    def log(self, line):
        path = os.environ.get("FWL_SPEECH_LOG")
        if path:
            with open(path, "a", encoding="utf-8") as f:
                f.write(line + "\n")

    def open_page(self, name, first=False):
        page = self.pages[name]
        self.current = page
        self.stack.set_visible_child_name(name)
        title = page.title or APP_NAME
        self.window.set_title(APP_NAME if name == "main" else "%s - %s" % (title, APP_NAME))
        widget = page.shown()
        if widget is not None:
            widget.grab_focus()
        self.log("PAGE " + name)
        self.say(("Fun with Language. " if first else "") + title + ".", interrupt=not first)

    def start_game(self, cls):
        self.open_page("game")
        self.pages["game"].start(cls)
        self.pages["game"].entry.grab_focus()

    def back(self):
        page = self.current
        if isinstance(page, GrammarPage) and page.back():
            return
        if isinstance(page, GamePage):
            page.stop_timer()
        parent = None
        for name, p in self.pages.items():
            if p is page:
                parent = self.parents[name]
        if parent:
            self.speaker.stop()
            self.open_page(parent)

    def say(self, text, kind="screen", interrupt=True):
        self.speaker.say(text, kind=kind, interrupt=interrupt)

    def tell(self, text):
        """A short message: spoken by own speech when it is on, and shown in
        a notice the screen reader reads otherwise."""
        self.current.last_said = text
        if self.speaker.wants("screen"):
            self.say(text)
        else:
            self.message(text)

    def sound(self, name):
        self.player.play(name)
        self.log("SOUND " + name)

    def message(self, text, title=None):
        dialog = Gtk.MessageDialog(transient_for=self.window, modal=True,
                                   message_type=Gtk.MessageType.INFO,
                                   buttons=Gtk.ButtonsType.CLOSE, text=title or text)
        if title:
            dialog.format_secondary_text(text)
        dialog.set_title(title or APP_NAME)
        dialog.run()
        dialog.destroy()

    def show_help(self):
        page = self.current
        text = page.help or MAIN_HELP
        self.log("HELP " + (page.title or "main"))
        self.say(text)
        self.message(text, "Help: %s" % (page.title or APP_NAME))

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
                    if isinstance(b, Gtk.Button):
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
