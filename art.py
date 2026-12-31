"""All the ASCII art. Plain data plus a few small helpers, strictly 7-bit."""

LOGO = [
    r" _   _    _    ____ ___ _____ ",
    r"| | | |  / \  / ___|_ _|_   _|",
    r"| |_| | / _ \| |  _ | |  | |  ",
    r"|  _  |/ ___ \ |_| || |  | |  ",
    r"|_| |_/_/   \_\____|___| |_|  ",
]

PERFECT = [
    r" ____  _____ ____  _____ _____ ____ _____   ____    _ __   __",
    r"|  _ \| ____|  _ \|  ___| ____/ ___|_   _| |  _ \  / \\ \ / /",
    r"| |_) |  _| | |_) | |_  |  _|| |     | |   | | | |/ _ \\ V / ",
    r"|  __/| |___|  _ <|  _| | |__| |___  | |   | |_| / ___ \| |  ",
    r"|_|   |_____|_| \_\_|   |_____\____| |_|   |____/_/   \_\_|  ",
]

# The cat's face follows today's progress: (minimum fraction done, eyes, lines)
CAT_MOODS = [
    (1.0, "^.^", ["Purrfect day!", "Every box ticked. Proud of you.", "Nothing left. Nap time?"]),
    (0.6, "o.o", ["So close! I can smell it.", "Nearly there. Keep going!", "Just a little more..."]),
    (0.01, "o.o", ["Good start. What's next?", "One paw at a time.", "Ooh, momentum!"]),
    (0.0, "-.-", ["zzz... wake me with a habit", "New day, empty boxes.", "Pick the easiest one first."]),
]


def cat(fraction, tick, day_number):
    """Five lines: the cat with a speech bubble. Blinks now and then."""
    eyes, lines = next((e, l) for floor, e, l in CAT_MOODS if fraction >= floor)
    if eyes == "o.o" and tick % 9 == 8:
        eyes = "-.-"
    say = lines[day_number % len(lines)]
    tail = "~" if tick % 4 < 2 else "-"
    return [
        "         ." + "-" * (len(say) + 2) + ".",
        r" /\_/\   | " + say + " |",
        f"( {eyes} ) <" + "-" * (len(say) + 2) + "'",
        f" > {'w' if fraction >= 1 else '^'} <",
        f"(_/ \\_){tail}{tail}",
    ]


# Plants grow with the current streak: (minimum streak, stage name, art)
PLANTS = [
    (30, "tree", [
        r"   .@@@.   ",
        r" .@@o@@@@. ",
        r"@@@@@@@o@@@",
        r"'@@o@@@@@@'",
        r"  '@|||@'  ",
        r"    |||    ",
        r"   /|||\   ",
    ]),
    (14, "blooms", [
        r" _ _   _ _ ",
        r"(_*_) (_*_)",
        r"(_|_) (_|_)",
        r"   \ _ /   ",
        r"  \ \|/ /  ",
        r"   \_|_/   ",
        r"     |     ",
    ]),
    (7, "flower", [
        r"  _ _  ",
        r" (_*_) ",
        r" (_|_) ",
        r"   |   ",
        r" \ | / ",
        r"  \|/  ",
        r"   |   ",
    ]),
    (3, "bud", [
        r"   .   ",
        r"  (|)  ",
        r"_  |  _",
        r"\\_|_//",
        r"   |   ",
    ]),
    (1, "sprout", [
        r" _   _ ",
        r"(_\ /_)",
        r"   |   ",
    ]),
]

WILTED = [
    r"   .-.  ",
    r"  /   \ ",
    r"(_*)  | ",
    r" ' .  | ",
    r"    \_| ",
    r"      | ",
]

SEED = [
    r"   .   ",
    r"._(_)_.",
]

PLANT_HEIGHT = 7


def plant(streak, ever_done):
    """(stage name, art) for a habit."""
    for floor, stage, sprite in PLANTS:
        if streak >= floor:
            return stage, sprite
    return ("wilted", WILTED) if ever_done else ("seed", SEED)


SUN = [
    [r" \ | / ", r"-- O --", r" / | \ "],
    [r"  \|/  ", r" --O-- ", r"  /|\  "],
]
MOON = [r"  _.._ ", r" ( (   ", r"  `-.) "]
CLOUD = [r"    .--.    ", r" .-(    ).  ", r"(___.__)__) "]


def cup(symbol):
    """A trophy cup with up to three characters engraved on it."""
    return [
        r"  _______  ",
        r" |       | ",
        "(|" + symbol.center(7) + "|)",
        r" |       | ",
        r"  \     /  ",
        r"   `---'   ",
        r"   _|_|_   ",
    ]


LOCKED = [
    r"  .......  ",
    r" :       : ",
    r"(:   ?   :)",
    r" :       : ",
    r"  .     .  ",
    r"   `...'   ",
    r"   _:_:_   ",
]

CLIMBER = [r" o ", r"/|\ ", r"/ \ "]
CLIMBER_TOP = [r"\o/", r" | ", r"/ \ "]
