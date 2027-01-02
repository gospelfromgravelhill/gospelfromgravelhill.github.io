#!/usr/bin/env python3
"""
Makes the picture that shows when someone shares a tract, article, book, chart or audio page
(on Facebook, WhatsApp, in a text message and so on).

The design is a bookshelf: a cover standing on a shelf with the title beside it, and
one colour for each kind of page. Audio pages have no cover, so they get one made from
the site's harbour photos, with the title and a sound wave. Any other page whose cover
isn't ready gets a plain one with its title, so every page has a picture.

The Gospel from Gravel Hill - built and maintained by From Gravel Hill Enterprises
https://fromgravelhill.ca/

The website's publish workflow (.github/workflows/pages.yml) runs this before
each build, so the pictures are never stored in the repo and new tracts get
theirs without any extra work. Covers come from
assets/covers/, which tools/make_covers.py fills first. An audio page needs only its title.

It writes:
    assets/share/<post file name>.jpg    one 1200 x 630 picture per post
    _data/share_pictures.json            which picture belongs to which post

_includes/head.html uses that list. A page that isn't in it (or a build without
this step) keeps the sunset picture. An "image:" line in a post's front matter
is always used first.

To see them on your own computer, from the repo folder:
    pip install pillow
    python tools/make_share_pictures.py
or just some of them, by any part of the file name:
    python tools/make_share_pictures.py Four-Steps Orangewood
"""

import json
import math
import random
import re
import sys
import zlib
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

REPO = Path(__file__).resolve().parent.parent
FONTS = REPO / "tools" / "fonts"
SERIF = str(FONTS / "Literata-SemiBold.ttf")      # titles
SANS = str(FONTS / "OpenSans-Bold.ttf")           # small lines, and titles Literata has no letters for
W, H = 1200, 630
SHELF = 538                                       # the covers stand on this line
LEFT, WIDTH = 548, 592                            # the text beside the cover
SITE, NAME = "gospel.fromgravelhill.ca", "The Gospel from Gravel Hill"
NIGHT, PAPER, SUN = (0x0B, 0x10, 0x20), (0xF3, 0xEA, 0xD8), (0xFF, 0xE2, 0xA8)

# To change a colour, change it here: (light side, dark side).
COLOURS = {
    "tracts": ((0x1F, 0x7A, 0x43), (0x0F, 0x4A, 0x28)),         # green
    "articles": ((0x9C, 0x41, 0x33), (0x57, 0x20, 0x1A)),       # brick red
    "books": ((0xA1, 0x62, 0x07), (0x5E, 0x39, 0x04)),          # amber
    "conferences": ((0x7D, 0x3F, 0x6B), (0x43, 0x20, 0x3C)),    # plum
    "charts": ((0x55, 0x60, 0x73), (0x2A, 0x32, 0x40)),         # slate grey
    "speakers": ((0x12, 0x69, 0x9F), (0x0A, 0x3D, 0x5E)),       # blue
}
KINDS = {"tracts": "Gospel tract", "articles": "Article", "books": "Book", "charts": "Chart"}
# The photo on an audio cover, and which part of it to show (0 = left, 1 = right).
PHOTOS = {"conferences": ("touring.webp", 0.70), "speakers": ("touring-bright.webp", 0.58)}
OTHER_PHOTO = ("touring.webp", 0.70)               # for a cover that isn't ready

PDF = re.compile(r'\{%-?\s*include\s+pdf\.html\s+file="([^"]+\.pdf)"|^book_pdf:\s*"?([^"\r\n]+\.pdf)"?\s*$', re.M)
CHART_FILE = re.compile(r'^chart_file:\s*"?([^"\r\n]+?)\.\w+"?\s*$', re.M)
AUTHOR = re.compile(r'^author:\s*"?([^"\r\n]+?)"?\s*$', re.M)
SCRIPTURE = re.compile(r'^scripture:\s*"?([^"\r\n]+?)"?\s*$', re.M)
SUBJECT = re.compile(r'^subject:\s*"?([^"\r\n]+?)"?\s*$', re.M)
AUDIO_DATE = re.compile(r"^(\d{4})-(\d{2})-\d{2}\s+-\s+")
MONTHS = ("January February March April May June July August September October November December").split()
TITLE = re.compile(r'^title:\s*(.+?)\s*$', re.M)


# ---------- What each picture says ----------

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
    for word in re.sub(r"\s+([-–·])(?=\s)", "\u00a0\\1", text).split(" "):
        trial = (line + " " + word).strip()
        if line and draw.textlength(trial, font=font) > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line]


