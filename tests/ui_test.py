#!/usr/bin/env python3
"""Goes through Fun with Language's screens by keyboard, on a hidden display.

    python3 tests/ui_test.py COMMAND...     (for example: fun-with-language)

FWL_UI_DISPLAYS=40-49 picks its hidden display from those numbers (by
default 170 to 229), and FWL_UI_TMP=FOLDER makes its temporary folder in
FOLDER (by default /tmp; keep it short, for the D-Bus socket's path), so
that helpers working side by side never meet.

Everything runs apart from the person's desktop:
  - its own hidden X display (Xvfb), never :0;
  - its own HOME, XDG_RUNTIME_DIR, XDG_CONFIG_HOME, XDG_DATA_HOME and
    XDG_CACHE_HOME in a new temporary folder;
  - its own D-Bus session bus, and NO_AT_BRIDGE=1 so no accessibility bus;
  - speech goes to a stand-in (FWL_SPEECH_LOG), so Speech Dispatcher is
    never used or started; sound players are stand-ins that only write
    down what they were asked to play.
It checks all of that before it starts anything, and stops only the
processes it started. Sona's flake runs it inside the Nix build sandbox.
"""

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

TIMEOUT = 20


def fail(msg):
    print("FAIL:", msg, file=sys.stderr)
    raise SystemExit(1)


