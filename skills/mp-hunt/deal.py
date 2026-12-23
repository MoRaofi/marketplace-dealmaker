#!/usr/bin/env python3
"""Price limits, message checks and offer ladders.

Data: $MARKETPLACE_HOME/hunts.json (default ~/.claude/marketplace). No network, no dependencies.
"""
import argparse
import datetime
import json
import os
import pathlib
import re
import sys
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal, InvalidOperation

HOME = pathlib.Path(os.environ.get("MARKETPLACE_HOME") or pathlib.Path.home() / ".claude/marketplace")
DB = HOME / "hunts.json"

NUMBER_WORDS = re.compile(
    r"\b(?:ten|eleven|twelve|(?:thir|four|fif|six|seven|eigh|nine)teen|twenty|thirty|forty|fifty|sixty|seventy|"
    r"eighty|ninety|hundred|thousand|grand)\b", re.I)
AMOUNT = re.compile(
    r"\$\s*(\d[\d,]*(?:\.\d+)?)(\s*k\b)?"
    r"|\b(\d[\d,]*(?:\.\d+)?)(\s*k\b)?\s*(?:dollars|bucks|usd|cash)\b"
    r"|\b(?:do|take|pay|offer|give you|go to|accept|for|at)\s+(\d[\d,]*(?:\.\d+)?)(\s*k\b)?(?![\d:/%]|\s*(?:am|pm|"
    r"miles?|minutes?|mins?|hours?|days?|weeks?|inch|in\b|ft\b|gb|tb|years?|o'clock))", re.I)
INTEREST = re.compile(
    r"\b(?:another|other|different)\s+(?:buyers?|sellers?|offers?|persons?|people|listings?|ones?)\b"
    r"|\bsomeone else\b|\b(?:lots|tons|plenty) of interest\b", re.I)
PRIVATE = [
    (re.compile(r"(?<!\d)(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}(?!\d)"), "a phone number"),
    (re.compile(r"[\w.+-]+@[\w-]+\.\w{2,}"), "an email address"),
    (re.compile(r"https?://|www\.", re.I), "a link"),
    (re.compile(r"\b\d{1,6}\s+(?:[NSEW]\.?\s+)?(?:[A-Za-z0-9']+\s+){1,3}(?:st|street|ave|avenue|rd|road|blvd|boulevard|ln|"
                r"lane|dr|drive|ct|court|pl|place|terrace|cir|circle|pkwy|parkway|hwy)\b", re.I), "a street address"),
    (re.compile(r"\b(?:verification|security)\s+code\b", re.I), "a verification code"),
    (re.compile(r"\bmy (?:max(?:imum)?|limit|budget|lowest|floor|bottom line)\b", re.I), "your private limit"),
]


def money(s):
    try:
        v = Decimal(str(s).replace("$", "").replace(",", ""))
    except InvalidOperation:
        raise argparse.ArgumentTypeError(f"not a price: {s}")
    if not v.is_finite() or v < 0:
        raise argparse.ArgumentTypeError("price must be 0 or more")
    return v


def price(s):
    v = money(s)
    if v == 0:
        raise argparse.ArgumentTypeError("price must be above 0")
    return v


def load():
    return json.loads(DB.read_text(encoding="utf-8")) if DB.exists() else {}


def save(d):
    DB.parent.mkdir(parents=True, exist_ok=True)
    t = DB.with_suffix(".tmp")
    t.write_text(json.dumps(d, indent=1), encoding="utf-8")
    os.replace(t, DB)


def outside(item, value):
    lim = Decimal(item["limit"])
    return value < lim if item["side"] == "sell" else value > lim


def amounts(text):
    out = []
    for m in AMOUNT.finditer(text):
        for i in (1, 3, 5):
            if m.group(i):
                v = Decimal(m.group(i).replace(",", ""))
                out.append(v * 1000 if m.group(i + 1) else v)
    return out


def text_problems(text, item=None, interest_is_real=False):
    text = " ".join(text.split())
    if not text:
        return ["the message is empty"]
    probs = []
    if NUMBER_WORDS.search(text):
        probs.append("it spells out a number: write numbers as digits so the price can be checked")
    if INTEREST.search(text) and not interest_is_real:
        probs.append("it mentions other people, offers or listings: only say that when it is true "
                     "(then add --interest-is-real)")
    probs += [f"it contains {what}" for pat, what in PRIVATE if pat.search(text)]
    if item:
        if item["status"] != "open":
            probs.append("the item is closed")
        probs += [f"{v} is outside the limit" for v in amounts(text) if outside(item, v)]
    return probs


