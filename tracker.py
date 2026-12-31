"""Habit data: loading, saving, streak maths, the README log and GitHub sync.

Nothing in here prints. Methods return messages or raise HagitError, so the
same code serves the full-screen app and the one-shot commands.
"""

import json
import os
import random
import re
import subprocess
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

README_FILENAME = "README.md"
LOG_HEADING = "## Completion Log"

PERFECT_DAY_MESSAGES = [
    "Perfect day! Every habit crushed. 🔥",
    "Full clear — nothing left unchecked! 🏆",
    "Flawless day. All habits completed. 🌟",
    "100% done. Every single habit checked off. 💪",
    "Clean sweep — great job! ✅",
    "Officially a perfect habit day! 🎉",
    "Nailed it. Not one habit skipped today. 🚀",
]

ONE_DAY = timedelta(days=1)


class HagitError(Exception):
    """A problem worth showing to the user as-is."""


class HabitTracker:
    def __init__(self, data_file: Optional[str]):
        """data_file=None keeps everything in memory (used by --demo)."""
        self.data_file = os.path.abspath(data_file) if data_file else None
        self.repo_dir = os.path.dirname(self.data_file) if self.data_file else None
        self._stamp: Optional[Tuple[int, int]] = None
        self.habits: Dict[str, Any] = {}
        self.load()

    # ---- storage ---------------------------------------------------------

    def _file_stamp(self) -> Optional[Tuple[int, int]]:
        try:
            st = os.stat(self.data_file)
        except OSError:
            return None
        return st.st_mtime_ns, st.st_size

    def load(self) -> None:
        if not self.data_file:
            return
        stamp = self._file_stamp()
        if stamp is None:
            self.habits, self._stamp = {}, None
            return
        try:
            with open(self.data_file, encoding="utf-8") as f:
                data = json.load(f)
            for habit in data.values():
                habit.setdefault("completions", {})
                for day in [habit.setdefault("created", date.today().isoformat()),
                            *habit["completions"]]:
                    date.fromisoformat(day)
        except (OSError, ValueError, AttributeError, TypeError) as e:
            # Never fall back to an empty tracker: the next save would
            # overwrite the user's history.
            raise HagitError(
                f"Can't read {self.data_file} ({e}). "
                "Nothing was changed; fix or restore that file and try again."
            )
        self.habits, self._stamp = data, stamp

    def reload_if_changed(self) -> None:
        """Pick up edits made by another hagit process or a git pull."""
        if self.data_file and self._file_stamp() != self._stamp:
            self.load()

    def save(self) -> None:
        if not self.data_file:
            return
        # Write to a temp file then swap, so a crash can't leave half a file.
        tmp = self.data_file + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.habits, f, indent=2, ensure_ascii=False)
            f.write("\n")
        os.replace(tmp, self.data_file)
        self._stamp = self._file_stamp()

    # ---- editing ---------------------------------------------------------

    def find(self, name: str, allow_prefix: bool = True) -> str:
        """Resolve what the user typed to a habit name."""
        if name in self.habits:
            return name
        low = name.lower()
        hits = [h for h in self.habits if h.lower() == low]
        if not hits and allow_prefix and low:
            hits = [h for h in self.habits if h.lower().startswith(low)]
        if len(hits) == 1:
            return hits[0]
        if hits:
            raise HagitError(f"'{name}' could be: {', '.join(hits)}")
        raise HagitError(f"No habit called '{name}'.")

    def _check_new_name(self, name: str, ignoring: Optional[str] = None) -> str:
        name = " ".join(name.split())
        if not name or not name.isprintable():
            raise HagitError("A habit needs a name.")
        if any(h.lower() == name.lower() for h in self.habits if h != ignoring):
            raise HagitError(f"'{name}' already exists.")
        return name

    def add(self, name: str) -> str:
        name = self._check_new_name(name)
        today = date.today()
        self.habits[name] = {"created": today.isoformat(), "completions": {}}
        self.save()
        self._unlog_day(today)  # there's something left to do today again
        return f"Planted '{name}'."

    def remove(self, name: str) -> str:
        name = self.find(name, allow_prefix=False)
        del self.habits[name]
        self.save()
        return f"Removed '{name}'."

    def rename(self, old: str, new: str) -> str:
        old = self.find(old)
        new = self._check_new_name(new, ignoring=old)
        # Rebuild the dict so the habit keeps its place in the list.
        self.habits = {new if k == old else k: v for k, v in self.habits.items()}
        self.save()
        return f"Renamed '{old}' to '{new}'."

    def set_done(self, name: str, day: date, done: bool) -> str:
        name = self.find(name)
        if day > date.today():
            raise HagitError("That day hasn't happened yet.")
        completions = self.habits[name]["completions"]
        if done:
            completions[day.isoformat()] = True
        else:
            completions.pop(day.isoformat(), None)
        self.save()
        if self.is_perfect(day):
            self._log_perfect_day(day)
        else:
            self._unlog_day(day)
        return f"{name}: {'done' if done else 'not done'} on {day:%a %b %d}."

    # ---- statistics ------------------------------------------------------

    def is_done(self, name: str, day: date) -> bool:
        return bool(self.habits[name]["completions"].get(day.isoformat()))

    def done_days(self, name: str) -> List[date]:
        return sorted(date.fromisoformat(d)
                      for d, ok in self.habits[name]["completions"].items() if ok)

    def start(self, name: str) -> date:
        """First day this habit counts: when created, or earlier if backfilled."""
        created = date.fromisoformat(self.habits[name]["created"])
        return min([created, *self.done_days(name)[:1]])

    def first_day(self) -> Optional[date]:
        return min((self.start(h) for h in self.habits), default=None)

    def streak(self, name: str, today: date) -> int:
        """Days in a row up to today. An unfinished today doesn't break it."""
        day = today if self.is_done(name, today) else today - ONE_DAY
        count = 0
        while self.is_done(name, day):
            count += 1
            day -= ONE_DAY
        return count

    def best_streak(self, name: str) -> int:
        return longest_run(self.done_days(name))

    def total(self, name: str) -> int:
        return len(self.done_days(name))

    def rate(self, name: str, today: date, days: int = 30) -> float:
        """Share of the last `days` days done, ignoring days before it existed."""
        span = min(days, (today - self.start(name)).days + 1)
        if span <= 0:
            return 0.0
        return sum(self.is_done(name, today - i * ONE_DAY) for i in range(span)) / span

    def day_score(self, day: date) -> Tuple[int, int]:
        """(habits done, habits that existed) on a day."""
        due = [h for h in self.habits if self.start(h) <= day]
        return sum(self.is_done(h, day) for h in due), len(due)

    def is_perfect(self, day: date) -> bool:
        done, due = self.day_score(day)
        return due > 0 and done == due

    def perfect_days(self) -> List[date]:
        days = {d for h in self.habits for d in self.done_days(h)}
        return sorted(d for d in days if self.is_perfect(d))

    # ---- README perfect-day log ------------------------------------------

    def _readme_path(self) -> Optional[str]:
        return os.path.join(self.repo_dir, README_FILENAME) if self.repo_dir else None

    def _read_readme(self) -> str:
        path = self._readme_path()
        if not path or not os.path.exists(path):
            return ""
        with open(path, encoding="utf-8") as f:
            return f.read()

    def _log_perfect_day(self, day: date) -> None:
        if not self.repo_dir:
            return
        content = self._read_readme()
        if re.search(rf"^- \*\*{day}\*\* — ", content, re.MULTILINE):
            return
        entry = f"- **{day}** — {random.choice(PERFECT_DAY_MESSAGES)}\n"
        content = content.rstrip("\n") + "\n" if content.strip() else "# Hagit\n"
        if LOG_HEADING not in content:
            content += f"\n{LOG_HEADING}\n\n"
        # Add at the end of the log section, even if other sections follow it.
        body_start = content.index(LOG_HEADING) + len(LOG_HEADING)
        following = re.search(r"^## ", content[body_start:], re.MULTILINE)
        if following:
            cut = body_start + following.start()
            content = content[:cut].rstrip("\n") + "\n" + entry + "\n" + content[cut:]
        else:
            content += entry
        with open(self._readme_path(), "w", encoding="utf-8") as f:
            f.write(content)

    def _unlog_day(self, day: date) -> None:
        content = self._read_readme()
        new, removed = re.subn(rf"^- \*\*{day}\*\* — .*$\n?", "", content, flags=re.MULTILINE)
        if removed:
            with open(self._readme_path(), "w", encoding="utf-8") as f:
                f.write(new)

    # ---- GitHub sync -----------------------------------------------------
    # Uses the git you already have set up; credentials are never touched.

    def _git(self, *args: str) -> Tuple[bool, str]:
        try:
            r = subprocess.run(["git", *args], cwd=self.repo_dir,
                               capture_output=True, text=True)
        except FileNotFoundError:
            raise HagitError("git is not installed or not on PATH.")
        return r.returncode == 0, (r.stdout + r.stderr).strip()

    def _must_git(self, what: str, *args: str) -> str:
        ok, out = self._git(*args)
        if not ok:
            raise HagitError(f"{what} failed: {out}")
        return out

    def _require_repo(self) -> Tuple[str, str]:
        """(remote url, current branch), or a helpful error."""
        if not self.repo_dir:
            raise HagitError("Sync is switched off in demo mode.")
        ok, url = self._git("remote", "get-url", "origin")
        if not ok:
            raise HagitError("Not linked to GitHub yet. Use: connect <repo-url>")
        ok, branch = self._git("branch", "--show-current")
        if not ok or not branch:
            raise HagitError("This repo isn't on a branch, so there's nowhere to sync.")
        return url, branch

    def _commit_data(self, message: Optional[str] = None) -> bool:
        """Commit only the habit data and README, never other staged work."""
        files = [os.path.basename(self.data_file)]
        if os.path.exists(self._readme_path()):
            files.append(README_FILENAME)
        self.save()
        self._must_git("Staging", "add", "--", *files)
        clean, _ = self._git("diff", "--cached", "--quiet", "--", *files)
        if clean:
            return False
        message = message or f"Update habits - {datetime.now():%Y-%m-%d %H:%M:%S}"
        self._must_git("Commit", "commit", "-m", message, "--", *files)
        return True

    def _rebase_onto_remote(self, branch: str) -> None:
        for state in ("rebase-merge", "rebase-apply", "MERGE_HEAD"):
            path = self._must_git("git", "rev-parse", "--git-path", state)
            if os.path.exists(os.path.join(self.repo_dir, path)):
                raise HagitError("A merge or rebase is already in progress; finish it first.")
        ok, out = self._git("pull", "--rebase", "--autostash", "origin", branch)
        if not ok:
            # Don't leave conflict markers inside habits.json.
            self._git("rebase", "--abort")
            raise HagitError(f"Pull failed, your local habits are unchanged: {out}")
        self.load()

    def push(self) -> str:
        url, branch = self._require_repo()
        self._commit_data()
        ok, out = self._git("push", "-u", "origin", branch)
        if not ok and ("rejected" in out or "non-fast-forward" in out):
            self._rebase_onto_remote(branch)
            ok, out = self._git("push", "-u", "origin", branch)
        if not ok:
            raise HagitError(f"Push failed: {out}")
        if "up-to-date" in out.lower():
            return "Already in sync with GitHub."
        return f"Pushed to {url} ({branch})."

    def pull(self) -> str:
        url, branch = self._require_repo()
        self._commit_data()  # so local check-offs are merged, not in the way
        self._rebase_onto_remote(branch)
        return f"Pulled from {url} ({branch})."

    def connect(self, url: str) -> str:
        """Link to a GitHub repo, adopting any data already there."""
        if not self.repo_dir:
            raise HagitError("Sync is switched off in demo mode.")
        if not self._git("rev-parse", "--is-inside-work-tree")[0]:
            self._must_git("git init", "init")
        has_origin, _ = self._git("remote", "get-url", "origin")
        self._must_git("Setting the remote", "remote",
                       "set-url" if has_origin else "add", "origin", url)

        out = self._must_git("Reaching the repo", "ls-remote", "--symref", "origin", "HEAD")
        head = re.search(r"^ref: refs/heads/(\S+)", out, re.MULTILINE)
        has_commits, _ = self._git("rev-parse", "HEAD")
        if head and not has_commits:
            branch = head.group(1)
            self._must_git("Fetch", "fetch", "origin", branch)
            # Plain checkout refuses to overwrite local files, which is what we want.
            self._must_git("Checkout", "checkout", "-B", branch, f"origin/{branch}")
            self.load()
            return f"Connected to {url} and loaded its habits."
        if head:
            return f"Connected to {url}. It already has commits, so pull before you push."
        self._commit_data("Initial habit tracker data")
        return self.push()


