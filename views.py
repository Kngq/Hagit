"""Turns habit data into lines of text. No input handling, no terminal modes."""

import math
import random
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, timedelta

import art
import themes
from tracker import longest_run

WIDTH = 78
VIEWS = ["week", "garden", "history", "stats", "trophies"]

# ---- colour and measuring ------------------------------------------------

EFFECTS = {"bold": "1", "dim": "2", "invert": "7"}
CODES = {}  # style name -> escape code, filled in by set_theme
ANSI = re.compile(r"\033\[[0-9;]*m")


def set_theme(name):
    CODES["theme"] = name
    CODES.update(EFFECTS)
    CODES.update(themes.THEMES[name][1])


def current_theme():
    return CODES["theme"]


set_theme(themes.DEFAULT)


def paint(text, *styles):
    codes = ";".join(filter(None, (CODES[s] for s in styles)))
    return f"\033[{codes}m{text}\033[0m" if text and codes else text


def plain(text):
    return ANSI.sub("", text)


def char_width(ch):
    if unicodedata.combining(ch) or ch in "\u200d\ufe0f":
        return 0
    return 2 if unicodedata.east_asian_width(ch) in "WF" else 1


def width(text):
    return sum(map(char_width, plain(text)))


def clip(text, limit):
    """Cut to `limit` columns, keeping colour codes intact."""
    if width(text) <= limit:
        return text
    out, used = [], 0
    for part in re.split(r"(\033\[[0-9;]*m)", text):
        if ANSI.fullmatch(part):
            out.append(part)
            continue
        for ch in part:
            if used + char_width(ch) > limit:
                return "".join(out) + "\033[0m"
            out.append(ch)
            used += char_width(ch)
    return "".join(out)


def fit(text, size):
    """Shorten with '..' or pad with spaces to exactly `size` columns."""
    if width(text) > size:
        text = clip(text, size - 2).replace("\033[0m", "") + ".."
    return text + " " * (size - width(text))