def ladder(item):
    """Ackerman-style steps toward the target (not the limit), with shrinking moves and an exact last number."""
    target = Decimal(item["target"])
    steps = [Decimal(x) for x in (("0.65", "0.85", "0.95") if item["side"] == "buy" else ("1.20", "1.10", "1.04"))]
    unit = Decimal(5) if target >= 60 else Decimal(1)
    out = [(target * s / unit).quantize(Decimal(1), ROUND_HALF_UP) * unit for s in steps] + [target]
    seen = []
    for v in out:
        if v > 0 and v not in seen and not outside(item, v):
            seen.append(v)
    return seen


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    a = s.add_parser("add", help="new item; limit = maximum (buy) or floor (sell)")
    a.add_argument("side", choices=["sell", "buy"])
    a.add_argument("id")
    a.add_argument("title")
    c = s.add_parser("check", help="exit 0 only if this price is inside the limit")
    c.add_argument("id")
    c.add_argument("price", type=price)
    c.add_argument("--extra", type=money, default=Decimal(0), help="buying: shipping, tax or fees on top")
    t = s.add_parser("text", help="check a whole message from standard input; exit 0 only if it may be sent")
    t.add_argument("id", nargs="?", help="item id; without it only the wording is checked")
    t.add_argument("--interest-is-real", action="store_true")
    y = s.add_parser("limit", help="change limits, ONLY on the user's word")
    y.add_argument("id")
    for q in (a, y):
        q.add_argument("--target", type=price, required=True)
        q.add_argument("--limit", type=price, required=True)
    g = s.add_parser("log", help="record a listing, offer or note")
    g.add_argument("id")
    g.add_argument("text")
    x = s.add_parser("close", help="finish an item")
    x.add_argument("id")
    x.add_argument("result", choices=["sold", "bought", "dropped"])
    x.add_argument("--price", type=price)
    e = s.add_parser("ebay-floor", help="lowest eBay price that still nets an amount after fees")
    e.add_argument("--net", type=price, required=True)
    e.add_argument("--ship", type=money, default=Decimal(0), help="shipping you pay")
    e.add_argument("--fee", type=money, default=Decimal("13.6"), help="fee percent; check your category")
    e.add_argument("--fixed", type=money, default=Decimal("0.40"), help="fee per order")
    s.add_parser("list", help="open items")
    for n, h in (("show", "one item"), ("ladder", "suggested offers, in order")):
        s.add_parser(n, help=h).add_argument("id")
    o = p.parse_args()
    d = load()

    def ordered(side):
        if (o.limit > o.target) if side == "sell" else (o.limit < o.target):
            sys.exit("limit is on the wrong side of target (sell: floor <= target; buy: maximum >= target)")

    if o.cmd == "ebay-floor":
        if o.fee >= 100:
            sys.exit("fee must be under 100 percent")
        v = (o.net + o.ship + o.fixed) / (1 - o.fee / 100)
        print(v.quantize(Decimal("0.01"), ROUND_CEILING))
        return
    if o.cmd == "list":
        for k, v in d.items():
            if v["status"] == "open":
                print(k, v["side"], v["title"], f"target {v['target']}", sep=" | ")
        return
    if o.cmd == "add":
        if o.id in d:
            sys.exit("id already used")
        ordered(o.side)
        d[o.id] = dict(side=o.side, title=o.title, target=str(o.target), limit=str(o.limit), status="open", log=[])
        save(d)
        print("added")
        return
    if getattr(o, "id", None) and o.id not in d:
        sys.exit("no such item")
    i = d.get(o.id)
    if o.cmd == "text":
        probs = text_problems(sys.stdin.read(), i, o.interest_is_real)
        if probs:
            sys.exit("BLOCKED:\n- " + "\n- ".join(probs))
        print("OK to send")
        return
    if o.cmd == "show":
        print(json.dumps(i, indent=1))
        return
    if o.cmd == "ladder":
        print("  ".join(f"${v}" for v in ladder(i)))
        return
    if o.cmd == "check":
        if i["status"] != "open":
            sys.exit("BLOCKED: item is closed")
        total = o.price + o.extra if i["side"] == "buy" else o.price - o.extra
        if outside(i, total):
            sys.exit("BLOCKED: outside the limit")
        print("OK")
        return
    if o.cmd == "limit":
        ordered(i["side"])
        i.update(target=str(o.target), limit=str(o.limit))
        note = f"limits now {o.target}/{o.limit}"
    elif o.cmd == "close":
        i["status"] = o.result
        note = f"{o.result} {o.price or ''}".strip()
    else:
        note = o.text
    i["log"].append([datetime.datetime.now().isoformat(timespec="seconds"), note])
    save(d)
    print("saved")


if __name__ == "__main__":
    main()
