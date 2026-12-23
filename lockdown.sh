#!/usr/bin/env bash
# Ubuntu/Debian, run by an admin: makes a user without admin rights for the bot and walls it off.
#   - no sudo/docker/lxd or other extra groups, private home folder
#   - cannot connect to your local network, VPN addresses or other programs on this machine
#   - allows Claude Code's command sandbox to work
# Usage: sudo ./lockdown.sh [user]      (default: market)     Undo the firewall: sudo ./lockdown.sh --undo [user]
set -euo pipefail
die() { echo "Error: $*" >&2; exit 1; }
[ "$(id -u)" = 0 ] || die "run with sudo"
UNDO=0; if [ "${1:-}" = --undo ]; then UNDO=1; shift; fi
BOT="${1:-market}"; [[ "$BOT" =~ ^[a-z][a-z0-9_-]{0,30}$ ]] || die "bad user name"
[ "$BOT" != "${SUDO_USER:-root}" ] || die "choose a separate user, not your own"
F=/etc/marketplace-bot.nft; S=/etc/systemd/system/marketplace-bot-firewall.service
if [ "$UNDO" = 1 ]; then
  systemctl disable --now marketplace-bot-firewall.service 2>/dev/null || true
  nft delete table inet marketplace_bot 2>/dev/null || true
  rm -f "$F" "$S"; systemctl daemon-reload; echo "Firewall rules removed. The user $BOT was kept."; exit 0
fi
if [ "${SKIP_APT:-0}" = 0 ]; then
  apt-get install -y nftables bubblewrap socat xvfb openbox x11vnc xauth tmux python3-venv git curl
fi
if id "$BOT" >/dev/null 2>&1; then
  [ "$(id -u "$BOT")" -ge 1000 ] || die "$BOT is a system user"
  X="$(id -nG "$BOT" | tr ' ' '\n' | grep -vxE "$BOT|users" | tr '\n' ' ' || true)"
  [ -z "$X" ] || die "$BOT already exists and is in these groups: $X- choose a new user name"
else adduser --disabled-password --gecos "" "$BOT" >/dev/null; fi
H="$(getent passwd "$BOT" | cut -d: -f6)"; chmod 700 "$H"
for d in /home/*/; do
  [ "$(readlink -f "$d")" = "$(readlink -f "$H")" ] || ! runuser -u "$BOT" -- test -r "$d" || echo "WARNING: $BOT can read $d  Fix: sudo chmod 750 $d"
done

# Only new outgoing connections of this one user are filtered. Local ports: DNS, its own VNC and Atlas, and temporary ports.
cat > "$F" <<R
table inet marketplace_bot
delete table inet marketplace_bot
table inet marketplace_bot {
  chain output {
    type filter hook output priority filter; policy accept;
    meta skuid != $(id -u "$BOT") accept
    ct state established,related accept
    oifname "lo" meta l4proto { tcp, udp } th dport { 53, 5920, 8780, 32768-60999 } accept
    oifname "lo" reject
    ip daddr { 0.0.0.0/8, 10.0.0.0/8, 100.64.0.0/10, 127.0.0.0/8, 169.254.0.0/16, 172.16.0.0/12, 192.168.0.0/16, 224.0.0.0/4 } reject
    ip6 daddr { ::1/128, fc00::/7, fe80::/10, ff00::/8 } reject
  }
}
R
nft -c -f "$F"
cat > "$S" <<R
[Unit]
Description=Keep the marketplace bot off the local network
After=nftables.service ufw.service firewalld.service
Before=user@$(id -u "$BOT").service

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=$(command -v nft) -f $F
ExecStop=$(command -v nft) delete table inet marketplace_bot

[Install]
WantedBy=multi-user.target
R
if [ "$(sysctl -n kernel.apparmor_restrict_unprivileged_userns 2>/dev/null || echo 0)" = 1 ] && [ ! -e /etc/apparmor.d/bwrap ] \
   && ! grep -rqs '/usr/bin/bwrap' /etc/apparmor.d; then
  printf 'abi <abi/4.0>,\ninclude <tunables/global>\nprofile bwrap /usr/bin/bwrap flags=(unconfined) {\n  userns,\n  include if exists <local/bwrap>\n}\n' > /etc/apparmor.d/bwrap
  systemctl reload apparmor
fi
[ "${FILES_ONLY:-0}" = 0 ] || exit 0
systemctl daemon-reload; systemctl enable marketplace-bot-firewall.service; systemctl restart marketplace-bot-firewall.service
loginctl enable-linger "$BOT"
runuser -u "$BOT" -- curl -fsS -o /dev/null --max-time 15 https://github.com || die "$BOT has no internet access with the new rules; undo with: sudo $0 --undo $BOT"
G="$(ip -4 route show default | awk '{print $3; exit}')"
if [ -n "$G" ] && runuser -u "$BOT" -- ping -c1 -W2 "$G" >/dev/null 2>&1; then die "the local network is still reachable; the rules are not working"; fi
runuser -u "$BOT" -- bwrap --ro-bind / / --unshare-net true || echo "WARNING: the command sandbox does not work yet; see SECURITY.md"
echo "Done. $BOT can use the internet but not your local network. Next: sudo -iu $BOT"
