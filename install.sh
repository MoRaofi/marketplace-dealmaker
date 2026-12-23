#!/usr/bin/env bash
# One installer: seller skills + Atlas deal finder + hunting, playbook and learning skills.
# Safe to run again: it updates the skills and keeps your data.
set -euo pipefail
umask 077   # everything created here is readable by this user only

SELLER_SHA=a465016447334b1c57bfe35b04026bdddf182b49   # maverickmaltin/marketplace-skill (MIT)
ATLAS_SHA=b2d2893574f5be87cfbda95bd59141811e0c7a42    # ethanashi/atlas-oss (AGPL-3.0)

usage() { cat <<'U'
Usage: ./install.sh [--dir FOLDER] [--vault FOLDER] [--no-atlas] [--service]
  --dir FOLDER    where the agent lives            (default ~/marketplace)
  --vault FOLDER  folder for deals and lessons, e.g. ~/vault/Marketplace
                  (default ~/.claude/marketplace/vault)
  --no-atlas      skip the Atlas deal finder
  --service       keep Atlas running with a systemd user service
U
}
DIR="$HOME/marketplace" VAULT="" ATLAS=1 SERVICE=0
while [ $# -gt 0 ]; do case "$1" in
  --dir|--vault) [ $# -ge 2 ] || { usage >&2; exit 2; }
     if [ "$1" = --dir ]; then DIR="$2"; else VAULT="$2"; fi; shift 2;;
  --no-atlas) ATLAS=0; shift;;
  --service) SERVICE=1; shift;;
  -h|--help) usage; exit 0;;
  *) usage >&2; exit 2;;
esac; done
die() { echo "Error: $*" >&2; exit 1; }
[ "$(id -u)" -ne 0 ] || [ "${ALLOW_ROOT:-0}" = 1 ] || die "run this as a normal user, not root"
for c in git python3; do command -v "$c" >/dev/null || die "$c is missing (Ubuntu: sudo apt install $c)"; done
python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' || die "Python 3.9 or newer is needed"

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
[ -f "$SRC/skills/mp-hunt/SKILL.md" ] || die "run install.sh from a clone of this repository"
mkdir -p "$DIR"; DIR="$(cd "$DIR" && pwd)"
[ "$DIR" != "$SRC" ] || die "choose a --dir that is not this repository"
MARK="$DIR/.marketplace-dealmaker"
if [ -n "$(ls -A "$DIR")" ] && [ ! -f "$MARK" ] && [ ! -f "$DIR/.claude/skills/mp-hunt/SKILL.md" ]; then
  die "$DIR has other files in it; choose another --dir"
fi

T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
echo "[1/4] Skills"
# Git checks the content against the commit id, so a changed download is refused.
S="$T/seller"; git init -q "$S"
git -C "$S" fetch -q --depth 1 https://github.com/maverickmaltin/marketplace-skill "$SELLER_SHA"
git -C "$S" -c advice.detachedHead=false checkout -q "$SELLER_SHA"
[ -f "$S/skills/negotiator/market.py" ] || die "the seller skills download is incomplete"
K="$DIR/.claude/skills"; mkdir -p "$K"
for d in "$S"/skills/*/ "$SRC"/skills/*/; do n="$(basename "$d")"; rm -rf "${K:?}/$n"; cp -R "$d" "$K/$n"; done
cp "$S/LICENSE" "$K/SELLER-SKILLS-LICENSE"
if [ -f "$DIR/CLAUDE.md" ] && ! cmp -s "$SRC/project/CLAUDE.md" "$DIR/CLAUDE.md"; then cp "$DIR/CLAUDE.md" "$DIR/CLAUDE.md.bak"; fi
cp "$SRC/project/CLAUDE.md" "$DIR/CLAUDE.md"; touch "$MARK"

echo "[2/4] Lessons folder"
H="${MARKETPLACE_HOME:-$HOME/.claude/marketplace}"; mkdir -p "$H"
if [ -n "$VAULT" ]; then mkdir -p "$VAULT"; (cd "$VAULT" && pwd) > "$H/vault_path"; fi
if [ -s "$H/vault_path" ]; then VAULT="$(cat "$H/vault_path")"; else VAULT="$H/vault"; fi
mkdir -p "$VAULT"; chmod 700 "$H" "$VAULT"

