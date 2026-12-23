# Marketplace Dealmaker

A Claude Code agent that sells your stuff, hunts for things you want, and negotiates both, from your phone. It gets better with every deal.

- **Sell:** send photos. It writes the listing, prices it from real sales, prepares it for Facebook, eBay, OfferUp and Craigslist, and negotiates with your Facebook buyers.
- **Buy:** say what you want and your maximum. It finds deals, asks the right questions and negotiates down.
- **Learn:** every deal is recorded. A lesson is adopted only after at least 3 deals tested it and 70% agreed; bad ones are retired.
- **Negotiate well:** a playbook drawn from *Never Split the Difference*, *Getting to Yes*, *Influence*, *Negotiation Genius*, *Getting Past No*, *Bargaining for Advantage*, *The Art of Negotiation*, *You Can Negotiate Anything* and others.

## Status
New. The scripts are tested; negotiating on live sites has not been proven yet. Start with something cheap and keep autopilot off.

## Install (Linux or macOS)
You need a paid Claude plan, [Claude Code](https://code.claude.com/docs), Git, Python 3.9+ (3.12+ with venv for Atlas) and Chrome on a computer with a desktop.

On an Ubuntu server, start with the [locked-down setup](SECURITY.md#locked-down-setup-recommended). Otherwise:

```bash
git clone https://github.com/MoRaofi/marketplace-dealmaker
cd marketplace-dealmaker
./install.sh --vault ~/my-vault/Marketplace
```

On a server without a monitor, run `./desktop.sh` too: it gives the bot's user a private virtual screen for Chrome over an SSH tunnel. A separate user without admin rights is a good idea.

`./install.sh --help` shows the options. To update: `git pull && ./install.sh`. Your data is kept.

## What needs your yes
Every new listing, the first message to each seller, every purchase, and anything about money, phone numbers or addresses. eBay offers and bids are prepared for you to send. Your price limits are private and checked by a script before a message goes out. The checks catch common mistakes, not everything: read the messages at first.

## Please know
- **Site rules.** Marketplaces commonly restrict automation, and accounts can be limited or banned. Read each site's terms and decide for yourself. This project does not bypass CAPTCHAs, blocks or limits. Atlas, a separate project, makes requests that look like a normal browser's; use `--no-atlas` if you don't want that.
- **Security.** Read [SECURITY.md](SECURITY.md): it says what is protected and what is not.
- **Privacy.** Rules, deals and lessons stay on your computer, in `~/.claude/marketplace` and your vault folder. Chats and photos are processed by Claude.
- **Honesty.** No invented buyers, offers or deadlines.
- Not affiliated with any marketplace, author or publisher named here.

## What's inside
| Part | From | License |
|---|---|---|
| 13 seller skills, including `/negotiator` | [maverickmaltin/marketplace-skill](https://github.com/maverickmaltin/marketplace-skill), downloaded at a fixed version | MIT |
| Atlas deal finder | [ethanashi/atlas-oss](https://github.com/ethanashi/atlas-oss), downloaded at a fixed version | AGPL-3.0 |
| `/mp-hunt`, `/mp-playbook`, `/mp-learn`, `/mp-privacy`, installer, lockdown and desktop scripts | this repository | MIT |

Contributions are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md).
