#!/usr/bin/env python3
"""Hagit: an ASCII-art habit tracker for the terminal.

    python3 hagit.py                 open the tracker
    python3 hagit.py --demo          try it with made-up habits
    python3 hagit.py show garden     print one view and exit
    python3 hagit.py done gym        tick a habit without opening it
"""

import argparse
import os
import random
import select
import shutil
import sys
import time
from datetime import date, timedelta

import themes
import views
from tracker import HabitTracker, HagitError, demo_tracker

try:
    import termios
    import tty
except ImportError:  # Windows: one-shot commands still work
    termios = None

DEFAULT_FILE = os.path.join(os.path.dirname(os.path.realpath(__file__)), "habits.json")
SYNC_COMMANDS = {"push", "sync", "pull", "connect"}


# ---- commands shared by the shell and the ':' prompt ---------------------

def parse_day(word):
    """A date for 'today', 'yesterday' or YYYY-MM-DD, else None."""
    if word.lower() in ("today", "yesterday"):
        return date.today() - timedelta(days=word.lower() == "yesterday")
    try:
        return date.fromisoformat(word)
    except ValueError:
        return None


def run_command(tracker, words):
    """Run one command and return what to tell the user."""
    verb, rest = words[0].lower(), words[1:]
    if verb in ("push", "sync"):
        return tracker.push()
    if verb == "pull":
        return tracker.pull()
    if verb == "theme":
        if not rest:
            return "Themes: " + ", ".join(themes.THEMES)
        name = rest[0].lower()
        if name not in themes.THEMES:
            raise HagitError(f"No theme called '{name}'. Try: {', '.join(themes.THEMES)}")
        views.set_theme(name)
        if tracker.data_file:  # the demo saves nothing
            save_theme(name)
        return f"Theme set to {name}."
    if not rest:
        if verb in ("add", "remove", "done", "complete", "undo", "uncheck", "rename", "connect"):
            raise HagitError(f"'{verb}' needs something after it. Press ? for examples.")
        raise HagitError(f"Unknown command '{verb}'. Press ? for the list.")
    text = " ".join(rest)
    if verb == "add":
        return tracker.add(text)
    if verb == "remove":
        return tracker.remove(text)
    if verb == "connect":
        return tracker.connect(rest[0])
    if verb == "rename":
        old, sep, new = text.partition(" to ")
        if not sep:
            raise HagitError("Use: rename <old> to <new>")
        return tracker.rename(old, new)
    if verb in ("done", "complete", "undo", "uncheck"):
        day = parse_day(rest[-1]) if len(rest) > 1 else None
        name = " ".join(rest[:-1]) if day else text
        return tracker.set_done(name, day or date.today(), verb in ("done", "complete"))
    raise HagitError(f"Unknown command '{verb}'. Press ? for the list.")


def save_theme(name):
    try:
        themes.save(name)
    except OSError as e:
        raise HagitError(f"Using {name}, but couldn't remember it: {e}")


# ---- terminal ------------------------------------------------------------

ESCAPES = {
    "[A": "up", "[B": "down", "[C": "right", "[D": "left",
    "OA": "up", "OB": "down", "OC": "right", "OD": "left",
    "[Z": "backtab",
}
PLAIN_KEYS = {"\r": "enter", "\n": "enter", "\t": "tab", "\x7f": "backspace",
              "\b": "backspace", "\x03": "quit", "\x04": "quit"}


class Terminal:
    """Full-screen mode: raw keys in, whole frames out, always restored."""

    def __init__(self):
        self.fd = sys.stdin.fileno()
        self.pending = b""
        self.keys = []
        self.last = None

    def __enter__(self):
        self.saved = termios.tcgetattr(self.fd)
        self.start()
        return self

    def __exit__(self, *exc):
        self.stop()

    def start(self):
        tty.setraw(self.fd)
        self.write("\033[?1049h\033[?25l")
        self.last = None

    def stop(self):
        self.write("\033[?25h\033[?1049l")
        termios.tcsetattr(self.fd, termios.TCSADRAIN, self.saved)

    @staticmethod
    def write(text):
        sys.stdout.write(text)
        sys.stdout.flush()

    def draw(self, lines):
        if not USE_COLOR:
            lines = [views.plain(line) for line in lines]
        if lines == self.last:
            return
        self.last = lines
        # Raw mode needs \r\n. Clearing line by line avoids flicker.
        self.write("\033[H" + "\r\n".join(line + "\033[K" for line in lines) + "\033[J")

    def key(self, timeout):
        """Next key name or character, or None after `timeout` seconds."""
        if not self.keys:
            if not select.select([self.fd], [], [], timeout)[0]:
                return None
            data = os.read(self.fd, 1024)
            if not data:
                return "quit"
            self.keys = self.decode(self.pending + data)
        return self.keys.pop(0) if self.keys else None

    def decode(self, data):
        # Hold back a UTF-8 character split across two reads.
        for cut in range(4):
            try:
                text = data[:len(data) - cut].decode()
                self.pending = data[len(data) - cut:]
                break
            except UnicodeDecodeError:
                continue
        else:
            text, self.pending = data.decode(errors="ignore"), b""
        keys, i = [], 0
        while i < len(text):
            if text[i] != "\033":
                keys.append(PLAIN_KEYS.get(text[i], text[i]))
                i += 1
            elif text[i + 1:i + 2] in ("[", "O"):
                end = i + 2
                while end < len(text) and not "@" <= text[end] <= "~":
                    end += 1
                keys.append(ESCAPES.get(text[i + 1:end + 1], "unknown"))
                i = end + 1
            else:
                keys.append("escape")
                i += 1
        return keys