def center(text, size):
    gap = max(0, size - width(text))
    return " " * (gap // 2) + text + " " * (gap - gap // 2)


def bar(fraction, size, full="#", empty="-"):
    filled = round(max(0.0, min(1.0, fraction)) * size)
    # Only a real 100% looks full, and any progress at all shows.
    if fraction < 1:
        filled = min(filled, size - 1)
    if fraction > 0:
        filled = max(filled, 1)
    color = "green" if fraction >= 0.7 else "yellow" if fraction >= 0.4 else "red"
    return "[" + paint(full * filled, color) + paint(empty * (size - filled), "dim") + "]"


# ---- shared state --------------------------------------------------------

@dataclass
class State:
    tracker: object
    today: date
    view: str = "week"
    row: int = 0            # selected habit
    day: date = None        # selected day in the week view
    heat: int = 0           # history view: 0 = all habits, else habit number
    scroll: int = 0         # trophies view
    tick: int = 0           # animation clock
    message: str = ""
    demo: bool = False
    names: list = field(default_factory=list)

    def refresh(self):
        self.names = list(self.tracker.habits)
        self.row = max(0, min(self.row, len(self.names) - 1))
        self.heat = max(0, min(self.heat, len(self.names)))
        if self.day is None or self.day > self.today:
            self.day = self.today

    @property
    def selected(self):
        return self.names[self.row] if self.names else None


# ---- frame ---------------------------------------------------------------

def header(st, compact):
    done, due = st.tracker.day_score(st.today)
    frac = done / due if due else 0
    if compact:
        lines = [paint("[ HAGIT ]", "bold", "cyan") + f"  {st.today:%A, %B %d}".ljust(30)
                 + f"today {bar(frac, 20, '=', ' ')} {done}/{due}"]
    else:
        cat = art.cat(frac, st.tick, st.today.toordinal())
        lines = [paint(logo, "bold", "cyan") + "    " + paint(c, "yellow")
                 for logo, c in zip(art.LOGO, cat)]
        lines.append("")
    tabs = []
    for i, name in enumerate(VIEWS, 1):
        label = f" {i} {name.upper()} "
        tabs.append(paint(f"[{label}]", "bold", "yellow") if name == st.view
                    else paint(f" {label} ", "dim"))
    lines.append("".join(tabs) + (paint("  ~ demo ~", "magenta") if st.demo else ""))
    lines.append(paint("=" * WIDTH, "cyan"))
    return lines


HINTS = {
    "week": "arrows move  space tick  a add  d delete",
    "garden": "arrows move  space tick today  a add",
    "history": "up/down pick a habit",
    "stats": "up/down pick a habit",
    "trophies": "up/down scroll",
}


def footer(st):
    return [paint("-" * WIDTH, "cyan"),
            st.message or paint(HINTS[st.view] + "  c colors  s sync  ? help  q quit", "dim")]


def frame(st, cols, rows):
    """The whole screen as a list of lines, at most `rows` long."""
    if cols < WIDTH or rows < 20:
        return [f"Please make this window bigger (at least {WIDTH}x20).",
                f"It is {cols}x{rows} now."][:rows]
    top, bottom = header(st, compact=rows < 32), footer(st)
    room = rows - len(top) - len(bottom)
    body, focus = body_lines(st, room)
    if len(body) > room:
        # Keep the focused line in view and mark what's cut off.
        start = max(0, min(focus - room // 2, len(body) - room))
        more_below = start + room < len(body)
        body = body[start:start + room]
        if start:
            body[0] = paint(center("^ more ^", WIDTH), "dim")
        if more_below:
            body[-1] = paint(center("v more v", WIDTH), "dim")
    body += [""] * (room - len(body))
    pad = " " * ((cols - WIDTH) // 2)
    return [pad + clip(line, WIDTH) for line in top + body + bottom]


def body_lines(st, room=999):
    if not st.names:
        return empty_view(), 0
    return {"week": week_view, "garden": garden_view, "history": history_view,
            "stats": stats_view, "trophies": trophies_view}[st.view](st, room)


def snapshot(st):
    """Header plus one full view, for `hagit.py show`."""
    return header(st, compact=False) + body_lines(st)[0]


def empty_view():
    pot = [r"  \       /  ", r"   \_____/   ", r"   |     |   ", r"   |_____|   "]
    return ["", "", *[center(paint(l, "yellow"), WIDTH) for l in pot], "",
            center("An empty pot. What do you want to grow?", WIDTH),
            center("Press " + paint("a", "bold") + " to plant your first habit.", WIDTH)]


# ---- 1: week -------------------------------------------------------------

def week_view(st, room):
    t = st.tracker
    monday = st.day - timedelta(days=st.day.weekday())
    days = [monday + timedelta(days=i) for i in range(7)]
    when = "THIS WEEK" if st.today in days else "WEEK"
    lines = [paint(f"  {when}  {days[0]:%b %d} - {days[6]:%b %d, %Y}", "bold"), ""]

    names, dates = " " * 20, " " * 20
    for d in days:
        style = ("bold", "yellow") if d == st.today else ()
        names += paint(f" {d:%a} ".upper(), *style)
        dates += paint(f"  {d:%d} ", *(style or ("dim",)))
    lines += [names + "   WEEK      STREAK", dates]

    focus = 0
    for i, name in enumerate(st.names):
        here = i == st.row
        if here:
            focus = len(lines)
        row = (paint("> ", "bold", "yellow") if here else "  ")
        row += paint(fit(name, 17), "bold") if here else fit(name, 17)
        row += " "
        count = 0
        for d in days:
            done = t.is_done(name, d)
            count += done
            if done:
                mark, style = "#", ("bold", "green")
            elif d > st.today or d < t.start(name):
                mark, style = ".", ("dim",)
            else:
                mark, style = " ", ("dim",)
            box = f"[{mark}]" if mark != "." else " . "
            if here and d == st.day:
                box, style = f"<{mark}>", ("bold", "invert")
            row += " " + paint(box, *style) + " "
        row += f"  {bar(count / 7, 7)} "
        n = t.streak(name, st.today)
        flame = "*" * min(3, 1 + n // 7) if n else ""
        row += paint(f"{n:>3}d ", "bold") + paint(flame, "red") if n else paint("  -", "dim")
        lines.append(row)

    stairs = stairs_scene(st)
    if len(lines) + len(stairs) + 1 <= room:
        lines += [""] + stairs
    return lines, focus


def stairs_scene(st):
    """One stair per habit; the climber stands as high as today's count."""
    done, due = st.tracker.day_score(st.today)
    steps = max(1, min(due, 6))
    # With more than 6 habits each stair stands for several.
    at = steps if done == due else min(steps - 1, done * steps // max(due, 1))
    span = 54 // steps
    left, ground, goal = 6, 6, 12  # columns before the stairs and past the top
    total = left + ground + steps * span + goal
    grid = [[" "] * total for _ in range(steps + 4)]
    floor = len(grid) - 1

    def put(y, x, text):
        for i, ch in enumerate(text):
            if 0 <= y < len(grid) and 0 <= x + i < total and ch != " ":
                grid[y][x + i] = ch

    put(floor, left, "_" * ground)
    for s in range(1, steps + 1):
        x = left + ground + (s - 1) * span
        put(floor - s, x, "_" * (span + (goal if s == steps else 0)))
        for y in range(floor - s + 1, floor + 1):
            put(y, x, "|")
    flag_x = total - 4
    for y, piece in enumerate(["|>", "|", "|"]):
        put(floor - steps - 2 + y, flag_x, piece)
    who = art.CLIMBER_TOP if at == steps else art.CLIMBER
    x = left + 1 if at == 0 else left + ground + (at - 1) * span + span // 2 - 1
    # Feet share the row of the stair's surface.
    for y, piece in enumerate(who):
        put(floor - at - 2 + y, x, piece.rstrip())

    lines = []
    for y, cells in enumerate(grid):
        out = ""
        for cx, ch in enumerate(cells):
            on_climber = x <= cx < x + 3 and floor - at - 2 <= y <= floor - at and ch in r"o/\|"
            if on_climber:
                out += paint(ch, "bold", "yellow")
            elif cx >= flag_x and y <= floor - steps and ch in "|>":
                out += paint(ch, "bold", "red")
            elif cx < left + ground + at * span:
                out += paint(ch, "green") if ch != " " else ch
            else:
                out += paint(ch, "dim") if ch != " " else ch
        lines.append(out)
    left_over = due - done
    note = ("You made it to the top!" if due and not left_over
            else f"{left_over} more to reach the flag today")
    return lines + [center(note, WIDTH)]


# ---- 2: garden -----------------------------------------------------------

PLANT_COLORS = {"*": "magenta", "o": "red", "@": "green", ".": "green"}
CELL = 15


def garden_view(st, room):
    t = st.tracker
    lines, focus = sky(st), 0
    per_row = WIDTH // CELL
    for start in range(0, len(st.names), per_row):
        group = st.names[start:start + per_row]
        cells = []
        for i, name in enumerate(group, start):
            streak = t.streak(name, st.today)
            stage, sprite = art.plant(streak, t.total(name) > 0)
            # Neighbours sway out of step with each other.
            lean = 1 if stage != "seed" and (st.tick // 2 + i) % 4 == 0 else 0
            top = [""] * (art.PLANT_HEIGHT - len(sprite))
            cell = [" " * CELL for _ in top]
            for y, piece in enumerate(sprite):
                shift = lean if y < len(sprite) // 2 else 0
                piece = center(piece, CELL)
                piece = (" " * shift + piece)[:CELL]
                cell.append("".join(
                    paint(ch, "yellow" if stage == "wilted" else PLANT_COLORS.get(ch, "green"))
                    if ch != " " else ch for ch in piece))
            here = i == st.row
            label = fit(name, CELL - 4).rstrip()
            label = paint(f">{label}<", "bold", "yellow") if here else label
            tick = "[#]" if t.is_done(name, st.today) else "[ ]"
            note = f"{tick} {streak}d" if streak else f"{tick} {stage}"
            cells.append(cell + [center(label, CELL), center(paint(note, "dim"), CELL)])
        side = " " * ((WIDTH - CELL * len(group)) // 2)
        rows = [side + "".join(c[y] for c in cells) for y in range(len(cells[0]))]
        soil = paint(("^~~\"~^~~~,~~" * 8)[:WIDTH], "green")
        if start <= st.row < start + per_row:
            focus = len(lines) + art.PLANT_HEIGHT // 2 + 2
        lines += rows[:art.PLANT_HEIGHT] + [soil] + rows[art.PLANT_HEIGHT:] + [""]
    if any(t.streak(n, st.today) == 0 and t.total(n) for n in st.names):
        lines.append(center(paint("Wilted plants grow back as soon as you tick them.", "dim"), WIDTH))
    return lines, focus


def sky(st):
    """Sunny once everything's done today; clouds drift by until then."""
    done, due = st.tracker.day_score(st.today)
    grid = [[" "] * WIDTH for _ in range(3)]

    def put(sprite, x):
        for y, row in enumerate(sprite):
            for i, ch in enumerate(row):
                if ch != " ":
                    grid[y][(x + i) % WIDTH] = ch

    clouds = 0 if done == due else 1 if done * 2 >= due else 3
    for c in range(clouds):
        put(art.CLOUD, 14 + c * 22 + st.tick // 4)
    rows = [paint("".join(r), "blue") for r in grid]
    if clouds < 3:
        sun = art.SUN[st.tick // 3 % 2]
        # The sun sits on the right, over whatever cloud drifts behind it.
        rows = [paint("".join(g)[:WIDTH - 10], "blue") + paint(s, "bold", "yellow")
                for g, s in zip(grid, sun)]
    return rows


# ---- 3: history ----------------------------------------------------------

SHADES = [(".", ("dim",)), ("-", ("green",)), ("+", ("green",)),
          ("#", ("green",)), ("@", ("bold", "green"))]


def shade(score):
    """0..1 to a character. Only a full 1.0 earns '@'."""
    level = 0 if score <= 0 else 4 if score >= 1 else 1 + int(score * 3)
    ch, style = SHADES[level]
    return paint(ch, *style)


def history_view(st, room):
    t = st.tracker
    name = st.names[st.heat - 1] if st.heat else None
    begin = t.start(name) if name else t.first_day()

    def score(d):
        if name:
            return float(t.is_done(name, d))
        done, due = t.day_score(d)
        return done / due if due else 0.0

    weeks = 34
    monday = st.today - timedelta(days=st.today.weekday())
    first = monday - timedelta(weeks=weeks - 1)

    title = name or "All habits"
    lines = ["  " + paint(f"< {title} >", "bold", "yellow")
             + paint(f"   ({st.heat + 1} of {len(st.names) + 1})", "dim"), ""]
    months = [" "] * (weeks * 2 + 4)
    last_end = -1
    for w in range(weeks):
        d = first + timedelta(weeks=w)
        if (w == 0 or d.month != (d - timedelta(weeks=1)).month) and w * 2 > last_end:
            months[w * 2:w * 2 + 3] = f"{d:%b}"
            last_end = w * 2 + 3
    lines.append("       " + "".join(months))
    for wd in range(7):
        row = "  " + ["Mon", "   ", "Wed", "   ", "Fri", "   ", "Sun"][wd] + "  "
        for w in range(weeks):
            d = first + timedelta(weeks=w, days=wd)
            row += (shade(score(d)) if begin <= d <= st.today else " ") + " "
        lines.append(row)
    lines += ["", "       " + paint("less ", "dim")
              + " ".join(paint(c, *s) for c, s in SHADES) + paint(" more", "dim"), ""]

    # Which weekdays go best, over the same window.
    lines.append(paint("  BY WEEKDAY", "bold"))
    for wd, label in enumerate(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]):
        scores = [score(d) for w in range(weeks)
                  if begin <= (d := first + timedelta(weeks=w, days=wd)) <= st.today]
        if scores:
            avg = sum(scores) / len(scores)
            lines.append(f"  {label}  {bar(avg, 50, '=', ' ')} {avg:4.0%}")
        else:
            lines.append(f"  {label}  " + paint("no days yet", "dim"))
    return lines, 0


# ---- 4: stats ------------------------------------------------------------

def stats_view(st, room):
    t = st.tracker
    perfect = t.perfect_days()
    ticks = sum(t.total(n) for n in st.names)
    facts = [("TICKS", ticks), ("PERFECT DAYS", len(perfect)),
             ("BEST STREAK", f"{max(t.best_streak(n) for n in st.names)}d"),
             ("HABITS", len(st.names))]
    box = [paint("+----------------+", "cyan"), None, None, paint("+----------------+", "cyan")]
    side = paint("|", "cyan")
    lines = []
    for y in range(4):
        cells = []
        for label, value in facts:
            text = {1: paint(str(value), "bold"), 2: paint(label, "dim")}.get(y)
            cells.append(box[y] or side + center(text, 16) + side)
        lines.append("  ".join(cells))
    lines += ["", paint("  " + "HABIT".ljust(18) + "LAST 30 DAYS".ljust(32)
                        + "NOW   BEST   TOTAL", "bold")]
    focus = 0
    for i, name in enumerate(st.names):
        here = i == st.row
        if here:
            focus = len(lines)
        rate = t.rate(name, st.today)
        label = paint("> " + fit(name, 16), "bold", "yellow") if here else "  " + fit(name, 16)
        lines.append(f"{label}  {bar(rate, 22)} {rate:4.0%}  "
                     f"{t.streak(name, st.today):>3}d  {t.best_streak(name):>4}d  {t.total(name):>6}")

    name = st.selected
    lines += ["", paint(f"  {name}: ticks per week", "bold")]
    monday = st.today - timedelta(days=st.today.weekday())
    counts = [sum(t.is_done(name, monday - timedelta(weeks=w) + timedelta(days=i))
                  for i in range(7)) for w in range(17, -1, -1)]
    for level in range(7, 0, -1):
        lines.append(f"  {level if level in (7, 4, 1) else ' '} |"
                     + "".join("  " + (paint("##", "green") if c >= level else "  ")
                               for c in counts))
    lines.append("    +" + "-" * 72)
    lines.append("     " + "17 weeks ago" + "this week".rjust(60))
    return lines, focus


# ---- 5: trophies ---------------------------------------------------------

def trophies(tracker):
    """(engraving, title, progress, target) for every trophy."""
    names = list(tracker.habits)
    ticks = sum(tracker.total(n) for n in names)
    best = max((tracker.best_streak(n) for n in names), default=0)
    perfect = tracker.perfect_days()
    return [
        ("1", "First tick", ticks, 1),
        ("ALL", "Perfect day", len(perfect), 1),
        ("7", "Week streak", best, 7),
        ("30", "Month streak", best, 30),
        ("100", "100 ticks", ticks, 100),
        ("7x7", "Perfect week", longest_run(perfect), 7),
        ("500", "500 ticks", ticks, 500),
        ("C", "100-day streak", best, 100),
    ]


def trophies_view(st, room):
    shelf = trophies(st.tracker)
    won = sum(have >= need for _, _, have, need in shelf)
    lines = [paint(f"  {won} of {len(shelf)} won", "bold"), ""]
    cell = WIDTH // 4
    for start in range(0, len(shelf), 4):
        group = shelf[start:start + 4]
        sprites = [art.cup(sym) if have >= need else art.LOCKED
                   for sym, _, have, need in group]
        for y in range(len(art.LOCKED)):
            lines.append("".join(
                center(paint(s[y], *(("bold", "yellow") if have >= need else ("dim",))), cell)
                for s, (_, _, have, need) in zip(sprites, group)))
        lines.append(paint("=" * WIDTH, "yellow"))
        lines.append("".join(center(title, cell) for _, title, _, _ in group))
        lines.append("".join(
            center(paint("won!", "green") if have >= need
                   else paint(f"{have}/{need}", "dim"), cell)
            for _, _, have, need in group))
        lines.append("")
    # Focus drives scrolling, so let up/down move it through the list.
    st.scroll = max(0, min(st.scroll, len(lines) - 1))
    return lines, st.scroll


# ---- theme picker --------------------------------------------------------

def theme_picker(st, chosen, cols, rows):
    """Whole-screen list of themes, drawn in the one being tried."""
    listing = [paint("  PICK A THEME", "bold"), ""]
    for name, (about, _) in themes.THEMES.items():
        set_theme(name)  # so each sample shows its own colours
        sample = (paint("[##", "green") + paint("==", "yellow") + paint("--]", "red")
                  + paint(" @", "magenta") + paint(" ~", "blue") + paint(" |", "cyan"))
        set_theme(chosen)
        label = (paint("> " + name.ljust(9), "bold", "yellow") if name == chosen
                 else "  " + name.ljust(9))
        listing.append(f"{label} {sample}  " + paint(about, "dim"))
    flower = [""] * 3 + [
        "".join(paint(ch, PLANT_COLORS.get(ch, "green")) if ch != " " else ch for ch in row)
        for row in art.PLANTS[2][2]]
    body = [fit(line, WIDTH - 9) + (flower[i] if i < len(flower) else "")
            for i, line in enumerate(listing)]
    top = header(st, compact=rows < 32)
    lines = top + body + ["", paint("  up/down try one   enter keep it   escape cancel", "dim")]
    pad = " " * max(0, (cols - WIDTH) // 2)
    return [pad + clip(line, WIDTH) for line in lines[:rows]]


# ---- celebration and help ------------------------------------------------

def fireworks(step, rows, seed):
    """One frame of the perfect-day show (steps 0..17)."""
    rng = random.Random(seed)
    grid = [[(" ", ())] * WIDTH for _ in range(rows)]
    colors = ["red", "yellow", "magenta", "cyan", "green"]
    for _ in range(9):
        cx, cy = rng.randrange(8, WIDTH - 8), rng.randrange(3, max(4, rows - 3))
        color, age = rng.choice(colors), step - rng.randrange(0, 11)
        if 0 <= age <= 6:
            ch = "*" if age < 3 else "+" if age < 5 else "."
            for k in range(14):
                a = k * math.tau / 14
                x = round(cx + math.cos(a) * age * 2)
                y = round(cy + math.sin(a) * age)
                if 0 <= x < WIDTH and 0 <= y < rows:
                    grid[y][x] = (ch, ("bold", color))
    top = (rows - len(art.PERFECT)) // 2
    left = (WIDTH - len(art.PERFECT[0])) // 2
    for y, row in enumerate(art.PERFECT):
        for x, ch in enumerate(row):
            if 0 <= top + y < rows:
                grid[top + y][left + x] = (ch, ("bold", "yellow"))
    return ["".join(paint(ch, *style) for ch, style in row) for row in grid]


HELP = """\
  KEYS
    1-5 or tab    switch view
    arrows        move (going left past Monday opens last week)
    space, enter  tick or untick
    t             jump back to today
    a / r / d     add, rename, delete a habit
    s / p         push to GitHub / pull from GitHub
    c             pick a color theme
    :             type a command
    q             quit

  COMMANDS (after ':' or straight from your shell)
    done <habit> [date]        tick, e.g. done gym yesterday
    undo <habit> [date]        untick
    add <habit>                remove <habit>
    rename <old> to <new>      connect <repo-url>
    push                       pull
    theme                      theme <name>""".splitlines()
