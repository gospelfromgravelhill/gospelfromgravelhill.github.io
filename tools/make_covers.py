#!/usr/bin/env python3
"""
Makes the small cover picture for every tract, article, book and chart that has
none yet: page 1 of its PDF, or the chart picture itself.

The Gospel from Gravel Hill - built and maintained by From Gravel Hill Enterprises
https://fromgravelhill.ca/

The website runs this each time it is published, so a new post gets its cover without
any extra work. Covers already in assets/covers/ are left as they are.

You only need to run it yourself to replace a cover, for example after changing a PDF:
    pip install pillow pypdfium2
    python tools/make_covers.py --force --only Heart-Checkup,More-than-a-Game
and then commit the changed pictures in assets/covers/.

    --only   part of the file name; put commas between several
    --force  make the cover again even if there is one
    --keep   a folder to keep finished covers in between runs (the website uses this)
    --minutes  stop after this long, and leave the rest for next time

Folded cards: if page 1 shows both sides of a folded card, add one line to the post:
    cover_crop: right-half    (the front is the right half of page 1; or left-half)
"""

import argparse
import hashlib
import io
import shutil
import sys
import time
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageChops, ImageOps

from site_content import LIBRARY, Missing, Unreachable, cover_path, download_url, fetch, load_posts

REPO = Path(__file__).resolve().parent.parent
WIDTH = {"charts": 480}     # charts are wide, so they get a larger picture
USUAL_WIDTH = 300


def open_picture(data):
    img = Image.open(io.BytesIO(data))
    img.load()
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        paper = Image.new("RGBA", img.size, "white")
        paper.alpha_composite(img)
        img = paper
    return img.convert("RGB")


def first_page(main_file):
    """Page 1 as a picture: archive.org's own page picture if it has made one, else straight from the PDF."""
    if not main_file.lower().endswith(".pdf"):
        return open_picture(fetch(download_url(LIBRARY, main_file)))
    base = main_file[:-4]
    name = base.split("/")[-1]
    try:
        return open_picture(fetch(download_url(LIBRARY, f"{base}_jp2.zip/{name}_jp2") + "%2F" + quote(name) + "_0000.jp2&ext=jpg"))
    except (Missing, Unreachable, OSError):
        pass
    import pypdfium2
    pdf = pypdfium2.PdfDocument(fetch(download_url(LIBRARY, main_file), timeout=300))
    page = pdf[0]
    return page.render(scale=1400 / max(page.get_size())).to_pil().convert("RGB")


def trim(img):
    """Cuts off a chart's white margins, so the chart fills its card."""
    ink = ImageChops.difference(img, Image.new("RGB", img.size, "white")).convert("L").point(lambda v: 255 if v > 24 else 0)
    box = ink.getbbox()
    if not box or (box[2] - box[0]) * (box[3] - box[1]) < 0.15 * img.width * img.height:
        return img
    edge = round(img.width * 0.012)
    return img.crop((max(0, box[0] - edge), max(0, box[1] - edge), min(img.width, box[2] + edge), min(img.height, box[3] + edge)))


def make_cover(post, out):
    save_cover(first_page(post.main_file), out, post.kind, post.fm.get("cover_crop"))


def save_cover(img, out, kind, crop=None):
    if crop == "right-half":
        img = img.crop((img.width // 2, 0, img.width, img.height))
    elif crop == "left-half":
        img = img.crop((0, 0, img.width // 2, img.height))
    if kind == "charts":
        img = trim(img)
    width = min(img.width, WIDTH.get(kind, USUAL_WIDTH))
    img = img.resize((width, max(1, round(img.height * width / img.width))), Image.LANCZOS)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, quality=74 if kind == "charts" else 80, optimize=True, progressive=True)


def main(argv=None, repo=REPO):
    options = argparse.ArgumentParser(description="Makes missing covers.")
    options.add_argument("--only", default="")
    options.add_argument("--force", action="store_true")
    options.add_argument("--keep", default="")
    options.add_argument("--minutes", type=float, default=0)
    args = options.parse_args(argv)
    wanted = [w.strip().strip("*").lower() for w in args.only.split(",") if w.strip()]

    made, kept, there, failed, waiting = [], 0, 0, [], 0
    stop_at = time.monotonic() + args.minutes * 60 if args.minutes else None
    for post in load_posts(repo):
        if post.redirect or not post.main_file:
            continue
        if wanted and not any(w in post.main_file.lower() for w in wanted):
            continue
        out = cover_path(repo, post.main_file)
        if out.exists() and not args.force:
            there += 1
            continue
        saved = None
        if args.keep:
            key = f"{post.main_file}|{post.fm.get('cover_crop') or ''}|{WIDTH.get(post.kind, USUAL_WIDTH)}"
            saved = Path(args.keep) / (hashlib.sha256(key.encode()).hexdigest()[:20] + ".jpg")
            if saved.exists() and not args.force:
                out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(saved, out)
                kept += 1
                continue
        if stop_at and time.monotonic() > stop_at:
            waiting += 1
            continue
        try:
            make_cover(post, out)
        except Missing:
            failed.append(f"{post.main_file}: not on archive.org. Check the name, including capital letters")
            continue
        except Exception as problem:      # one bad file must not stop the others
            failed.append(f"{post.main_file}: {problem}")
            continue
        if saved:
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(out, saved)
        made.append(out.name)
        print(f"made {out.relative_to(repo).as_posix()} ({out.stat().st_size // 1024} KB)")
    print(f"Covers: {len(made)} made, {kept} from last time, {there} already there, {len(failed)} not made."
          + (f" {waiting} left for next time." if waiting else ""))
    for line in failed:
        print("  " + line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
