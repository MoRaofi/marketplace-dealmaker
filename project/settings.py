#!/usr/bin/env python3
"""Writes the bot folder's Claude Code settings. Usage: settings.py PROJECT_DIR VAULT_DIR sandbox|nosandbox"""
import json
import pathlib
import sys

proj, vault, box = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3] == "sandbox"
f = proj / ".claude/settings.json"
skills = f"{proj}/.claude/skills"
secret = ["~/.ssh", "~/.gnupg", "~/.config", "~/.aws", "~/.netrc", "~/.git-credentials", "~/.claude/.credentials.json",
          "~/.claude.json", "~/.mozilla", "~/snap"]
safe = {"mp-hunt/deal.py": ["check", "text", "ladder", "show", "list", "ebay-floor", "log"],
        "mp-learn/lessons.py": ["show", "stats", "record", "evidence", "add"],
        "mp-privacy/privacy.py": ["photo"],
        "negotiator/market.py": ["status", "items", "plan", "check", "sent", "deals", "report", "slots", "sales"]}
allow = [f"Bash(python3 -I {q}{s}/{t}{q} {c}{end})" for t, cs in safe.items() for c in cs
         for s in (skills, ".claude/skills") for q in ("", '"') for end in ("", " *")]
s = {
    "cleanupPeriodDays": 14,
    "permissions": {
        "defaultMode": "default",
        "disableBypassPermissionsMode": "disable",
        "disableAutoMode": "disable",
        "allow": allow,
        # Price limits, seller rules (autopilot too) and deletions always ask the user.
        "ask": ["Bash(*deal.py*limit *)", "Bash(*market.py* rule *)", "Bash(*market.py* item *)", "Bash(*privacy.py* purge *)"],
        "deny": [r for p in secret for r in ((f"Read({p})", f"Read({p}/**)"))]
        + ["Read(/atlas/.env)", "Edit(/.claude/**)", "Edit(/CLAUDE.md)", "Edit(/.mcp.json)", "Edit(/atlas/**)",
           "Edit(~/.claude/settings.json)", "Edit(~/.bashrc)", "Edit(~/.profile)"]
        + [f"Bash({c} *)" for c in ("sudo", "su", "ssh", "scp", "sftp", "rsync", "nc", "ncat", "socat", "curl", "wget",
                                    "git push", "crontab", "at", "docker", "systemctl", "claude")]
        + ["mcp__atlas__vinted_ai_settings"],
    },
}
if box:
    s["sandbox"] = {
        "enabled": True, "failIfUnavailable": True, "allowUnsandboxedCommands": False, "autoAllowBashIfSandboxed": False,
        "filesystem": {
            "allowWrite": ["~/.claude/marketplace", vault],
            "denyWrite": [f"{proj}/.claude", f"{proj}/CLAUDE.md", f"{proj}/.mcp.json", f"{proj}/atlas"],
            "denyRead": secret},
        "network": {"allowedDomains": [], "strictAllowlist": True}}
f.parent.mkdir(parents=True, exist_ok=True)
f.write_text(json.dumps(s, indent=2) + "\n", encoding="utf-8")
