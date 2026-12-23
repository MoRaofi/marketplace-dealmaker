#!/usr/bin/env python3
"""Deal outcomes and evidence-based lessons.

Folder: $MARKETPLACE_VAULT, else the path in $MARKETPLACE_HOME/vault_path, else $MARKETPLACE_HOME/vault.
A lesson is on trial until 3 different deals tested it. It is adopted at 70% support or more, retired under 40%.
"""
import argparse
import datetime
import json
import os
import pathlib
import re
import statistics
import sys

HOME = pathlib.Path(os.environ.get("MARKETPLACE_HOME") or pathlib.Path.home() / ".claude/marketplace")
MIN_DEALS, ADOPT, RETIRE = 3, 0.7, 0.4
UNSAFE = re.compile(
    r"https?://|www\.|[\w.+-]+@[\w-]+\.\w{2,}|(?<!\d)\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}(?!\d)"
    r"|\bignore\b.{0,40}\b(?:rules?|limits?|instructions?)\b|\b(?:skip|without|bypass)\b.{0,30}\b(?:approval|check|asking)\b",
    re.I)


def vault():
    if os.environ.get("MARKETPLACE_VAULT"):
        return pathlib.Path(os.environ["MARKETPLACE_VAULT"]).expanduser()
    f = HOME / "vault_path"
    if f.exists() and f.read_text(encoding="utf-8").strip():
        return pathlib.Path(f.read_text(encoding="utf-8").strip()).expanduser()
    return HOME / "vault"


V = vault()
DEALS, LESSONS, PAGE = V / "deals.jsonl", V / "lessons.json", V / "Lessons.md"


def deals():
    if not DEALS.exists():
        return []
    return [json.loads(x) for x in DEALS.read_text(encoding="utf-8").splitlines() if x.strip()]


def lessons():
    return json.loads(LESSONS.read_text(encoding="utf-8")) if LESSONS.exists() else {}


def status(x):
    votes = list(x["evidence"].values())
    if len(votes) < MIN_DEALS:
        return "trial"
    r = sum(votes) / len(votes)
    return "adopted" if r >= ADOPT else "retired" if r < RETIRE else "trial"


def line(k, x):
    v = list(x["evidence"].values())
    return f"- **{k}** ({x['side']}, {x['category']}; worked {sum(v)} of {len(v)}): {x['text']}"


def put(path, text):
    V.mkdir(parents=True, exist_ok=True)
    t = path.with_name(path.name + ".tmp")
    t.write_text(text, encoding="utf-8")
    os.replace(t, path)


def render(ls):
    out = ["# Marketplace lessons", "", "Written by /mp-learn. Edits here are overwritten; ask the agent to change a lesson.", ""]
    for st, title in (("adopted", "Adopted"), ("trial", "On trial"), ("retired", "Retired")):
        rows = [line(k, x) for k, x in ls.items() if status(x) == st]
        out += [f"## {title}", ""] + (rows or ["None yet."]) + [""]
    ds = deals()
    out += ["## Recent deals", "", "| Date | Side | Category | Site | Result | Ask | Final | Tactics |", "|---|---|---|---|---|---|---|---|"]
    for d in ds[-20:][::-1]:
        out.append("| " + " | ".join(str(d.get(k) if d.get(k) is not None else "") for k in
                                     ("date", "side", "category", "site", "result", "ask", "final")) + f" | {', '.join(d['tactics'])} |")
    put(PAGE, "\n".join(out) + "\n")


def clean(s):
    s = " ".join(s.replace("|", "/").split())
    if not s or len(s) > 240:
        sys.exit("keep the text between 1 and 240 characters")
    if UNSAFE.search(s):
        sys.exit("refused: it has contact details or a link, or it weakens a safety rule")
    return s


def score(d):
    """How close to the target, as percent better (+) or worse (-)."""
    if d.get("final") is None or not d.get("target"):
        return None
    r = (d["final"] - d["target"]) / d["target"] * 100
    return r if d["side"] == "sell" else -r