echo "[3/4] Atlas"
if [ "$ATLAS" = 1 ]; then
  PY=""; for c in python3 python3.13 python3.12; do
    if command -v "$c" >/dev/null && "$c" -c 'import sys,ensurepip; sys.exit(sys.version_info < (3, 12))' 2>/dev/null; then PY="$c"; break; fi; done
  if [ -z "$PY" ]; then
    echo "  Skipped: Atlas needs Python 3.12+ with venv (Ubuntu 24.04: sudo apt install python3-venv). Run this again after."
    ATLAS=0
  else
    A="$DIR/atlas"
    [ -d "$A/.git" ] || git clone -q https://github.com/ethanashi/atlas-oss "$A"
    git -C "$A" cat-file -e "$ATLAS_SHA^{commit}" 2>/dev/null || git -C "$A" fetch -q origin "$ATLAS_SHA"
    git -C "$A" checkout -q "$ATLAS_SHA"
    [ -x "$A/.venv/bin/python" ] || "$PY" -m venv "$A/.venv"
    "$A/.venv/bin/python" -m pip install -q --disable-pip-version-check --require-hashes --only-binary=:all: -r "$SRC/atlas.lock"
    mkdir -p "$A/data"
    python3 - "$DIR" "$A" <<'P'
import json, pathlib, sys
f, a = pathlib.Path(sys.argv[1]) / ".mcp.json", sys.argv[2]
d = json.loads(f.read_text()) if f.exists() else {}
d.setdefault("mcpServers", {})["atlas"] = {
    "type": "stdio", "command": f"{a}/.venv/bin/python", "args": ["-m", "vinted_platform.mcp_server"],
    "env": {"PYTHONPATH": a, "VINTED_MODE": "selfhost", "VINTED_HOST": "127.0.0.1",
            "VINTED_DATA_DIR": f"{a}/data", "VINTED_DB_PATH": f"{a}/data/atlas_oss.db"}}
f.write_text(json.dumps(d, indent=2) + "\n")
P
    if [ "$SERVICE" = 1 ]; then
      U="$HOME/.config/systemd/user"; mkdir -p "$U"
      printf '[Unit]\nDescription=Atlas marketplace deal finder\n\n[Service]\nWorkingDirectory=%s\nExecStart=%s/.venv/bin/python -m vinted_platform.app\nEnvironment=VINTED_MODE=selfhost VINTED_HOST=127.0.0.1 VINTED_PORT=8780\nEnvironment="VINTED_DATA_DIR=%s/data" "VINTED_DB_PATH=%s/data/atlas_oss.db"\nEnvironment=ATLAS_FX_FETCH=0\nUMask=0077\nNoNewPrivileges=yes\nRestart=on-failure\nRestartSec=30\n\n[Install]\nWantedBy=default.target\n' "$A" "$A" "$A" "$A" > "$U/marketplace-atlas.service"
      if systemctl --user daemon-reload && systemctl --user enable --now marketplace-atlas.service; then
        echo "  Service on. To run it while logged out: loginctl enable-linger $USER"
      else echo "  Could not start the service here. Start Atlas yourself: $A/run.sh"; fi
    fi
  fi
else echo "  Skipped"; fi

echo "[4/4] Security settings and check"
if command -v bwrap >/dev/null && command -v socat >/dev/null && bwrap --ro-bind / / --unshare-net true 2>/dev/null; then BOX=sandbox
elif [ "$(uname)" = Darwin ]; then BOX=sandbox
else BOX=nosandbox; echo "  WARNING: no command sandbox. On Ubuntu run lockdown.sh first, then this again. See SECURITY.md."; fi
python3 "$SRC/project/settings.py" "$DIR" "$VAULT" "$BOX"
for g in sudo docker lxd admin wheel; do if id -nG | tr ' ' '\n' | grep -qx "$g"; then
  echo "  WARNING: this user is in the '$g' group. A separate user without admin rights is much safer. See SECURITY.md."; break; fi; done
python3 -I "$K/negotiator/market.py" --help >/dev/null
python3 -I "$K/mp-hunt/deal.py" list >/dev/null
python3 -I "$K/mp-learn/lessons.py" show >/dev/null
python3 -I "$K/mp-privacy/privacy.py" --help >/dev/null
[ "$ATLAS" = 0 ] || (cd "$DIR/atlas" && .venv/bin/python -c 'import vinted_platform.mcp_server')
cat <<M

Installed in $DIR   Lessons go to $VAULT
Next:
  1. On this computer's desktop, open Chrome, add "Claude in Chrome", and sign in to Claude and your marketplaces.
$([ "$ATLAS" = 1 ] && [ "$SERVICE" = 0 ] && echo "  2. Start Atlas and leave it running:  $DIR/atlas/run.sh" || echo "  2. (nothing to start)")
  3. In a terminal on that desktop:     cd $DIR && claude remote-control --chrome --name "Marketplace"
  4. On your phone, open that session and say: set up my marketplace rules
M
