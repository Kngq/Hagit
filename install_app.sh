#!/bin/bash
# Installs Hagit.app, which opens Hagit in a Terminal window.
#   ./install_app.sh            into /Applications
#   ./install_app.sh <folder>   somewhere else
# The app runs the code in this folder, so updates here need no reinstall.
set -euo pipefail

[ "$(uname)" = Darwin ] || { echo "This is for macOS only."; exit 1; }
project="$(cd "$(dirname "$0")" && pwd)"
app="${1:-/Applications}/Hagit.app"
id=com.github.kngq.hagit

python="$(python3 -c 'import sys; assert sys.version_info >= (3, 8); print(sys.executable)')" \
    || { echo "Hagit needs Python 3.8 or newer."; exit 1; }

if [ -e "$app" ]; then
    found="$(/usr/libexec/PlistBuddy -c 'Print CFBundleIdentifier' "$app/Contents/Info.plist" 2>/dev/null || true)"
    [ "$found" = "$id" ] || { echo "$app is a different app; not replacing it."; exit 1; }
    rm -r "$app"
fi

mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp "$project/macos/Hagit.icns" "$project/macos/Hagit.command" "$app/Contents/Resources/"
echo "$project" > "$app/Contents/Resources/project"
echo "$python" > "$app/Contents/Resources/python"

cat > "$app/Contents/MacOS/Hagit" <<'SH'
#!/bin/bash
exec open -a Terminal "$(dirname "$0")/../Resources/Hagit.command"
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
echo "Installed $app"
