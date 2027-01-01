#!/bin/bash
# Runs inside the terminal window that Hagit.app opens.
here="$(cd "$(dirname "$0")" && pwd)"
project="$(cat "$here/project")"
python="$(cat "$here/python")"
[ -x "$python" ] || python=python3

# Some terminals close the window as soon as we exit, so hold errors on screen.
fail() {
    read -r -p "Press return to close. "
    exit 1
}

printf '\033[8;40;88t\033]0;Hagit\007'  # 88x40 window, titled Hagit
clear
if [ ! -f "$project/hagit.py" ]; then
    echo "Hagit's folder has moved. It used to be here:"
    echo "  $project"
    echo "Run install_app.sh again from its new place."
    fail
fi
"$python" "$project/hagit.py" || fail

# Apple's Terminal keeps the window after quitting, so close it. The helper needs its own session so that
# Terminal doesn't count it as still running in the window.
[ "$TERM_PROGRAM" = Apple_Terminal ] || exit 0
"$python" - "$(tty)" <<'PY'
import subprocess, sys
script = '''on run argv
  delay 0.5
  tell application "Terminal"
    repeat with w in windows
      if (count of tabs of w) is 1 and tty of tab 1 of w is (item 1 of argv) then
        close w
        exit repeat
      end if
    end repeat
  end tell
end run'''
subprocess.Popen(["osascript", "-e", script, sys.argv[1]], start_new_session=True,
                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
PY