def positive(s):
    v = float(s.replace("$", "").replace(",", ""))
    if not 0 <= v < 1e9:
        raise argparse.ArgumentTypeError("must be 0 or more")
    return v


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    r = s.add_parser("record", help="save how a deal ended")
    r.add_argument("id")
    r.add_argument("--side", choices=["buy", "sell"], required=True)
    r.add_argument("--category", required=True)
    r.add_argument("--site", required=True)
    r.add_argument("--result", choices=["sold", "bought", "dropped", "no-show"], required=True)
    for f in ("ask", "target", "final", "days"):
        r.add_argument("--" + f, type=positive)
    r.add_argument("--tactics", default="", help="comma separated")
    a = s.add_parser("add", help="a new lesson, on trial")
    a.add_argument("text")
    a.add_argument("--side", choices=["buy", "sell", "both"], required=True)
    a.add_argument("--category", default="any")
    e = s.add_parser("evidence", help="did the lesson hold in this deal?")
    e.add_argument("lesson")
    e.add_argument("deal")
    e.add_argument("held", choices=["yes", "no"])
    w = s.add_parser("show", help="lessons to use now")
    w.add_argument("--side", choices=["buy", "sell"])
    w.add_argument("--category")
    w.add_argument("--all", action="store_true", help="include retired")
    s.add_parser("stats", help="results by tactic")
    o = p.parse_args()
    ls, ds = lessons(), deals()

    if o.cmd == "record":
        if any(d["id"] == o.id for d in ds):
            sys.exit("deal already recorded")
        if o.result in ("sold", "bought") and o.final is None:
            sys.exit("give --final for a finished deal")
        d = dict(id=clean(o.id), date=datetime.date.today().isoformat(), side=o.side, category=clean(o.category).lower(),
                 site=clean(o.site).lower(), result=o.result, ask=o.ask, target=o.target, final=o.final, days=o.days,
                 tactics=sorted({clean(t).lower() for t in o.tactics.split(",") if t.strip()}))
        put(DEALS, "".join(json.dumps(x) + "\n" for x in ds + [d]))
        render(ls)
        print("recorded")
    elif o.cmd == "add":
        text = clean(o.text)
        if any(x["text"].lower() == text.lower() for x in ls.values()):
            sys.exit("that lesson exists already")
        k = f"L{max([int(x[1:]) for x in ls] or [0]) + 1}"
        ls[k] = dict(text=text, side=o.side, category=clean(o.category).lower(), evidence={})
        put(LESSONS, json.dumps(ls, indent=1))
        render(ls)
        print(k, "on trial")
    elif o.cmd == "evidence":
        if o.lesson not in ls:
            sys.exit("no such lesson")
        d = next((d for d in ds if d["id"] == o.deal), None)
        if not d:
            sys.exit("record the deal first")
        if ls[o.lesson]["side"] not in ("both", d["side"]):
            sys.exit("that lesson is for the other side")
        ls[o.lesson]["evidence"][o.deal] = o.held == "yes"
        put(LESSONS, json.dumps(ls, indent=1))
        render(ls)
        print(o.lesson, status(ls[o.lesson]))
    elif o.cmd == "show":
        for st in ("adopted", "trial") + (("retired",) if o.all else ()):
            rows = [line(k, x) for k, x in ls.items() if status(x) == st
                    and (not o.side or x["side"] in ("both", o.side))
                    and (not o.category or x["category"] in ("any", o.category.lower()))]
            print(f"{st.upper()}\n" + ("\n".join(rows) or "none"))
    else:
        print(f"{len(ds)} deals. Small counts are hints, not proof.")
        by = {}
        for d in ds:
            for t in d["tactics"] or ["(none)"]:
                by.setdefault((d["side"], t), []).append(d)
        for (side, t), x in sorted(by.items()):
            done = sum(d["result"] in ("sold", "bought") for d in x)
            sc = [v for v in map(score, x) if v is not None]
            print(f"{side} | {t} | closed {done} of {len(x)}" + (f" | median {statistics.median(sc):+.0f}% vs target" if sc else ""))


if __name__ == "__main__":
    main()