def split_audio_title(title):
    """
    (main title, speaker or conference, month and year). Audio titles look like
    "2016-12-01 - John Meekin - The Local Assembly" or "Sandy Higgins Messages".
    """
    when = ""
    found = AUDIO_DATE.match(title)
    if found:
        # 1 January is how a title says that only the year is known.
        year_only = title.startswith(found.group(1) + "-01-01")
        when = found.group(1) if year_only else f"{MONTHS[int(found.group(2)) - 1]} {found.group(1)}"
        title = title[found.end():]
    who, sep, main = title.partition(" - ")
    if not sep:
        who, main = "", title
    if re.search(r"\b(of|from|with|and)$", main, re.I):      # a series such as "Lessons from"
        main += "…"
    return main, who, when


# ---------- Drawing ----------

@lru_cache(maxsize=None)
def font_at(path, size):
    return ImageFont.truetype(path, size)


@lru_cache(maxsize=None)
def blank(letter):
    """Does Literata show an empty box for this letter? (Vietnamese, for one.)"""
    font = font_at(SERIF, 40)
    return not letter.isspace() and font.getmask(letter).getbbox() == font.getmask("\uffff").getbbox() \
        and bytes(font.getmask(letter)) == bytes(font.getmask("\uffff"))


def title_font(text):
    return SANS if any(blank(letter) for letter in text) else SERIF


def fit(draw, text, path, width, height, largest, smallest, leading=1.14):
    """The largest size at which the text fits its space, cut with "…" if even the smallest is too big."""
    for size in range(largest, smallest - 1, -2):
        font = font_at(path, size)
        lines = wrap(draw, text, font, width)
        if len(lines) * size * leading <= height and max(draw.textlength(x, font=font) for x in lines) <= width:
            break
    room = max(1, int(height / (size * leading)))
    if len(lines) > room:
        lines = lines[:room]
        lines[-1] = lines[-1].rstrip(" ,;:-–") + "…"
    # Even out the lines, so no single word is left alone at the end.
    if len(lines) > 1 and not lines[-1].endswith("…"):
        narrow = width
        while narrow > width * 0.45:
            trial = wrap(draw, text, font, narrow - 8)
            if len(trial) > len(lines) or max(draw.textlength(x, font=font) for x in trial) > narrow - 8:
                break
            lines, narrow = trial, narrow - 8
    return font, size, lines


def smooth(size, shape, fill=255):
    """A mask with smooth edges: drawn large, then made small."""
    big = Image.new("L", (size[0] * 3, size[1] * 3), 0)
    shape(ImageDraw.Draw(big), 3, fill)
    return big.resize(size, Image.LANCZOS)


@lru_cache(maxsize=None)
def shelf(kind):
    """The coloured wall and the dark shelf front, with the site's name on it."""
    light, dark = COLOURS[kind]
    glow = Image.radial_gradient("L").resize((1840, 1200), Image.BICUBIC)
    glow = glow.crop((608, 316, 608 + W, 316 + H)).point(lambda v: min(255, round(v * 1.45)))
    img = Image.composite(Image.new("RGB", (W, H), dark), Image.new("RGB", (W, H), light), glow)
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, SHELF - 10, W, SHELF), fill=tuple(round(c + (255 - c) * 0.19) for c in dark))
    draw.rectangle((0, SHELF, W, H), fill=NIGHT)
    draw.text((120, 584), SITE, font=font_at(SANS, 23), fill=(0xDC, 0xE0, 0xE8), anchor="lm")
    draw.text((LEFT, 584), NAME, font=font_at(SERIF, 29), fill="white", anchor="lm")
    return img


