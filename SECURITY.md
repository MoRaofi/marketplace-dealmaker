# Security and privacy

This agent reads messages from strangers while signed in to your accounts. Assume someone will try to trick it. No setup makes that risk zero, so the design limits what a tricked agent could reach.

## Report a problem
Use **Security > Report a vulnerability** on this repository. Please don't open a public issue, and don't include real chats or personal details.

## Locked-down setup (recommended)
For an Ubuntu server or spare computer. An admin runs:

```bash
git clone https://github.com/MoRaofi/marketplace-dealmaker && sudo ./marketplace-dealmaker/lockdown.sh
```

It creates the user `market`, then you install as that user. Undo the firewall with `sudo ./lockdown.sh --undo`.

## What protects you
| Risk | Protection | Enforced by |
|---|---|---|
| The bot reaches your other files or admin rights | Separate user, no sudo, docker or lxd | Linux |
| The bot reaches other devices, a VPN or other programs on the machine | Outgoing firewall for that user | Linux |
| Commands leak data or change files | Command sandbox: no internet, few writable folders | Claude Code |
| It reads passwords, keys or the browser profile | Blocked paths | Claude Code |
| It rewrites its own rules | Skills, settings and instructions are read-only to it | Claude Code |
| A buyer talks it past your price | Limit changes ask you; messages are checked | Approval prompt, script |
| Autopilot is turned on by a trick | Rule changes ask you | Approval prompt |
| Photos reveal your home | Hidden data removed before upload | Script, called by the agent |
| Someone opens the bot's screen | Password, own display key, localhost only, SSH tunnel | Linux |
| Tampered downloads | Fixed commit ids; Atlas packages checked by hash | Git, pip |
| Old chats pile up | Transcripts kept 14 days; `/mp-privacy` deletes the rest on request | Claude Code, you |

## What is not protected
- **The signed-in browser.** Claude in Chrome acts outside the command sandbox. A tricked agent could misuse the marketplace accounts it is signed in to. Approve sites one at a time and never choose "allow all" for a site you don't need.
- **Atlas** and other local tool servers also run outside the command sandbox, as the bot's user. Atlas's page has no login, so other users of the same computer can open it.
- **Message checks and most conduct rules** are followed by the agent, not forced by the system.
- **Claude, the marketplaces and your notification services** process the messages and photos you send through them.
- The firewall allows temporary local ports (32768 to 60999), which sign-in and the sandbox need.

## Your part
- Sign the bot's Chrome in to **marketplaces and Claude only**. No email, bank, work, password manager or Chrome sync. Don't save cards or passwords.
- Use strong, different passwords and two-step sign-in on Claude, the marketplaces and GitHub. Whoever has your Claude account can control the bot.
- Never paste passwords, codes, card numbers, customer or health information into the bot's chat.
- Keep autopilot off until you trust it. Use a public pickup spot. Send your address yourself, late, and only when needed.
- Don't put lessons in a vault that syncs private notes to this computer.
- Update with `git pull`, look at what changed, then run `./install.sh`.
- **Stop everything:** `systemctl --user stop 'marketplace-*'`, close Remote Control, then sign out other devices in each marketplace's security settings.
