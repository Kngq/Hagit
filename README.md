# Hagit

An ASCII-art habit tracker for your terminal. Tick off habits, grow a garden, and push your history to GitHub so your streaks live in your commits.

```
 _   _    _    ____ ___ _____              .---------------------------.
| | | |  / \  / ___|_ _|_   _|     /\_/\   | Nearly there. Keep going! |
| |_| | / _ \| |  _ | |  | |      ( o.o ) <---------------------------'
|  _  |/ ___ \ |_| || |  | |       > ^ <
|_| |_/_/   \_\____|___| |_|      (_/ \_)~~

[ 1 WEEK ]  2 GARDEN    3 HISTORY    4 STATS    5 TROPHIES
==============================================================================
  THIS WEEK  Dec 28 - Jan 03, 2027

                     MON  TUE  WED  THU  FRI  SAT  SUN    WEEK      STREAK
                      28   29   30   31   01   02   03
> Read               [#]  [#]  [#]  <#>   .    .    .    [####---]  41d ***
  Gym                [#]  [#]  [#]  [#]   .    .    .    [####---]   9d **
  Meditate           [#]  [#]  [#]  [#]   .    .    .    [####---]  18d ***
  Study              [#]  [#]  [#]  [ ]   .    .    .    [###----]   4d *
  Drink water        [ ]  [#]  [ ]  [#]   .    .    .    [##-----]   1d *
  Floss              [ ]  [ ]  [ ]  [ ]   .    .    .    [-------]   -


                                                                          |>
                                                                          |
                                           o             _________________|___
                                          /|\   _________|
                                       ___/_\___|        |
                              _________|        |        |
                     _________|        |        |        |
            _________|        |        |        |        |
      ______|        |        |        |        |        |
                        2 more to reach the flag today
```

Keep a streak going and that habit's plant grows from sprout to bud, flower, blooms and finally a tree at 30 days. Miss a day and it wilts until you tick it again.

```
                  .--.                                               \ | /
               .-(    ).                                            -- O --
              (___.__)__)                                            / | \
       .@@@.          _ _         _ _   _ _
     .@@o@@@@.       (_*_)       (_*_) (_*_)
    @@@@@@@o@@@      (_|_)       (_|_) (_|_)         .
   '@@o@@@@@@'         |            \ _ /           (|)
     '@|||@'         \ | /         \ \|/ /        _  |  _          _   _
       |||            \|/           \_|_/          \_|_/         (_\ /_)
      /|||\            |              |              |              |
^~~"~^~~~,~~^~~"~^~~~,~~^~~"~^~~~,~~^~~"~^~~~,~~^~~"~^~~~,~~^~~"~^~~~,~~^~~"~^
     >Read<           Gym         Meditate         Study       Drink water
```

## Quick start

Needs Python 3.8+ and nothing else. (`git` is only used for syncing.)

```bash
git clone https://github.com/Kngq/Hagit.git
cd Hagit
python3 hagit.py --demo   # look around with made-up habits; nothing is saved
python3 hagit.py          # your own habits
```

The full-screen app runs on macOS, Linux and WSL, in a window at least 78x20. Colour is used when available; set `NO_COLOR=1` to turn it off.

### Mac app

To open Hagit from Spotlight, Launchpad or the Dock instead of typing a command:

```bash
./install_app.sh
```

This puts `Hagit.app` in your Applications folder. Opening it starts Hagit in its own terminal window. The app runs the code in this folder, so changes here show up right away; if you move the folder, run `install_app.sh` again. To uninstall, drag the app to the Trash. Your habits stay in this folder.

It uses whichever terminal your Mac opens scripts with, normally Terminal. To pick another, name it:

```bash
./install_app.sh Ghostty
```

## Views

| Key | View | What's there |
|---|---|---|
| `1` | Week | Tick boxes, streaks, and a climber who goes up a stair per habit |
| `2` | Garden | One plant per habit, under a sky that clears as you finish the day |
| `3` | History | Heatmap of the last 34 weeks, plus your best weekdays |
| `4` | Stats | 30-day rate, current and best streaks, ticks per week |
| `5` | Trophies | Eight cups to win |

There's also a cat. It wakes up when you start ticking things. Finish every habit for the day and you get fireworks.

## Color themes

Press `c` to try themes live, then `enter` to keep one. Or set it by name with `python3 hagit.py theme ocean`.

`classic` (your terminal's own colors), `forest`, `ocean`, `sunset`, `candy`, `matrix`, `paper` (for light backgrounds), `mono`

Your choice is saved in `~/.config/hagit/theme`, so each computer can have its own. To add a theme, add a line to `themes.py`.

## Keys

| Key | Action |
|---|---|
| arrows or `h` `j` `k` `l` | Move; going left past Monday opens the week before |
| `space` or `enter` | Tick or untick |
| `t` | Jump back to today |
| `a` / `r` / `d` | Add, rename, delete a habit |
| `s` / `p` | Push to / pull from GitHub |
| `c` | Pick a color theme |
| `:` | Type a command |
| `?` | Help |
| `q` | Quit |

## Commands

These work after `:` in the app, or straight from your shell:

```bash
python3 hagit.py done gym              # any unique start of the name works
python3 hagit.py done gym yesterday    # or a date: 2026-10-19
python3 hagit.py undo gym
python3 hagit.py add Read 20 pages
python3 hagit.py rename gym to lifting
python3 hagit.py remove lifting        # needs the full name
python3 hagit.py push
python3 hagit.py show garden           # shell only: print one view and exit
```

`complete`, `uncheck` and `sync` still work too.

## Syncing to GitHub

1. Create a repo on GitHub (private is fine).
2. Make sure `git` can already push from your machine, with an SSH key or a credential helper.
3. In the app, press `:` and type `connect https://github.com/<you>/<repo>.git`.

After that, `s` commits `habits.json` and this README and pushes them. Other files you have staged are left alone.

For the commits to count on your GitHub contribution graph, your git email must match a verified email on your account:

```bash
git config --global user.email "you@example.com"
```

## Your data

Habits live in `habits.json` next to the code: a `created` date per habit and the days it was done. To keep it elsewhere, use `--file path/to/habits.json`.

## Development

| File | Job |
|---|---|
| `hagit.py` | Keys, prompts, commands |
| `views.py` | Draws each screen |
| `art.py` | The ASCII art |
| `themes.py` | Color themes |
| `tracker.py` | Data, streaks, GitHub sync |
| `install_app.sh`, `macos/` | The Mac app |

```bash
python3 -m unittest
```

## Completion Log

Days when every habit got done:

- **2026-10-20** — 100% done. Every single habit checked off. 💪
