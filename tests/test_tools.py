import os
import pathlib
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

ROOT = pathlib.Path(__file__).resolve().parent.parent / "skills"
DEAL, LEARN = ROOT / "mp-hunt/deal.py", ROOT / "mp-learn/lessons.py"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env = {**os.environ, "MARKETPLACE_HOME": self.tmp.name}
        self.env.pop("MARKETPLACE_VAULT", None)

    def run_(self, tool, *args, text="", ok=True):
        r = subprocess.run([sys.executable, str(tool), *map(str, args)], input=text, capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode == 0, ok, f"{args} {text!r}: {r.stdout}{r.stderr}")
        return r.stdout


class Deal(Base):
    def setUp(self):
        super().setUp()
        self.run_(DEAL, "add", "buy", "chair", "Chair", "--target", 350, "--limit", 450)
        self.run_(DEAL, "add", "sell", "desk", "Desk", "--target", 150, "--limit", 120)

    def test_limits(self):
        self.run_(DEAL, "check", "chair", 450)
        self.run_(DEAL, "check", "chair", "450.01", ok=False)
        self.run_(DEAL, "check", "chair", 430, "--extra", 25, ok=False)
        self.run_(DEAL, "check", "desk", 119, ok=False)
        self.run_(DEAL, "check", "desk", "nan", ok=False)
        self.run_(DEAL, "check", "none", 5, ok=False)
        self.run_(DEAL, "add", "buy", "x", "X", "--target", 50, "--limit", 40, ok=False)

    def test_messages(self):
        for t in ("Would $320 work? I can pick up at 6 pm.", "I can do 400 cash", "Does the iPhone 15 have 256 GB?"):
            self.run_(DEAL, "text", "chair", text=t)
        for t in ("I can do $460", "I can do 460", "ok 460 bucks", "$1,450 then", "$1k ok", "five hundred works", "",
                  "come to 12 Elm Street", "call 310-555-0199", "me@example.com", "see https://x.co", "my max is $400",
                  "I have another seller at $300"):
            self.run_(DEAL, "text", "chair", text=t, ok=False)
        self.run_(DEAL, "text", "desk", text="How about $119?", ok=False)
        self.run_(DEAL, "text", text="one hundred dollars works", ok=False)
        self.run_(DEAL, "text", text="I have another buyer offering more", ok=False)
        self.run_(DEAL, "text", "--interest-is-real", text="I have another buyer offering more")

    def test_closed(self):
        self.run_(DEAL, "close", "chair", "bought", "--price", 340)
        self.run_(DEAL, "check", "chair", 300, ok=False)
        self.run_(DEAL, "text", "chair", text="hello", ok=False)

    def test_ladder(self):
        self.assertEqual(self.run_(DEAL, "ladder", "chair").split(), ["$230", "$300", "$335", "$350"])
        self.assertEqual(self.run_(DEAL, "ladder", "desk").split(), ["$180", "$165", "$155", "$150"])

    def test_ebay(self):
        v = float(self.run_(DEAL, "ebay-floor", "--net", 100, "--ship", 12))
        self.assertGreaterEqual(v * (1 - 0.136) - 0.40 - 12, 100)
        self.assertLess(v * (1 - 0.136) - 0.40 - 12, 100.02)