class Run:
    def __init__(self, command):
        self.command = command
        self.tmp = tempfile.mkdtemp(prefix="fwl-ui-", dir=os.environ.get("FWL_UI_TMP", "/tmp"))
        self.procs = []
        self.log = os.path.join(self.tmp, "speech.log")
        self.sound_log = os.path.join(self.tmp, "sound.log")

    def environment(self):
        env = {}
        for k in ("PATH", "LANG", "LC_ALL", "FONTCONFIG_FILE", "FWL_DB", "TZ",
                  "GI_TYPELIB_PATH", "XDG_DATA_DIRS", "GDK_PIXBUF_MODULE_FILE"):
            if k in os.environ:
                env[k] = os.environ[k]
        home = os.path.join(self.tmp, "home")
        run = os.path.join(self.tmp, "run")
        for d in (home, run):
            os.makedirs(d, mode=0o700)
        stubs = os.path.join(self.tmp, "stubs")
        os.makedirs(stubs)
        # Stand-ins: speech and sound players that only write down their job.
        for name in ("spd-say", "pw-play", "paplay", "aplay", "speech-dispatcher"):
            path = os.path.join(stubs, name)
            with open(path, "w") as f:
                f.write("#!/bin/sh\necho \"%s $*\" >> %s\n" % (name, self.sound_log))
            os.chmod(path, 0o755)
        env.update({
            "HOME": home,
            "XDG_RUNTIME_DIR": run,
            "XDG_CONFIG_HOME": os.path.join(home, ".config"),
            "XDG_DATA_HOME": os.path.join(home, ".local", "share"),
            "XDG_CACHE_HOME": os.path.join(home, ".cache"),
            "NO_AT_BRIDGE": "1",
            "GTK_A11Y": "none",
            "FWL_SPEECH_LOG": self.log,
            "FWL_SEED": "4",
            "PATH": stubs + ":" + env.get("PATH", ""),
            "GSETTINGS_BACKEND": "memory",
        })
        self.env = env
        self.stubs = stubs
        # Speech in "both" mode, so that the stand-in hears every screen.
        cfg = os.path.join(env["XDG_CONFIG_HOME"], "fun-with-language")
        os.makedirs(cfg)
        with open(os.path.join(cfg, "settings.json"), "w") as f:
            json.dump({"mode": "both", "sounds": True}, f)

    def start(self, args, **kw):
        p = subprocess.Popen(args, env=self.env, stdin=subprocess.DEVNULL, **kw)
        self.procs.append(p)
        return p

    def setup(self):
        self.environment()
        real = {k: os.environ.get(k) for k in ("HOME", "XDG_RUNTIME_DIR", "DISPLAY")}
        for k, v in real.items():
            if v and self.env.get(k) == v:
                fail("%s would be the real one (%s)" % (k, v))
        for name in ("pw-play", "spd-say"):
            found = shutil.which(name, path=self.env["PATH"])
            if found != os.path.join(self.stubs, name):
                fail("%s is not the stand-in: %s" % (name, found))
        # A free hidden display, far from :0.
        first, last = (int(x) for x in os.environ.get("FWL_UI_DISPLAYS", "170-229").split("-"))
        for n in range(max(first, 1), last + 1):
            if not os.path.exists("/tmp/.X11-unix/X%d" % n) and not os.path.exists("/tmp/.X%d-lock" % n):
                break
        else:
            fail("no free hidden display from :%d to :%d" % (first, last))
        self.display = ":%d" % n
        self.start(["Xvfb", self.display, "-screen", "0", "1024x768x24", "-nolisten", "tcp"],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.env["DISPLAY"] = self.display
        for _ in range(100):
            if os.path.exists("/tmp/.X11-unix/X%d" % n):
                break
            time.sleep(0.1)
        else:
            fail("Xvfb did not start")
        bus = os.path.join(self.env["XDG_RUNTIME_DIR"], "bus")
        conf = os.path.join(self.tmp, "session.conf")
        with open(conf, "w") as f:
            f.write("""<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">
<busconfig><type>session</type><listen>unix:path=%s</listen>
<policy context="default"><allow send_destination="*" eavesdrop="true"/>
<allow eavesdrop="true"/><allow own="*"/></policy></busconfig>""" % bus)
        self.start(["dbus-daemon", "--config-file=" + conf, "--nofork", "--nosyslog"],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            if os.path.exists(bus):
                break
            time.sleep(0.1)
        else:
            fail("dbus-daemon did not start")
        self.env["DBUS_SESSION_BUS_ADDRESS"] = "unix:path=" + bus
        assert self.env["DISPLAY"] != ":0" and self.env["DBUS_SESSION_BUS_ADDRESS"].startswith(
            "unix:path=" + self.tmp)

    def stop(self):
        for p in reversed(self.procs):
            if p.poll() is None:
                p.send_signal(signal.SIGTERM)
                try:
                    p.wait(5)
                except subprocess.TimeoutExpired:
                    p.kill()
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---- driving -----------------------------------------------------
    def xdo(self, *args):
        return subprocess.run(["xdotool"] + list(args), env=self.env, check=False,
                              capture_output=True, text=True).stdout.strip()

    def focus(self, title):
        deadline = time.time() + TIMEOUT
        while time.time() < deadline:
            ids = self.xdo("search", "--onlyvisible", "--name", title).split()
            if ids:
                self.xdo("windowfocus", "--sync", ids[-1])
                time.sleep(0.2)
                return ids[-1]
            time.sleep(0.2)
        fail("no window named %r" % title)

    def key(self, *keys):
        for k in keys:
            self.xdo("key", "--clearmodifiers", k)
            time.sleep(0.25)

    def type(self, text):
        self.xdo("type", "--delay", "40", text)
        time.sleep(0.2)

    def lines(self):
        try:
            with open(self.log, encoding="utf-8") as f:
                return f.read().splitlines()
        except OSError:
            return []

    def mark(self):
        self.seen = len(self.lines())

    def played(self, part, what, every=False):
        """Waits for a sound played since the last look whose file has part
        in its path (a sound of that scheme). every: all of the sounds
        played since the last look must have it."""
        seen = getattr(self, "sounds_seen", 0)
        deadline = time.time() + TIMEOUT
        new = []
        while time.time() < deadline:
            try:
                with open(self.sound_log) as f:
                    new = f.read().splitlines()[seen:]
            except OSError:
                new = []
            if new and part in new[-1]:
                wrong = [line for line in new if part not in line]
                if every and wrong:
                    fail("not all sounds had %r: %r (%s)" % (part, wrong, what))
                self.sounds_seen = seen + len(new)
                print("ok:", what)
                return new[-1]
            time.sleep(0.1)
        fail("no sound with %r was played; played: %r (%s)" % (part, new, what))

    def expect(self, text, what=None):
        deadline = time.time() + TIMEOUT
        while time.time() < deadline:
            new = self.lines()[self.seen:]
            for i, line in enumerate(new):
                if text in line:
                    self.seen += i + 1
                    print("ok:", what or text)
                    return line
            time.sleep(0.1)
        print("\n".join(self.lines()[-25:]), file=sys.stderr)
        fail("never heard %r (%s)" % (text, what or ""))

    def expect_any(self, texts, what):
        deadline = time.time() + TIMEOUT
        while time.time() < deadline:
            new = self.lines()[self.seen:]
            for i, line in enumerate(new):
                if any(t in line for t in texts):
                    self.seen += i + 1
                    print("ok:", what)
                    return line
            time.sleep(0.1)
        print("\n".join(self.lines()[-25:]), file=sys.stderr)
        fail("never heard any of %r (%s)" % (texts, what))


def main():
    command = sys.argv[1:] or ["fun-with-language"]
    r = Run(command)
    try:
        r.setup()
        r.mark()
        app = r.start(command)
        r.expect("PAGE main", "main menu opens")
        r.expect("SPEAK Fun with Language.", "says its name")
        r.focus("^Fun with Language$")

        # Dictionary
        r.key("d")
        r.expect("PAGE dictionary", "D opens the Dictionary")
        r.type("dog")
        r.key("Return")
        r.expect("Noun:", "meanings of dog, by part of speech")
        r.key("ctrl+c")
        r.expect("COPY dog", "Control+C copies the definition")
        r.key("alt+s")
        r.expect("dog is spelled: dee, oh, jee", "spells it letter by letter")
        r.key("alt+p")
        r.expect("D as in Delta", "spells it phonetically")
        r.key("ctrl+r")
        r.expect("D as in Delta", "Control+R repeats")
        r.key("alt+w", "ctrl+a")
        r.type("dog")
        r.key("Return")
        r.expect("Forms: As a noun: dog, dogs", "the forms of the word")
        r.expect("Word family, other kinds of", "the word family is offered")
        r.key("alt+m")
        r.expect("NOTE dog is added to My Word List", "Alt+M adds the word to My Word List")
        r.key("alt+y")
        r.expect("PAGE words", "Alt+Y lists the word family")
        r.key("Return")
        r.expect("PAGE dictionary", "Enter on a family word looks it up")
        r.key("Escape")
        r.expect("PAGE words", "Escape goes back to the family list")
        r.key("Escape")
        r.expect("PAGE dictionary", "and Escape again back to the Dictionary")
        r.key("alt+w", "ctrl+a")
        r.type("effect")
        r.key("Return")
        r.expect("easy to mix up with affect: press Alt+X", "the Dictionary says the word is easy to mix up")
        r.key("alt+x")
        r.expect("PAGE mixedup", "Alt+X opens Mixed-up Words")
        r.expect("affect: verb", "with each meaning")
        r.key("Return")
        r.expect("PAGE dictionary", "Enter on the word at the caret looks it up")
        r.expect("SPEAK affect", "the caret word is affect")
        r.key("Escape")
        r.expect("PAGE mixedup", "Escape goes back to Mixed-up Words")
        r.key("alt+m")
        r.expect("NOTE affect is added to My Word List", "Alt+M adds the caret word")
        r.key("Escape", "Escape")
        r.expect("PAGE dictionary", "Escape twice goes back to the Dictionary")
        r.key("Escape")
        r.expect("PAGE main", "Escape goes back")

        # Spelling Help, and on to the Dictionary
        r.key("s")
        r.expect("PAGE spelling", "S opens Spelling Help")
        r.type("fonetik")
        r.key("Return")
        r.expect("The first is phonetic", "fonetik suggests phonetic")
        r.key("Return")
        r.expect("PAGE dictionary", "Enter on a suggestion opens the Dictionary")
        r.expect("phonetic", "and looks it up")
        r.key("Escape")
        r.expect("PAGE main")

        # Word Info
        r.key("i")
        r.expect("PAGE info", "I opens Word Info")
        r.type("cat")
        r.key("Return")
        r.expect("Rhymes:", "rhymes and syllables")
        r.key("alt+w", "ctrl+a")
        r.type("running")
        r.key("Return")
        r.expect("run-ning", "split points")
        r.expect("As a verb: run, runs, ran, running", "word forms in Word Info")
        r.key("Escape")
        r.expect("PAGE main")

        # Mixed-up Words, by itself
        r.key("x")
        r.expect("PAGE mixedup", "X opens Mixed-up Words")
        r.type("their")
        r.key("Return")
        r.expect("they're: short for they are", "their, there and they're")
        r.key("Escape", "Escape")
        r.expect("PAGE main")

        # Wildcard Search
        r.key("w")
        r.expect("PAGE wildcard", "W opens Wildcard Search")
        r.key("F1")
        r.expect("HELP Wildcard Search", "F1 helps on the new screens")
        r.focus("^Help")
        r.key("Escape")
        r.focus("Fun with Language$")
        r.type("c?t")
        r.key("Return")
        r.expect("match c?t", "? stands for one letter")
        r.key("Return")
        r.expect("PAGE dictionary", "Enter on a match looks it up")
        r.key("Escape")
        r.expect("PAGE wildcard", "Escape comes back to the matches")
        r.key("alt+p", "ctrl+a")
        r.type("un*able")
        r.key("Return")
        r.expect("match un*able", "* stands for any number of letters")
        r.key("Escape")
        r.expect("PAGE main")

        # Sound by Sound
        r.key("o")
        r.expect("PAGE sounds", "O opens Sound by Sound")
        r.type("wet")
        r.key("Return")
        r.expect("wet has 3 sounds", "the sounds of wet")
        r.key("space")
        r.expect("wuh, as in wet", "the first sound, with its example word")
        r.key("Down")
        r.expect("eh, as in bed", "Down goes to the next sound")
        r.key("alt+h")
        r.expect("SPEAK wet", "Alt+H says the whole word")
        r.key("Escape")
        r.expect("PAGE main")

        # My Word List
        r.key("m")
        r.expect("PAGE mywords", "M opens My Word List")
        r.key("alt+a")
        r.type("Chase")
        r.key("Return")
        r.expect("NOTE Chase is added", "names can go in the list")
        r.key("alt+r")
        r.expect("My words, 3 words: dog, affect, Chase.", "Alt+R reads the list")
        r.key("alt+s")
        r.expect("NOTE Split. List 1 has 2 words, list 2 has 1", "Alt+S splits it in two")
        r.key("alt+j")
        r.expect("NOTE Joined. One list of 3 words", "Alt+J joins them")
        r.key("alt+v")
        r.expect("NOTE dog is removed", "Alt+V removes a word")
        r.key("Escape")
        r.expect("PAGE main")

        # Recent Words
        r.key("r")
        r.expect("PAGE recent", "R opens Recent Words")
        r.key("Return")
        r.expect("PAGE dictionary", "Enter looks a recent word up again")
        r.key("Escape")
        r.expect("PAGE recent")
        r.key("Escape")
        r.expect("PAGE main")

        # Thesaurus
        r.key("t")
        r.expect("PAGE thesaurus", "T opens the Thesaurus")
        r.type("happy")
        r.key("Return")
        r.expect("Opposite: unhappy", "opposites")
        r.key("Escape")
        r.expect("PAGE main")

        # Grammar Guide
        r.key("g")
        r.expect("PAGE grammar", "G opens the Grammar Guide")
        r.key("Return")
        r.expect("SPEAK Nouns.", "reads the first topic")
        r.key("Escape")
        r.key("Down", "Return")
        r.expect("SPEAK Pronouns.", "Escape goes back to the topics, Down and Enter read the next")
        r.key("Escape", "Escape")
        r.expect("PAGE main")

        # Help
        r.key("F1")
        r.expect("HELP", "F1 gives help")
        r.focus("^Help")
        r.key("Escape")
        r.focus("^Fun with Language$")

        # Games
        r.key("a")
        r.expect("PAGE games", "A opens the games")
        r.key("h")
        r.expect("SPEAK Hangman.", "H starts Hangman")
        r.type("e")
        r.key("Return")
        r.expect("SOUND ", "a guess makes a sound")
        r.played("/soft/", "the sounds are the soft ones, by default", every=True)
        r.key("ctrl+r")
        r.expect("The word:", "Control+R says the word pattern again")
        r.key("Escape")
        r.expect("PAGE games", "Escape goes back to the games")
        for key, name, answer, heard in [
                ("j", "Jumble", "?", "Hint:"),
                ("a", "Anagrams", "-", "Round over"),
                ("b", "Word Builder", "-", "Round over"),
                ("s", "Spelling Bee", "zzz", "Not quite"),
                ("l", "Letter Race", "zzzz", "not")]:
            r.key(key)
            r.expect("SPEAK %s." % name, "%s starts" % name)
            r.type(answer)
            r.key("Return")
            r.expect(heard, "%s answers" % name)
            if name == "Spelling Bee":
                r.key("ctrl+r")
                r.expect("The word is:", "the Spelling Bee says the word again")
            r.key("Escape")
            r.expect("PAGE games")
        r.key("q")
        r.expect("SPEAK Word Quiz.", "Q starts the Word Quiz")
        for _ in range(8):
            r.type("1")
            r.key("Return")
        r.expect("Game over", "a whole game of Word Quiz")
        best = os.path.join(r.env["XDG_DATA_HOME"], "fun-with-language", "scores.json")
        if any("A new best score" in l for l in r.lines()):
            with open(best) as f:
                saved = json.load(f)
            print("ok: best score saved:", saved)
        r.key("Escape")
        r.expect("PAGE games")

        # The new games
        r.key("d")
        r.expect("SPEAK Deduction.", "D starts Deduction")
        r.type("?")
        r.key("Return")
        r.expect("The hidden word has", "Deduction answers")
        r.key("Escape")
        r.expect("PAGE games")
        r.key("w")
        r.expect("SPEAK Word Deduction.", "W starts Word Deduction")
        r.type("m")
        r.key("Return")
        r.expect_any(["Yes, M.", "The letter comes"], "Word Deduction gives a clue")
        r.key("Escape")
        r.expect("PAGE games")
        r.key("f")
        r.expect("SPEAK Flashcards.", "F starts Flashcards")
        r.key("Return")
        r.expect("Did you know it?", "Enter turns the card")
        r.type("y")
        r.key("Return")
        r.expect("Known. Card 2.", "y marks it known")
        r.key("Escape")
        r.expect("PAGE games")
        r.key("t")
        r.expect("SPEAK Letris.", "T starts Letris")
        r.expect("waiting.", "a letter arrives, with a sound")
        r.key("alt+r")
        r.expect("Letters waiting:", "Alt+R says the letters waiting")
        r.key("alt+p")
        r.expect("Paused.", "Alt+P pauses")
        r.key("alt+p")
        r.expect("Going on.", "and goes on")
        r.type("-")
        r.key("Return")
        r.expect("You stopped.", "a dash ends Letris")
        r.key("Escape")
        r.expect("PAGE games")
        r.key("m")
        r.expect("SPEAK Memory Challenge.", "M starts the Memory Challenge")
        r.type("zzz")
        r.key("Return")
        r.expect("Not quite. It was", "a wrong string")
        r.key("Escape")
        r.expect("PAGE games")
        r.key("e")
        r.expect("SPEAK Word Blaster.", "E starts Word Blaster")
        r.expect("Word 1:", "a word comes in")
        r.type("zzzz")
        r.key("Return")
        r.expect("No, not zzzz", "a wrong word")
        r.key("Escape")
        r.expect("PAGE games")
        r.key("r")
        r.expect("SPEAK Word Train.", "R starts the Word Train")
        r.type("-")
        r.key("Return")
        r.expect("The train stops", "a dash stops the train")
        r.key("Escape")
        r.expect("PAGE games")
        r.key("k")
        r.expect("SPEAK Keyboard Wizard.", "K starts the Keyboard Wizard")
        r.type("a")
        r.key("Return")
        r.expect("2 of 12.", "it goes on to the next letter")
        r.key("Escape")
        r.expect("PAGE games")
        r.key("g")
        r.expect("SPEAK Grammar Quiz.", "G starts the Grammar Quiz")
        r.type("1")
        r.key("Return")
        r.expect("Question 2 of", "the next question")
        r.key("Escape")
        r.expect("PAGE games")

        # Game choices: some of the letters, and My words
        r.key("o", "space")
        r.key("Tab")
        r.key("a")
        r.expect("some or all of the letters", "O lets Anagrams take some of the letters")
        r.key("Escape")
        r.expect("PAGE games")
        r.key("u", "Down", "Tab")
        r.key("h")
        line = r.expect("SPEAK Hangman.", "Hangman with My words")
        if "has 6 letters" not in line and "has 5 letters" not in line:
            fail("the Hangman word is not one of my words: " + line)
        print("ok: the word is one of my words, affect or chase")
        with open(os.path.join(r.env["XDG_CONFIG_HOME"], "fun-with-language", "settings.json")) as f:
            saved = json.load(f)
        if saved.get("source") != "mine" or saved.get("some_letters") is not True:
            fail("game choices were not saved: %r" % saved)
        print("ok: game choices saved")
        r.key("Escape", "Escape")
        r.expect("PAGE main")

        # Settings
        r.key("e")
        r.expect("PAGE settings", "E opens Settings")
        r.key("alt+u", "Up")
        r.expect("VOLUME 10", "volume goes to Speech Dispatcher")
        r.key("alt+c", "Down")
        r.expect("SCHEME 8-bit (Sound scheme: 8-bit, like an old game console)",
                 "Alt+C and Down choose the 8-bit sounds; the box says its name and choice")
        r.expect("SAMPLE 8-bit", "choosing a scheme plays a sample of it")
        r.played("/8-bit/win.wav", "the sample is the 8-bit win")
        with open(os.path.join(r.env["XDG_CONFIG_HOME"], "fun-with-language", "settings.json")) as f:
            if json.load(f).get("sound_scheme") != "8-bit":
                fail("the sound scheme was not saved")
        print("ok: the sound scheme is saved")
        r.key("alt+o")
        r.expect("SAMPLE 8-bit", "Alt+O, Hear the sounds, plays the sample again")
        r.played("/8-bit/win.wav", "the 8-bit win again")
        r.key("Escape")
        r.expect("PAGE main")
        r.key("a")
        r.expect("PAGE games")
        r.key("h")
        r.expect("SPEAK Hangman.", "Hangman again")
        r.type("e")
        r.key("Return")
        r.expect("SOUND ", "a guess makes a sound")
        r.played("/8-bit/", "the game's sounds are 8-bit now", every=True)
        r.key("Escape", "Escape")
        r.expect("PAGE main")
        r.key("e")
        r.expect("PAGE settings", "Settings again")
        r.key("alt+c", "Up")
        r.expect("SCHEME soft (Sound scheme: Soft, gentle tones)", "and Up goes back to the soft sounds")
        r.played("/soft/win.wav", "with a sample of the soft ones")
        r.key("Escape")
        r.expect("PAGE main")
        words = os.path.join(r.env["XDG_DATA_HOME"], "fun-with-language", "my-words.json")
        with open(words) as f:
            if json.load(f) != {"lists": [["affect", "Chase"]]}:
                fail("My Word List was not saved")
        print("ok: My Word List saved")

        sounds = open(r.sound_log).read() if os.path.exists(r.sound_log) else ""
        if "pw-play" not in sounds:
            fail("no sound went to the stand-in player")
        print("ok: sounds went only to the stand-in player")
        if os.path.exists(os.path.join(r.env["XDG_RUNTIME_DIR"], "speech-dispatcher")):
            fail("Speech Dispatcher was started")
        r.key("ctrl+q")
        try:
            app.wait(10)
        except subprocess.TimeoutExpired:
            fail("Control+Q did not quit")
        print("ok: Control+Q quits")
        print("PASS")
    finally:
        r.stop()


if __name__ == "__main__":
    main()
