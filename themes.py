"""Colour themes, and remembering which one you picked.

Each theme gives the six colour names used by views.py a new look. Numbers are
from the 256-colour palette, which every modern terminal supports. Themes only
set text colours, so your terminal's own background always shows through.
"""

import os

NAMES = ("red", "yellow", "green", "cyan", "blue", "magenta")


def _palette(*numbers):
    return {name: f"38;5;{n}" for name, n in zip(NAMES, numbers)}


# What each colour is used for:
#   red      low scores, flames     cyan     logo and lines
#   yellow   selection, cat, cups   blue     clouds
#   green    done, plants           magenta  flowers
THEMES = {
    "classic": ("your terminal's own colors",
                dict(zip(NAMES, ("31", "33", "32", "36", "34", "35")))),
    "forest": ("moss, bark and mushrooms", _palette(131, 179, 71, 108, 66, 174)),
    "ocean": ("deep water and coral", _palette(209, 222, 43, 39, 67, 211)),
    "sunset": ("orange sky, purple dusk", _palette(197, 220, 209, 205, 97, 213)),
    "candy": ("bubblegum and mint", _palette(204, 228, 121, 212, 117, 183)),
    "matrix": ("green on green", _palette(34, 156, 46, 40, 29, 120)),
    "paper": ("darker inks for light backgrounds", _palette(124, 130, 28, 24, 61, 126)),
    "mono": ("no color at all", dict.fromkeys(NAMES, "")),
}
DEFAULT = "classic"


def _settings_file():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "hagit", "theme")


def load():
    """The saved theme name, or the default if there's no usable one."""
    try:
        with open(_settings_file(), encoding="utf-8") as f:
            name = f.read().strip()
    except (OSError, ValueError):
        return DEFAULT
    return name if name in THEMES else DEFAULT


def save(name):
    path = _settings_file()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(name + "\n")