def longest_run(days: List[date]) -> int:
    """Longest stretch of consecutive dates in a sorted list."""
    best = run = 0
    prev = None
    for day in days:
        run = run + 1 if prev and day - prev == ONE_DAY else 1
        best = max(best, run)
        prev = day
    return best


def demo_tracker(today: date) -> HabitTracker:
    """A made-up half year of history, kept only in memory."""
    rng = random.Random(7)
    tracker = HabitTracker(None)
    # name, days of history, chance per day, current streak, done today
    for name, age, chance, streak, done_today in [
        ("Read", 180, 0.80, 41, True),
        ("Gym", 180, 0.55, 9, True),
        ("Meditate", 150, 0.70, 18, True),
        ("Study", 120, 0.65, 4, False),
        ("Drink water", 90, 0.75, 1, True),
        ("Floss", 60, 0.40, 0, False),
    ]:
        done = {today} if done_today else set()
        yesterday = today - ONE_DAY
        run = streak - done_today
        done |= {yesterday - i * ONE_DAY for i in range(run)}
        # Leave a gap before the streak so its length is exact.
        done |= {today - i * ONE_DAY for i in range(run + 2, age) if rng.random() < chance}
        tracker.habits[name] = {
            "created": (today - (age - 1) * ONE_DAY).isoformat(),
            "completions": {d.isoformat(): True for d in sorted(done)},
        }
    return tracker
