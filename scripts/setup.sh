#!/bin/bash
# Prepare one browser on a macOS runner. Usage: setup.sh stable|stable-update|tp
#   stable         the Safari that the runner image ships
#   stable-update  the newest Safari that Apple's software update offers for this macOS
#   tp             the newest Safari Technology Preview for this macOS
set -euo pipefail
mode="$1"
if [ "$mode" = stable-update ]; then
  softwareupdate -l 2>&1 | tee /tmp/su.txt || true
  label="$(sed -n 's/^\* Label: \(Safari.*\)$/\1/p' /tmp/su.txt | sort -V | tail -1)"
  if [ -n "$label" ]; then sudo softwareupdate -i "$label" --agree-to-license; else echo "::warning::no Safari update offered; using the image's Safari"; fi
fi
if [ "$mode" = tp ]; then
  url="$(python3 scripts/tp_url.py)"
  echo "Downloading $url"
  curl -fsSL --retry 3 -o /tmp/stp.dmg "$url"
  mnt="$(mktemp -d)"
  hdiutil attach -readonly -nobrowse -mountpoint "$mnt" /tmp/stp.dmg >/dev/null
  pkg="$(find "$mnt" -maxdepth 1 -name '*.pkg' | head -1)"
  spctl -a -vv -t install "$pkg" || true
  sudo installer -pkg "$pkg" -target LocalSystem
  hdiutil detach "$mnt" >/dev/null || true
  sudo "/Applications/Safari Technology Preview.app/Contents/MacOS/safaridriver" --enable
  # The runner image does the same for stable Safari.
  mkdir -p "$HOME/Library/WebDriver"
  /usr/libexec/PlistBuddy -c 'add AllowRemoteAutomation bool true' "$HOME/Library/WebDriver/com.apple.SafariTechnologyPreview.plist" || true
else
  sudo safaridriver --enable
fi
# A certificate for https://localhost, so pages run in a real secure context like on the public web.
mkdir -p /tmp/cert && cd /tmp/cert
openssl req -x509 -newkey rsa:2048 -nodes -days 30 -keyout key.pem -out cert.pem -subj "/CN=localhost" \
  -addext "subjectAltName=DNS:localhost" -addext "extendedKeyUsage=serverAuth" -addext "basicConstraints=critical,CA:TRUE" 2>/dev/null
sudo security authorizationdb write com.apple.trust-settings.admin allow || true
sudo security add-trusted-cert -d -r trustRoot -k /Library/Keychains/System.keychain cert.pem
cd "$OLDPWD" && swiftc -O scripts/pointer.swift -o /tmp/pointer   # slow the first time, so not during a check
