#!/usr/bin/env bash
# For a server without a monitor: gives this user a private virtual desktop with Chrome, reachable over an SSH tunnel.
# Usage: ./desktop.sh [display number]   (default 20, VNC port 5900 + number, localhost only)
set -euo pipefail
N="${1:-20}"
die() { echo "Error: $*" >&2; exit 1; }
[[ "$N" =~ ^[1-9][0-9]?$ ]] || die "the display number must be 1 to 99"
[ "$(id -u)" -ne 0 ] || [ "${ALLOW_ROOT:-0}" = 1 ] || die "run this as the marketplace user, not root"
for c in Xvfb openbox x11vnc xauth mcookie; do command -v "$c" >/dev/null || die "$c is missing (Ubuntu: sudo apt install xvfb openbox x11vnc xauth)"; done
CHROME="$(command -v google-chrome || command -v google-chrome-stable || command -v chromium || true)"
[ -n "$CHROME" ] || die "Chrome is missing"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
U="$HOME/.config/systemd/user" C="$HOME/.config/marketplace-desktop" PORT=$((5900 + N))
if [ ! -f "$U/marketplace-x.service" ] && [ -e "/tmp/.X11-unix/X$N" ]; then die "display :$N is in use; choose another number"; fi
umask 077; mkdir -p "$U" "$C"
[ -s "$C/xauth" ] || xauth -q -f "$C/xauth" add ":$N" . "$(mcookie)" 2>/dev/null
[ -s "$C/xauth" ] || die "could not create the display key"
if [ ! -s "$C/vncpass" ]; then echo "Choose a VNC password (only the first 8 characters count):"; x11vnc -storepasswd "$C/vncpass"; fi
[ -s "$C/vncpass" ] || die "no VNC password was saved"

unit() { # name, description, needs, command
  { printf '[Unit]\nDescription=%s\n' "$2"; [ -z "$3" ] || printf 'Requires=%s\nAfter=%s\n' "$3" "$3"
    printf '\n[Service]\nEnvironment=DISPLAY=:%s XAUTHORITY=%%h/.config/marketplace-desktop/xauth\n' "$N"
    printf 'ExecStart=%s\nRestart=on-failure\nRestartSec=3\n\n[Install]\nWantedBy=default.target\n' "$4"; } > "$U/marketplace-$1.service"; }
unit x "Marketplace virtual screen" "" "$(command -v Xvfb) :$N -screen 0 1600x900x24 -nolisten tcp -auth %h/.config/marketplace-desktop/xauth"
unit wm "Marketplace window manager" marketplace-x.service "$(command -v openbox)"
unit vnc "Marketplace VNC, localhost only" marketplace-x.service "$(command -v x11vnc) -display :$N -localhost -rfbport $PORT -rfbauth %h/.config/marketplace-desktop/vncpass -forever -shared -noxdamage"
unit chrome "Marketplace Chrome" marketplace-wm.service "$CHROME --no-first-run --no-default-browser-check --start-maximized"
[ "${UNITS_ONLY:-0}" = 0 ] || exit 0
systemctl --user daemon-reload || die "no user services here. As an admin run: sudo loginctl enable-linger $(id -un), then try again"
systemctl --user enable marketplace-x marketplace-wm marketplace-vnc marketplace-chrome
systemctl --user restart marketplace-x; sleep 1
systemctl --user restart marketplace-wm marketplace-vnc marketplace-chrome; sleep 2
systemctl --user --no-pager is-active marketplace-x marketplace-wm marketplace-vnc marketplace-chrome || die "something did not start: journalctl --user -u 'marketplace-*'"
echo "Desktop is on. From your own computer: ssh -N -L $PORT:localhost:$PORT <admin>@<this server>   then open vnc://localhost:$PORT"
