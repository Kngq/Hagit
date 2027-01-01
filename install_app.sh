#!/bin/bash
# Installs Hagit.app, which opens Hagit in a terminal window.
#   ./install_app.sh            use the terminal your Mac opens scripts with
#   ./install_app.sh Ghostty    use a particular terminal app
# Reinstalling keeps the terminal you picked. HAGIT_APP_DIR overrides where
# the app goes (normally /Applications).
# The app runs the code in this folder, so updates here need no reinstall.
set -euo pipefail

[ "$(uname)" = Darwin ] || { echo "This is for macOS only."; exit 1; }
project="$(cd "$(dirname "$0")" && pwd)"
app="${HAGIT_APP_DIR:-/Applications}/Hagit.app"
id=com.github.kngq.hagit

python="$(python3 -c 'import sys; assert sys.version_info >= (3, 8); print(sys.executable)')" \
    || { echo "Hagit needs Python 3.8 or newer."; exit 1; }

terminal="${1:-}"
if [ -n "$terminal" ] && ! open -Ra "$terminal" 2>/dev/null; then
    echo "Can't find an app called '$terminal'."
    exit 1
fi

if [ -e "$app" ]; then
    found="$(/usr/libexec/PlistBuddy -c 'Print CFBundleIdentifier' "$app/Contents/Info.plist" 2>/dev/null || true)"
    [ "$found" = "$id" ] || { echo "$app is a different app; not replacing it."; exit 1; }
    [ -n "$terminal" ] || terminal="$(cat "$app/Contents/Resources/terminal" 2>/dev/null || true)"
    rm -r "$app"
fi

mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp "$project/macos/Hagit.icns" "$project/macos/Hagit.command" "$app/Contents/Resources/"
echo "$project" > "$app/Contents/Resources/project"
echo "$python" > "$app/Contents/Resources/python"
echo "$terminal" > "$app/Contents/Resources/terminal"

cat > "$app/Contents/MacOS/Hagit" <<'SH'
#!/bin/bash
resources="$(cd "$(dirname "$0")/../Resources" && pwd)"
terminal="$(cat "$resources/terminal")"
case "$terminal" in
    "") ;;
    [Gg]hostty)
        # Ghostty asks for permission each time it's handed a script file, so
        # start a separate copy of it that runs Hagit and quits along with it.
        open -na Ghostty --args --title=Hagit --window-width=88 --window-height=40 \
            --window-save-state=never --quit-after-last-window-closed=true \
            -e "$resources/Hagit.command" && exit ;;
    *)  open -a "$terminal" "$resources/Hagit.command" && exit ;;
esac
# No choice made, or that terminal is gone: let macOS pick.
exec open "$resources/Hagit.command"
SH
chmod +x "$app/Contents/MacOS/Hagit" "$app/Contents/Resources/Hagit.command"

cat > "$app/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleIdentifier</key><string>$id</string>
    <key>CFBundleName</key><string>Hagit</string>
    <key>CFBundleExecutable</key><string>Hagit</string>
    <key>CFBundleIconFile</key><string>Hagit</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleShortVersionString</key><string>1.0</string>
    <key>LSUIElement</key><true/>
</dict>
</plist>
PLIST
echo "Installed $app (opens in ${terminal:-your default terminal})"