# ---- app -----------------------------------------------------------------

class App:
    def __init__(self, tracker, terminal, demo=False):
        self.tracker = tracker
        self.term = terminal
        self.st = views.State(tracker, date.today(), demo=demo)
        self.message_until = 0.0

    def say(self, text, *style):
        # Git output can span lines; the footer has room for one.
        self.st.message = views.paint(" ".join(text.split()), *(style or ("green",)))
        self.message_until = time.monotonic() + 6

    def size(self):
        return shutil.get_terminal_size((80, 24))

    def draw(self):
        cols, rows = self.size()
        self.term.draw(views.frame(self.st, cols, rows))

    def run(self):
        while True:
            today = date.today()
            if today != self.st.today:  # left open past midnight
                if self.st.day == self.st.today:
                    self.st.day = today
                self.st.today = today
            if self.st.message and time.monotonic() > self.message_until:
                self.st.message = ""
            self.tracker.reload_if_changed()
            self.st.refresh()
            self.draw()
            key = self.term.key(0.4)
            self.st.tick += key is None
            if key in ("q", "quit"):
                return
            if key:
                try:
                    self.handle(key)
                except HagitError as e:
                    self.say(str(e), "red")

    def handle(self, key):
        st = self.st
        if key in ("1", "2", "3", "4", "5"):
            st.view = views.VIEWS[int(key) - 1]
        elif key in ("tab", "backtab"):
            step = 1 if key == "tab" else -1
            st.view = views.VIEWS[(views.VIEWS.index(st.view) + step) % len(views.VIEWS)]
        elif key in ("up", "k", "down", "j"):
            self.move_vertical(-1 if key in ("up", "k") else 1)
        elif key in ("left", "h", "right", "l"):
            self.move_horizontal(-1 if key in ("left", "h") else 1)
        elif key == "t":
            st.day = st.today
        elif key in (" ", "enter") and st.names and st.view in ("week", "garden"):
            self.toggle(st.selected, st.day if st.view == "week" else st.today)
        elif key == "a":
            name = self.ask("New habit: ")
            if name:
                self.say(self.tracker.add(name))
                st.row = len(self.tracker.habits) - 1
        elif key == "r" and self.has_selection():
            name = self.ask(f"Rename '{st.selected}' to: ")
            if name:
                self.say(self.tracker.rename(st.selected, name))
        elif key == "d" and self.has_selection():
            if self.confirm(f"Delete '{st.selected}' and all its history?"):
                self.say(self.tracker.remove(st.selected))
        elif key == "s":
            if self.confirm("Push your habits to GitHub?"):
                self.command(["push"])
        elif key == "p":
            self.command(["pull"])
        elif key == ":":
            words = self.ask(":").split()
            if words:
                self.command(words)
        elif key == "c":
            self.pick_theme()
        elif key == "?":
            self.help()

    def has_selection(self):
        return bool(self.st.names) and self.st.view in ("week", "garden", "stats")

    def move_vertical(self, step):
        st = self.st
        if st.view == "history":
            st.heat = (st.heat + step) % (len(st.names) + 1)
        elif st.view == "trophies":
            # Jump far enough that a short window actually scrolls.
            st.scroll += step * 8
        elif st.view == "garden":
            target = st.row + step * (views.WIDTH // views.CELL)
            if 0 <= target < len(st.names):
                st.row = target
        else:
            st.row += step

    def move_horizontal(self, step):
        st = self.st
        if st.view == "week":
            st.day = min(st.today, st.day + timedelta(days=step))
        elif st.view == "garden":
            st.row += step
        elif st.view == "history":
            self.move_vertical(step)

    def toggle(self, name, day):
        done = not self.tracker.is_done(name, day)
        self.say(self.tracker.set_done(name, day, done))
        if done and day == self.st.today and self.tracker.is_perfect(day):
            self.celebrate()

    def command(self, words):
        verb = words[0].lower()
        if verb in ("quit", "exit"):
            self.term.keys.insert(0, "quit")
        elif verb == "help":
            self.help()
        elif verb == "theme" and len(words) == 1:
            self.pick_theme()
        elif verb in SYNC_COMMANDS:
            # Leave full-screen so git or ssh can ask for a password.
            self.term.stop()
            print(f"hagit: {verb}...", flush=True)
            try:
                result = run_command(self.tracker, words)
            finally:
                self.term.start()
            self.say(result)
        else:
            before = self.tracker.is_perfect(self.st.today)
            self.say(run_command(self.tracker, words))
            if verb in ("done", "complete") and not before \
                    and self.tracker.is_perfect(self.st.today):
                self.celebrate()

    # ---- prompts and overlays ----

    def ask(self, label):
        """One-line text input in the footer. Escape cancels."""
        text = ""
        while True:
            # Show the tail when the text outgrows the line.
            room = views.WIDTH - views.width(label) - 1
            shown = text
            while views.width(shown) > room:
                shown = shown[1:]
            self.st.message = views.paint(label, "bold", "yellow") + shown + "_"
            self.draw()
            key = self.term.key(0.4)
            if key in ("escape", "quit"):
                text = ""
            if key in ("escape", "quit", "enter"):
                self.st.message = ""
                return text.strip()
            if key == "backspace":
                text = text[:-1]
            elif key and len(key) == 1 and key.isprintable():
                text += key

    def confirm(self, question):
        self.st.message = views.paint(question + "  y/n", "bold", "red")
        self.draw()
        key = None
        while key is None:
            key = self.term.key(60)
        self.st.message = ""
        return key in ("y", "Y")

    def pick_theme(self):
        """Live preview: the screen takes on each theme as you move."""
        before = views.current_theme()
        names = list(themes.THEMES)
        at = names.index(before)
        while True:
            views.set_theme(names[at])
            self.term.draw(views.theme_picker(self.st, names[at], *self.size()))
            key = self.term.key(60)
            if key in ("down", "j", "right", "l", "c", "tab"):
                at = (at + 1) % len(names)
            elif key in ("up", "k", "left", "h", "backtab"):
                at = (at - 1) % len(names)
            elif key in ("enter", " "):
                self.say(run_command(self.tracker, ["theme", names[at]]))
                return
            elif key in ("escape", "q", "quit"):
                views.set_theme(before)
                return

    def help(self):
        cols, rows = self.size()
        pad = " " * max(0, (cols - views.WIDTH) // 2)
        lines = [*views.HELP, "", "  Press any key to go back."]
        self.term.draw([pad + views.clip(line, views.WIDTH) for line in lines[:rows]])
        while self.term.key(60) is None:
            pass

    def celebrate(self):
        cols, rows = self.size()
        if cols < views.WIDTH:
            return
        pad = " " * ((cols - views.WIDTH) // 2)
        seed = random.random()
        for step in range(18):
            self.term.draw([pad + line for line in views.fireworks(step, rows, seed)])
            if self.term.key(0.09):  # any key skips the show
                return


USE_COLOR = sys.stdout.isatty() and "NO_COLOR" not in os.environ


def main():
    parser = argparse.ArgumentParser(
        description="An ASCII-art habit tracker for the terminal.",
        epilog="commands: show [week|garden|history|stats|trophies], done, undo, add, "
               "remove, rename <old> to <new>, theme [name], connect <url>, push, pull")
    parser.add_argument("--demo", action="store_true",
                        help="use made-up habits; nothing is saved")
    parser.add_argument("--file", default=DEFAULT_FILE, help="habit data to use")
    parser.add_argument("command", nargs="*", help="run one command and exit")
    args = parser.parse_args()

    tracker = demo_tracker(date.today()) if args.demo else HabitTracker(args.file)
    words = args.command
    views.set_theme(themes.load())
    if words and words[0] != "show":
        print(run_command(tracker, words))
        return
    if words or not (sys.stdin.isatty() and sys.stdout.isatty()):
        view = words[1] if len(words) > 1 else "week"
        if view not in views.VIEWS:
            raise HagitError(f"No view called '{view}'. Try: {', '.join(views.VIEWS)}")
        st = views.State(tracker, date.today(), view=view, demo=args.demo)
        st.refresh()
        for line in views.snapshot(st):
            print((line if USE_COLOR else views.plain(line)).rstrip())
        return
    if termios is None:
        raise HagitError("The full-screen app needs macOS, Linux or WSL. "
                         "Commands like 'show' and 'done' work here.")
    with Terminal() as terminal:
        App(tracker, terminal, args.demo).run()


if __name__ == "__main__":
    try:
        main()
    except HagitError as e:
        sys.exit(f"hagit: {e}")
    except KeyboardInterrupt:
        pass
