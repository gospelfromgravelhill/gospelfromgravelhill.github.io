#!/usr/bin/env python3
"""
Makes the picture that shows when someone shares a tract, article or book
(on Facebook, WhatsApp, in a text message and so on): the cover beside the title.

The Gospel from Gravel Hill - built and maintained by From Gravel Hill Enterprises
https://fromgravelhill.ca/

The website's publish workflow (.github/workflows/pages.yml) runs this before
each build, so the pictures are never stored in the repo and new tracts get
theirs without any extra work. It needs only the cover in assets/covers/
(see tools/make-covers.ps1).

It writes:
    assets/share/<post file name>.jpg    one 1200 x 630 picture per post
    _data/share_pictures.json            which picture belongs to which post

_includes/head.html uses that list. A page that isn't in it (or a build without
this step) keeps the sunset picture. An "image:" line in a post's front matter
is always used first.

To see them on your own computer, from the repo folder:
    pip install pillow
    python tools/make_share_pictures.py
"""

import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parent.parent
FONT = str(REPO / "tools" / "fonts" / "OpenSans-Bold.ttf")
W, H = 1200, 630
SKY = [(0.0, (0x3A, 0x2A, 0x5E)), (0.62, (0x8F, 0x45, 0x68)), (1.0, (0xC8, 0x6F, 0x62))]
INK = (0x17, 0x16, 0x3A)
SUN = (0xFF, 0xE2, 0xA8)
KINDS = {"tracts": "Gospel tract", "articles": "Article", "books": "Book"}

PDF = re.compile(r'\{%-?\s*include\s+pdf\.html\s+file="([^"]+\.pdf)"|^book_pdf:\s*"?([^"\r\n]+\.pdf)"?\s*$', re.M)
TITLE = re.compile(r'^title:\s*(.+?)\s*$', re.M)


def background():
    """Evening sky over a hill, in the same colours as the app icon."""
    strip = Image.new("RGB", (1, H))
    for y in range(H):
        t = y / (H - 1)
        for (a, ca), (b, cb) in zip(SKY, SKY[1:]):
            if a <= t <= b:
                k = (t - a) / (b - a)
                strip.putpixel((0, y), tuple(round(p + (q - p) * k) for p, q in zip(ca, cb)))
                break
    img = strip.resize((W, H))
    big = Image.new("L", (W * 2, H * 2), 0)
    ImageDraw.Draw(big).ellipse((-W, H * 2 - 190, W * 3, H * 2 + 2200), fill=255)
    img.paste(INK, (0, 0), big.resize((W, H), Image.LANCZOS))
    return img


def title_of(text):
    """The title without quotes, the "Tract - " start, or an "Author - " start."""
    raw = TITLE.search(text).group(1)
    if len(raw) > 1 and raw[0] == raw[-1] and raw[0] in "\"'":
        quote = raw[0]
        raw = raw[1:-1]
        raw = raw.replace('\\"', '"') if quote == '"' else raw.replace("''", "'")
    return raw.strip()


def split_title(title, kind):
    """(main title, small line): the author, or the language and format in brackets."""
    head, sep, rest = title.partition(" - ")
    if kind == "tracts":
        main = rest if sep and head.lower() == "tract" else title
        found = re.search(r"\s*\(([^()]*)\)\s*$", main)
        if found and main[:found.start()].strip():
            return main[:found.start()].strip(), found.group(1)
        return main, ""
    return (rest, head) if sep else (title, "")


def wrap(draw, text, font, width):
    lines, line = [], ""
    for word in text.split():
        trial = (line + " " + word).strip()
        if line and draw.textlength(trial, font=font) > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line]


def fit(draw, text, width, height):
    """The largest size at which the title fits its space."""
    for size in range(68, 27, -2):
        font = ImageFont.truetype(FONT, size)
        lines = wrap(draw, text, font, width)
        if len(lines) * size * 1.22 <= height and max(draw.textlength(x, font=font) for x in lines) <= width:
            break
    return font, size, lines


def picture(base, cover_file, title, kind):
    img = base.copy()
    cover = Image.open(cover_file).convert("RGB")
    scale = min(410 / cover.width, 530 / cover.height)
    size = (round(cover.width * scale), round(cover.height * scale))
    cover = cover.resize(size, Image.LANCZOS)
    x, y = 70, (H - size[1]) // 2
    draw = ImageDraw.Draw(img)
    draw.rectangle((x + 10, y + 10, x + size[0] + 9, y + size[1] + 9), fill=INK)
    img.paste(cover, (x, y))

    left = x + size[0] + 60
    width = W - left - 60
    main, small = split_title(title, kind)
    font, px, lines = fit(draw, main, width, 300)
    label = KINDS[kind] + (" · " + small if small and kind == "tracts" else "")
    label_font = ImageFont.truetype(FONT, 28)
    while draw.textlength(label, font=label_font) > width and label_font.size > 18:
        label_font = ImageFont.truetype(FONT, label_font.size - 2)
    block = 52 + len(lines) * px * 1.22 + (48 if small and kind != "tracts" else 0)
    top = max(60, (H - 110 - block) / 2 + 10)
    draw.text((left, top), label, font=label_font, fill=SUN)
    top += 52
    for line in lines:
        draw.text((left, top), line, font=font, fill="white")
        top += px * 1.22
    if small and kind != "tracts":
        draw.text((left, top + 14), small, font=ImageFont.truetype(FONT, 30), fill=SUN)
    draw.text((left, H - 58), "gospel.fromgravelhill.ca", font=ImageFont.truetype(FONT, 26), fill="white")
    return img


def main():
    out = REPO / "assets" / "share"
    out.mkdir(parents=True, exist_ok=True)
    base = background()
    pictures, skipped = {}, []
    for post in sorted((REPO / "_posts").rglob("*.md")):
        kind = post.relative_to(REPO / "_posts").parts[0]
        if kind not in KINDS:
            continue
        text = post.read_text(encoding="utf-8-sig")
        found = PDF.search(text)
        if not found or not TITLE.search(text):
            continue
        cover = REPO / "assets" / "covers" / ((found.group(1) or found.group(2)).strip()[:-4] + ".jpg")
        if not cover.exists():
            skipped.append(post.name)
            continue
        title = title_of(text)
        try:
            picture(base, cover, title, kind).save(out / (post.stem + ".jpg"), quality=82, optimize=True, progressive=True)
        except OSError as problem:
            print(f"Could not use {cover.name}: {problem}")
            skipped.append(post.name)
            continue
        pictures[post.relative_to(REPO).as_posix()] = f"/assets/share/{post.stem}.jpg"
    (REPO / "_data" / "share_pictures.json").write_text(
        json.dumps(pictures, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Made {len(pictures)} share pictures." + (f" No cover yet for: {', '.join(skipped)}" if skipped else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
