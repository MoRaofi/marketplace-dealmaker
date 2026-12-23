#!/usr/bin/env python3
"""Strip hidden data from photos, and delete old chat copies and photos. No network, no dependencies."""
import argparse
import os
import pathlib
import struct
import sys
import time
import zlib

HOME = pathlib.Path(os.environ.get("MARKETPLACE_HOME") or pathlib.Path.home() / ".claude/marketplace")
UPLOADS = pathlib.Path.home() / ".claude/uploads"
PNG = b"\x89PNG\r\n\x1a\n"


class Bad(Exception):
    pass


def orientation(tiff):
    try:
        e = {b"II": "<", b"MM": ">"}[tiff[:2]]
        off = struct.unpack(e + "I", tiff[4:8])[0]
        for i in range(struct.unpack(e + "H", tiff[off:off + 2])[0]):
            tag, _, _, val = struct.unpack(e + "HHIH", tiff[off + 2 + i * 12:off + 12 + i * 12])
            if tag == 0x0112 and 1 <= val <= 8:
                return val
    except (KeyError, struct.error):
        pass
    return 1


def tiny_exif(o):
    return b"MM\x00*\x00\x00\x00\x08\x00\x01" + struct.pack(">HHIHH", 0x0112, 3, 1, o, 0) + b"\x00" * 4


def jpeg(b):
    out, i, rot = [], 2, 1
    while True:
        if i + 4 > len(b) or b[i] != 0xFF:
            raise Bad("damaged JPEG")
        m = b[i + 1]
        if m == 0xFF:
            i += 1
            continue
        n = struct.unpack(">H", b[i + 2:i + 4])[0]
        end = i + 2 + n
        if n < 2 or end > len(b):
            raise Bad("damaged JPEG")
        seg = b[i:end]
        if m == 0xE1 and seg[4:10] == b"Exif\0\0":
            rot = orientation(seg[10:])
        # Keep what decoding needs, Adobe's color flag and the color profile. Drop all other APPn and comments.
        if not (0xE0 <= m <= 0xEF or m == 0xFE) or (m == 0xEE and seg[4:9] == b"Adobe") or \
                (m == 0xE2 and seg[4:16] == b"ICC_PROFILE\0"):
            out.append(seg)
        i = end
        if m == 0xDA:  # picture data: copy up to the next real marker; stop at the end marker
            j = i
            while True:
                j = b.find(b"\xff", j)
                if j < 0 or j + 1 >= len(b):
                    raise Bad("damaged JPEG")
                if b[j + 1] == 0 or 0xD0 <= b[j + 1] <= 0xD7:
                    j += 2
                elif b[j + 1] == 0xFF:
                    j += 1
                else:
                    break
            out.append(b[i:j])
            i = j
            if b[j + 1] == 0xD9:  # anything after this (extra images, video, data) is dropped
                break
    head = b"\xff\xd8"
    if rot != 1:
        x = b"Exif\0\0" + tiny_exif(rot)
        head += b"\xff\xe1" + struct.pack(">H", len(x) + 2) + x
    return head + b"".join(out) + b"\xff\xd9"


def png(b):
    out, i, rot, first = [], 8, 1, True
    while i + 12 <= len(b):
        n = struct.unpack(">I", b[i:i + 4])[0]
        t, end = b[i + 4:i + 8], i + 12 + n
        if end > len(b):
            break
        if t == b"eXIf":
            rot = orientation(b[i + 8:i + 8 + n])
        if t in (b"IHDR", b"PLTE", b"IDAT", b"tRNS", b"cHRM", b"gAMA", b"iCCP", b"sBIT", b"sRGB", b"cICP"):
            out.append(b[i:end])
        i = end
        if t == b"IEND":
            if rot != 1:
                x = b"eXIf" + tiny_exif(rot)
                out.insert(1, struct.pack(">I", len(x) - 4) + x + struct.pack(">I", zlib.crc32(x)))
            return PNG + b"".join(out) + b"\0\0\0\0IEND\xaeB`\x82"
    raise Bad("damaged PNG")


def clean(b):
    if b[:2] == b"\xff\xd8":
        return jpeg(b), ".jpg"
    if b[:8] == PNG:
        return png(b), ".png"
    raise Bad("not a JPEG or PNG; ask for a JPEG")


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    s = p.add_subparsers(dest="cmd", required=True)
    f = s.add_parser("photo", help="write clean copies")
    f.add_argument("files", nargs="+", type=pathlib.Path)
    g = s.add_parser("purge", help="delete old chat copies and photos; a preview without --yes")
    g.add_argument("--days", type=int, default=30)
    g.add_argument("--yes", action="store_true")
    o = p.parse_args()
    if o.cmd == "photo":
        failed, out = False, HOME / "clean"
        out.mkdir(parents=True, exist_ok=True)
        for x in o.files:
            try:
                data, ext = clean(x.read_bytes())
            except (OSError, Bad) as err:
                print(f"NOT CLEANED {x}: {err}", file=sys.stderr)
                failed = True
                continue
            n = 1
            while (dest := out / f"photo-{int(time.time())}-{n}{ext}").exists():  # the original name can be private too
                n += 1
            dest.write_bytes(data)
            print(dest)
        sys.exit(failed)
    if o.days < 1:
        sys.exit("--days must be 1 or more")
    old = time.time() - o.days * 86400
    found = [x for d in (HOME / "runs", HOME / "clean", HOME / "photos", UPLOADS) if d.is_dir() and not d.is_symlink()
             for x in d.rglob("*") if x.is_file() and not x.is_symlink() and x.stat().st_mtime < old]
    for x in found:
        print(x)
        if o.yes:
            x.unlink()
    print(f"{'Deleted' if o.yes else 'Would delete'} {len(found)} files older than {o.days} days")


if __name__ == "__main__":
    main()