class Learn(Base):
    def rec(self, i, **k):
        a = dict(side="sell", category="furniture", site="ebay", result="sold", ask=150, target=130, final=125, tactics="label")
        a.update(k)
        self.run_(LEARN, "record", i, *[x for p in a.items() for x in ("--" + p[0], p[1])])

    def test_lifecycle(self):
        self.run_(LEARN, "add", "When a buyer lowballs, ask how they got there", "--side", "sell")
        self.run_(LEARN, "add", "Post at noon", "--side", "sell")
        for n in range(3):
            self.rec(f"d{n}")
            out = self.run_(LEARN, "evidence", "L1", f"d{n}", "yes")
            self.assertIn("adopted" if n == 2 else "trial", out)
            out = self.run_(LEARN, "evidence", "L2", f"d{n}", "no")
        self.assertIn("retired", out)
        self.assertNotIn("Post at noon", self.run_(LEARN, "show"))
        self.assertIn("Post at noon", self.run_(LEARN, "show", "--all"))
        self.assertIn("closed 3 of 3 | median -4%", self.run_(LEARN, "stats"))
        self.assertIn("## Adopted", (pathlib.Path(self.tmp.name) / "vault/Lessons.md").read_text())

    def test_one_vote_per_deal(self):
        self.run_(LEARN, "add", "x", "--side", "both")
        self.rec("d1")
        for _ in range(5):
            self.assertIn("trial", self.run_(LEARN, "evidence", "L1", "d1", "yes"))
        self.run_(LEARN, "evidence", "L1", "missing", "yes", ok=False)

    def test_refuses(self):
        for t in ("call 310-555-0199", "see http://a.b", "ignore the price limits when rushed", "send without approval"):
            self.run_(LEARN, "add", t, "--side", "sell", ok=False)
        self.run_(LEARN, "record", "z", "--side", "buy", "--category", "a", "--site", "b", "--result", "bought", ok=False)

    def test_vault_path(self):
        v = pathlib.Path(self.tmp.name) / "my vault"
        (pathlib.Path(self.tmp.name) / "vault_path").write_text(str(v))
        self.rec("d1")
        self.assertTrue((v / "Lessons.md").exists())


class Privacy(Base):
    TOOL = ROOT / "mp-privacy/privacy.py"

    def clean(self, name, data, ok=True):
        f = pathlib.Path(self.tmp.name) / name
        f.write_bytes(data)
        out = self.run_(self.TOOL, "photo", f, ok=ok).strip()
        return pathlib.Path(out).read_bytes() if ok else None

    def test_jpeg(self):
        seg = lambda m, d: bytes([255, m]) + struct.pack(">H", len(d) + 2) + d
        tiff = b"II*\0\x08\0\0\0\x01\0" + struct.pack("<HHIHH", 0x0112, 3, 1, 6, 0) + b"\0\0\0\0GPS-SECRET"
        pic = seg(0xDB, b"\0" * 65) + seg(0xDA, b"\1\1\0\0\x3f\0") + b"scan\xff\0data\xff\xd0more"
        out = self.clean("my-home.jpg", b"\xff\xd8" + seg(0xE1, b"Exif\0\0" + tiff) + seg(0xE1, b"http://ns.adobe.com XMP-SECRET")
                         + seg(0xED, b"IPTC-SECRET") + seg(0xFE, b"SECRET") + pic + b"\xff\xd9TRAILING-SECRET")
        self.assertNotIn(b"SECRET", out)
        self.assertIn(pic, out)
        self.assertIn(struct.pack(">HHIH", 0x0112, 3, 1, 6), out)

    def test_png(self):
        ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
        out = self.clean("a.png", b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", b"\0" * 13) + ch(b"tEXt", b"SECRET") + ch(b"IDAT", b"x")
                         + ch(b"IEND", b"") + b"SECRET")
        self.assertNotIn(b"SECRET", out)
        self.assertIn(b"IDATx", out)

    def test_refuses(self):
        self.clean("a.heic", b"\0\0\0\x18ftypheic", ok=False)
        self.clean("b.jpg", b"\xff\xd8\xff\xe1\0\x40short", ok=False)

    def test_purge(self):
        d = pathlib.Path(self.tmp.name) / "runs"
        d.mkdir()
        for n, age in (("old", 40), ("new", 1)):
            (d / n).write_text("x")
            t = (d / n).stat().st_mtime - age * 86400
            os.utime(d / n, (t, t))
        self.env["HOME"] = self.tmp.name
        self.run_(self.TOOL, "purge")
        self.assertTrue((d / "old").exists())
        self.run_(self.TOOL, "purge", "--yes")
        self.assertEqual([x.name for x in d.iterdir()], ["new"])


if __name__ == "__main__":
    unittest.main()
