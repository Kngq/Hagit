"""Run with: python3 -m unittest"""

import json
import os
import subprocess
import tempfile
import unittest
from datetime import date, timedelta

import hagit
import themes
import views
from tracker import LOG_HEADING, HabitTracker, HagitError, demo_tracker

TODAY = date.today()


def ago(n):
    return TODAY - timedelta(days=n)


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.file = os.path.join(self.dir, "habits.json")
        self.readme = os.path.join(self.dir, "README.md")
        self.t = HabitTracker(self.file)


class DataTests(Base):
    def test_corrupt_file_is_refused_and_untouched(self):
        for bad in ("{oops", "[]", '{"Gym": {"completions": {"nope": true}}}'):
            with open(self.file, "w") as f:
                f.write(bad)
            with self.assertRaises(HagitError):
                HabitTracker(self.file)
            with open(self.file) as f:
                self.assertEqual(f.read(), bad)

    def test_old_file_format_loads(self):
        with open(self.file, "w") as f:
            json.dump({"Gym": {"created": "2026-10-20",
                               "completions": {"2026-10-19": True, "2026-10-20": False}}}, f)
        t = HabitTracker(self.file)
        self.assertEqual(t.total("Gym"), 1)
        self.assertEqual(t.start("Gym"), date(2026, 10, 19))

    def test_streak_survives_unfinished_today(self):
        self.t.add("Gym")
        for n in (1, 2, 3, 5):
            self.t.set_done("Gym", ago(n), True)
        self.assertEqual(self.t.streak("Gym", TODAY), 3)
        self.t.set_done("Gym", TODAY, True)
        self.assertEqual(self.t.streak("Gym", TODAY), 4)
        self.assertEqual(self.t.best_streak("Gym"), 4)

    def test_name_matching(self):
        self.t.add("Gym")
        self.t.add("Guitar")
        self.assertEqual(self.t.find("gy"), "Gym")
        with self.assertRaises(HagitError):
            self.t.find("g")
        with self.assertRaises(HagitError):
            self.t.remove("gy")  # deleting needs the whole name
        with self.assertRaises(HagitError):
            self.t.add("GYM")

    def test_rename_keeps_order_and_history(self):
        self.t.add("A")
        self.t.add("B")
        self.t.set_done("A", TODAY, True)
        self.t.rename("A", "Z")
        self.assertEqual(list(self.t.habits), ["Z", "B"])
        self.assertTrue(self.t.is_done("Z", TODAY))

    def test_future_is_refused(self):
        self.t.add("Gym")
        with self.assertRaises(HagitError):
            self.t.set_done("Gym", TODAY + timedelta(days=1), True)

    def test_perfect_day_log_stays_in_its_section(self):
        with open(self.readme, "w") as f:
            f.write(f"# Hi\n\n{LOG_HEADING}\n\n## After\n\ntext\n")
        self.t.add("Gym")
        self.t.set_done("Gym", TODAY, True)
        with open(self.readme) as f:
            text = f.read()
        self.assertLess(text.index(LOG_HEADING), text.index(str(TODAY)))
        self.assertLess(text.index(str(TODAY)), text.index("## After"))
        self.t.set_done("Gym", TODAY, False)
        with open(self.readme) as f:
            self.assertNotIn(str(TODAY), f.read())


class CommandTests(Base):
    def test_old_and_new_verbs(self):
        run = lambda s: hagit.run_command(self.t, s.split())
        run("add eat 4+ meals")
        run("complete eat 4+ meals yesterday")
        self.assertTrue(self.t.is_done("eat 4+ meals", ago(1)))
        run(f"uncheck eat 4+ meals {ago(1)}")
        self.assertFalse(self.t.is_done("eat 4+ meals", ago(1)))
        run("done eat")
        self.assertTrue(self.t.is_done("eat 4+ meals", TODAY))
        for bad in ("add", "nonsense", "nonsense x", "rename eat"):
            with self.assertRaises(HagitError):
                run(bad)