def stand(img, cover, kind):
    """Stands a cover on the shelf, with two more behind it."""
    w, h = cover.size
    x, y = max(64, 120 + (352 - w) // 2), SHELF - h
    dark = COLOURS[kind][1]
    for colour, angle, dx in ((tuple(round(c + (255 - c) * 0.12) for c in dark), 6, 8), (PAPER, 2.6, 2)):
        size = (w + 120, h + 120)
        sheet = Image.new("L", size, 0)
        ImageDraw.Draw(sheet).rectangle((64, 64, w + 52, h + 56), fill=255)
        sheet = sheet.rotate(angle, Image.BICUBIC)
        shade = sheet.filter(ImageFilter.GaussianBlur(12)).point(lambda v: round(v * 0.38))
        img.paste((0, 0, 0), (x - 60 + dx, y - 54), shade)
        img.paste(colour, (x - 60 + dx, y - 60), sheet)
    shade = Image.new("L", (w + 160, h + 160), 0)
    ImageDraw.Draw(shade).rectangle((80, 80, w + 80, h + 80), fill=165)
    img.paste((0, 0, 0), (x - 80, y - 66), shade.filter(ImageFilter.GaussianBlur(20)))
    # A soft fold down the left side, and slightly rounded corners.
    fold = Image.linear_gradient("L").rotate(90).resize((16, h)).point(lambda v: round((255 - v) * 0.4))
    if fold.getpixel((0, h // 2)) < fold.getpixel((15, h // 2)):
        fold = fold.transpose(Image.FLIP_LEFT_RIGHT)
    cover.paste((0, 0, 0), (0, 0), fold)
    corners = smooth((w, h), lambda d, k, f: d.rounded_rectangle((0, 0, w * k - 1, h * k - 1), 6 * k, fill=f))
    img.paste(cover, (x, y), corners)


def wave(width, height, seed):
    """A sound wave. Each title gives its own."""
    chance = random.Random(seed)
    bars, step = 30, width / 30
    tilt = chance.uniform(0, 3)

    def shape(draw, k, fill):
        for i in range(bars):
            swell = 0.25 + 0.75 * abs(math.sin(i / bars * math.pi * 2.6 + tilt))
            tall = max(0.12, swell * (0.35 + 0.65 * chance.random())) * height
            box = (i * step * k, (height - tall) / 2 * k, (i * step + step * 0.55) * k, (height + tall) / 2 * k)
            draw.rounded_rectangle(box, step * 0.27 * k, fill=fill)
    return smooth((width, height), shape, 235)


@lru_cache(maxsize=None)
def blank_cover(kind):
    light, dark = COLOURS[kind]
    slope = Image.linear_gradient("L").resize((352, 470))
    img = Image.composite(Image.new("RGB", (352, 470), dark), Image.new("RGB", (352, 470), light), slope)
    name, part = PHOTOS.get(kind, OTHER_PHOTO)
    photo = Image.open(REPO / "assets" / "img" / name).convert("RGB")
    photo = photo.resize((round(photo.width * 215 / photo.height), 215), Image.LANCZOS)
    x = round((photo.width - 352) * part)
    img.paste(photo.crop((x, 0, x + 352, 215)), (0, 0))
    return img


def drawn_cover(kind, title, line, sound=True):
    img = blank_cover(kind).copy()
    draw = ImageDraw.Draw(img)
    path = title_font(title)
    font, size, lines = fit(draw, title, path, 300, 106, 42, 24)
    y = 230
    for text in lines:
        draw.text((26, y), text, font=font, fill="white")
        y += size * 1.14
    if line:
        small = 22
        while draw.textlength(line, font=font_at(SANS, small)) > 304 and small > 14:
            small -= 1
        draw.text((26, 368), line, font=font_at(SANS, small), fill=SUN, anchor="lm")
    if sound:
        img.paste((255, 255, 255), (26, 392), wave(300, 54, zlib.crc32(title.encode("utf-8"))))
    return img


def picture(kind, cover, label, title, line):
    """The finished picture: cover on the shelf, then label, title and small line."""
    img = shelf(kind).copy()
    stand(img, cover, kind)
    draw = ImageDraw.Draw(img)
    small = font_at(SANS, 28)
    line_rows = [line] if line else []
    if line and draw.textlength(line, font=small) > WIDTH:       # break after the name, not in the date
        name, _, rest = line.partition(" · ")
        line_rows = ([name, rest] if rest and draw.textlength(name, font=small) <= WIDTH else wrap(draw, line, small, WIDTH)[:2])
    font, size, rows = fit(draw, title, title_font(title), WIDTH, 300 - 38 * max(0, len(line_rows) - 1), 74, 34)
    block = 44 + 22 + len(rows) * size * 1.14 + (28 + 38 * len(line_rows) if line_rows else 0)
    y = max(36, (SHELF - 10 - block) / 2)
    tag = font_at(SANS, 22)
    pill = (round(draw.textlength(label, font=tag)) + 42, 44)
    ring = smooth(pill, lambda d, k, f: d.rounded_rectangle((k, k, (pill[0] - 1) * k, (pill[1] - 1) * k), 21 * k, outline=f, width=2 * k), 165)
    img.paste((255, 255, 255), (LEFT, round(y)), ring)
    draw.text((LEFT + pill[0] / 2, y + 22), label, font=tag, fill="white", anchor="mm")
    y += 44 + 22
    for text in rows:
        draw.text((LEFT, y), text, font=font, fill="white")
        y += size * 1.14
    y += 26
    for text in line_rows:
        draw.text((LEFT, y), text, font=small, fill=(0xF4, 0xF1, 0xF2))
        y += 38
    return img


# ---------- One post at a time ----------

def scriptures():
    """Bible references for the tracts, from _data/tract_info.json."""
    try:
        info = json.loads((REPO / "_data" / "tract_info.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {url.strip("/").split("/")[-1].lower(): row.get("scripture") or "" for url, row in info.items()}


def cover_picture(kind, cover_file, title, verses, author="", subject=""):
    if kind == "charts":            # a chart may have no author, so its title is only split when it has
        main_title = title[len(author) + 3:] if author and title.startswith(author + " - ") else title
        small = author or " · ".join([v.strip() for v in verses.split(";") if v.strip()][:2]) or subject
        label = KINDS[kind]
    else:
        main_title, small = split_title(title, kind)
        label = KINDS[kind]
        if kind == "tracts":
            label += " · " + small if small else ""
            small = " · ".join([v.strip() for v in verses.split(";") if v.strip()][:2])
    if cover_file:
        cover = Image.open(cover_file).convert("RGB")
        widest = 440 if kind == "charts" and cover.width > cover.height * 1.1 else 352     # wide charts get more room
        scale = min(widest / cover.width, 470 / cover.height)
        cover = cover.resize((round(cover.width * scale), round(cover.height * scale)), Image.LANCZOS)
    else:
        cover = drawn_cover(kind, main_title, small if kind != "tracts" else "", sound=False)
    return picture(kind, cover, label, main_title, small)


def audio_picture(title, folder, recordings):
    """Only conference pages show the date."""
    main_title, who, when = split_audio_title(title)
    kind = "conferences" if folder == "Conferences" else "speakers"
    if kind == "conferences":
        label = "Conference" if "conference" in title.lower() else "Meetings"
    else:
        label = "Messages" if folder == "Speakers" else "Audio"
        when = ""
    count = f"{recordings} recordings" if recordings > 1 else ""
    line = " · ".join(x for x in (who, when, count) if x)
    return picture(kind, drawn_cover(kind, main_title, when or who), label, main_title, line)


def main(only=()):
    out = REPO / "assets" / "share"
    out.mkdir(parents=True, exist_ok=True)
    verses = scriptures()
    pictures, skipped, plain = {}, [], []
    for post in sorted((REPO / "_posts").rglob("*.md")):
        if only and not any(word.lower() in post.name.lower() for word in only):
            continue
        parts = post.relative_to(REPO / "_posts").parts
        kind = parts[0]
        text = post.read_text(encoding="utf-8-sig")
        if not TITLE.search(text) or re.search(r"^layout:\s*redirect", text, re.M):
            continue
        title = title_of(text)
        try:
            if kind == "audio":
                img = audio_picture(title, parts[1], len(re.findall(r"<audio\b", text)))
            elif kind in KINDS:
                chart = CHART_FILE.search(text)
                found = PDF.search(text)
                name = chart.group(1).strip() if chart else (found.group(1) or found.group(2)).strip()[:-4] if found else ""
                cover = REPO / "assets" / "covers" / (name + ".jpg")
                if not name or not cover.exists():
                    plain.append(post.name)
                    cover = None
                own = SCRIPTURE.search(text)
                author = AUTHOR.search(text)
                subject = SUBJECT.search(text)
                img = cover_picture(kind, cover, title, own.group(1) if own else verses.get(post.stem[11:].lower(), ""),
                                    author.group(1) if author else "", subject.group(1) if subject else "")
            else:
                continue
            img.save(out / (post.stem + ".jpg"), quality=84, optimize=True, progressive=True)
        except OSError as problem:
            print(f"Could not make the picture for {post.name}: {problem}")
            skipped.append(post.name)
            continue
        pictures[post.relative_to(REPO).as_posix()] = f"/assets/share/{post.stem}.jpg"
    (REPO / "_data" / "share_pictures.json").write_text(
        json.dumps(pictures, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Made {len(pictures)} share pictures." + (f" No picture for: {', '.join(skipped)}" if skipped else "")
          + (f" Plain cover for now: {', '.join(plain)}" if plain else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