class ViewTests(Base):
    def test_every_view_fits_every_size(self):
        wide = demo_tracker(TODAY)
        for name in ("日本語の勉強をする毎日", "Run 🏃 " * 5, "x" * 60, "a", "b", "c", "d"):
            wide.add(name)
        for tracker in (wide, demo_tracker(TODAY), self.t):
            for view in views.VIEWS:
                for cols, rows in ((78, 20), (80, 24), (120, 50), (40, 10)):
                    st = views.State(tracker, TODAY, view=view)
                    for row in range(max(1, len(tracker.habits))):
                        st.row = st.heat = row
                        st.tick += 1
                        st.refresh()
                        lines = views.frame(st, cols, rows)
                        self.assertLessEqual(len(lines), rows)
                        for line in lines:
                            self.assertLessEqual(views.width(line), max(cols, 54))

    def test_footer_hints_fit(self):
        for view in views.VIEWS:
            st = views.State(self.t, TODAY, view=view)
            self.assertLessEqual(views.width(views.footer(st)[1]), views.WIDTH)

    def test_selected_habit_is_never_scrolled_away(self):
        for i in range(25):
            self.t.add(f"habit{i}")
        for view, mark in (("week", "> {} "), ("garden", ">{}<"), ("stats", "> {} ")):
            for row in range(25):
                st = views.State(self.t, TODAY, view=view, row=row)
                st.refresh()
                text = "\n".join(map(views.plain, views.frame(st, 80, 24)))
                self.assertIn(mark.format(f"habit{row}"), text)


class ThemeTests(Base):
    def setUp(self):
        super().setUp()
        old = os.environ.get("XDG_CONFIG_HOME")
        os.environ["XDG_CONFIG_HOME"] = self.dir
        self.addCleanup(views.set_theme, themes.DEFAULT)
        self.addCleanup(lambda: os.environ.pop("XDG_CONFIG_HOME") if old is None
                        else os.environ.update(XDG_CONFIG_HOME=old))

    def test_choice_is_remembered(self):
        self.assertEqual(themes.load(), themes.DEFAULT)
        hagit.run_command(self.t, ["theme", "Ocean"])
        self.assertEqual(themes.load(), "ocean")
        with self.assertRaises(HagitError):
            hagit.run_command(self.t, ["theme", "nope"])
        themes.save("gone-in-a-later-version")
        self.assertEqual(themes.load(), themes.DEFAULT)

    def test_demo_saves_nothing(self):
        hagit.run_command(demo_tracker(TODAY), ["theme", "ocean"])
        self.assertEqual(themes.load(), themes.DEFAULT)

    def test_themes_change_colour_only(self):
        st = views.State(demo_tracker(TODAY), TODAY)
        st.refresh()
        seen, texts = set(), set()
        for name in themes.THEMES:
            views.set_theme(name)
            lines = views.frame(st, 80, 40)
            seen.add("".join(lines))
            texts.add(views.plain("".join(lines)))
            picker = views.theme_picker(st, name, 78, 20)
            self.assertIn("escape cancel", views.plain(picker[-1]))
            self.assertTrue(all(views.width(x) <= 78 for x in picker))
        self.assertEqual((len(seen), len(texts)), (len(themes.THEMES), 1))


class SyncTests(Base):
    def setUp(self):
        super().setUp()
        env = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
               "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
        old = {k: os.environ.get(k) for k in env}
        os.environ.update(env)
        self.addCleanup(lambda: [os.environ.pop(k) if v is None else os.environ.update({k: v})
                                 for k, v in old.items()])
        self.remote = os.path.join(self.dir, "remote.git")
        subprocess.run(["git", "init", "-q", "--bare", self.remote], check=True)

    def clone(self, name):
        folder = os.path.join(self.dir, name)
        os.mkdir(folder)
        return HabitTracker(os.path.join(folder, "habits.json"))

    def test_two_machines(self):
        a, b = self.clone("a"), self.clone("b")
        a.add("Gym")
        a.add("Read")
        a.connect(self.remote)
        b.connect(self.remote)
        self.assertEqual(list(b.habits), ["Gym", "Read"])
        self.assertIn("Already", b.push())

        # Different edits on both sides merge.
        a.set_done("Gym", TODAY, True)
        a.push()
        b.rename("Read", "Read more")
        b.pull()
        self.assertTrue(b.is_done("Gym", TODAY))
        b.push()
        a.pull()
        self.assertIn("Read more", a.habits)

        # Clashing edits fail cleanly and leave a readable file.
        a.rename("Gym", "Lift")
        a.push()
        b.rename("Gym", "Swim")
        with self.assertRaises(HagitError):
            b.push()
        self.assertIn("Swim", HabitTracker(b.data_file).habits)

    def test_push_leaves_other_staged_files_alone(self):
        a = self.clone("a")
        a.add("Gym")
        a.connect(self.remote)
        with open(os.path.join(a.repo_dir, "other.txt"), "w") as f:
            f.write("wip")
        a._must_git("add", "add", "other.txt")
        a.add("Read")
        a.push()
        self.assertEqual(a._must_git("ls", "ls-tree", "--name-only", "HEAD"), "habits.json")


if __name__ == "__main__":
    unittest.main()
