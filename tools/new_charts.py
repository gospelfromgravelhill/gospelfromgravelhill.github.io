#!/usr/bin/env python3
"""
Makes the pages for many charts at once.

The Gospel from Gravel Hill - built and maintained by From Gravel Hill Enterprises
https://fromgravelhill.ca/

Double-click tools/Add-Charts.cmd, or run the two steps yourself. On your own computer, once:
    pip install pillow pypdfium2

1. Get the charts ready. Put them in one folder, with a folder inside it for each subject:
       My Charts/Bible books/Outline of Acts.pdf
       My Charts/Kings and timelines/Kings of Judah.pdf
    python tools/new_charts.py ready "C:\\path\\to\\My Charts"

   Your files aren't changed. It makes "My Charts - ready" beside them, with
       charts/        copies named for the website, ready to upload
       charts.csv     one line for each chart. Open it in Excel to correct titles,
                      add who made it, Bible references or a sentence, or put "no"
                      under "use" to leave one out. Save it as CSV again.

2. Upload the charts folder to archive.org, then make the pages:
    python tools/new_charts.py pages "C:\\path\\to\\My Charts - ready\\charts.csv"

   It writes a page and a cover for each chart that is on archive.org and has no page yet,
   so it is safe to run again. Nothing is published until you commit and push.
"""

import argparse
import csv
import datetime
import io
import re
import shutil
import sys
from pathlib import Path

from new_post import Stop, front_matter, quoted, words
from site_content import CHART_TYPES, LIBRARY, Unreachable, cover_path, item_files, load_posts, slug

REPO = Path(__file__).resolve().parent.parent
COLUMNS = ["use", "title", "subject", "author", "scripture", "description", "file", "original"]

# File names can't hold apostrophes, so "Pauls" is read as "Paul's" for these names.
NAMES = ("Aaron Abel Abraham Absalom Adam Ahab Caiaphas Cain Christ Daniel David Elijah Elisha Esther Ezekiel Ezra "
         "Herod Hezekiah Isaac Isaiah Israel Jacob Jeremiah Jeroboam Job John Jonah Jonathan Joseph Joshua Josiah Judah "
         "Luke Mark Mary Matthew Mordecai Nehemiah Noah Paul Peter Pharaoh Rehoboam Rome Samson Samuel Satan Saul Solomon "
         "Stephen Timothy Zechariah Zerubbabel").split()
# Only before another word, so "The Herods" and "Herods 1" stay as they are.
OWNER = re.compile(r"\b(" + "|".join(NAMES) + r")s(?=\s+(?:[A-Z]|\d+(?:st|nd|rd|th)\b))")
NOT_A_LABEL = {"a", "the", "feasts", "cain"}     # "Feasts Offerings ..." and "Cain Abel ..." are two things, not one


def title_from(name):
    """A first guess at the title. "Abraham Abrahams Journey in Canaan" -> "Abraham’s Journey in Canaan"."""
    title = OWNER.sub(r"\1’s", words(name))
    first, _, rest = title.partition(" ")
    if first.lower() not in NOT_A_LABEL and first in re.findall(r"[A-Za-z]+", rest):
        title = rest                             # the first word was only there to sort the files
    return title


def ready(folder):
    """Step 1. Returns the new folder and the number of charts."""
    source = Path(folder)
    if not source.is_dir():
        raise Stop(f"Can't find the folder {source}")
    found = sorted(p for p in source.rglob("*") if p.is_file() and p.suffix.lower() in CHART_TYPES)
    if not found:
        raise Stop(f"There are no charts in {source}. They can be PDFs or pictures.")
    out = source.with_name(source.name + " - ready")
    if out.exists() and any(out.iterdir()):
        raise Stop(f"{out} is already there. Move or rename it, then try again.")
    rows, taken = [], set()
    for path in found:
        parts = path.relative_to(source).parts
        subject = words(parts[0]) if len(parts) > 1 else ""
        base = slug(path.stem) or "Chart"
        name = base
        number = 2
        while name.lower() in taken:         # the same name under two subjects still needs its own web address
            name = f"{base}-{slug(subject)}" if number == 2 and subject else f"{base}-{number}"
            number += 1
        taken.add(name.lower())
        place = "/".join(filter(None, ["charts", slug(subject), name + path.suffix.lower()]))
        copy = out / place
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, copy)
        rows.append({"use": "yes", "title": title_from(path.stem), "subject": subject, "file": place,
                     "original": path.relative_to(source).as_posix()})
    with open(out / "charts.csv", "w", encoding="utf-8-sig", newline="") as sheet:
        writer = csv.DictWriter(sheet, COLUMNS, restval="")
        writer.writeheader()
        writer.writerows(rows)
    return out, len(rows)


def read_sheet(path):
    """The rows of charts.csv, however Excel saved it."""
    data = Path(path).read_bytes()
    for coding in ("utf-8-sig", "cp1252"):
        try:
            text = data.decode(coding)
            break
        except UnicodeDecodeError:
            continue
    first = text.split("\n", 1)[0]
    rows = list(csv.DictReader(io.StringIO(text, newline=""), delimiter=";" if first.count(";") > first.count(",") else ","))
    if not rows or "file" not in rows[0] or "title" not in rows[0]:
        raise Stop(f"{path} doesn't look like the charts.csv this tool made. It needs the columns: {', '.join(COLUMNS)}")
    return [{k: (v or "").strip() for k, v in row.items() if k} for row in rows]


def picture_of(path):
    from make_covers import open_picture
    if path.suffix.lower() != ".pdf":
        return open_picture(path.read_bytes())
    import pypdfium2
    pdf = pypdfium2.PdfDocument(str(path))
    page = pdf[0]
    img = page.render(scale=1400 / max(page.get_size())).to_pil().convert("RGB")
    pdf.close()
    return img


def pages(sheet, repo=REPO, now=None):
    """Step 2. Returns (made, already there, left out, not uploaded)."""
    sheet = Path(sheet)
    if sheet.is_dir():
        sheet = sheet / "charts.csv"
    if not sheet.is_file():
        raise Stop(f"Can't find {sheet}")
    rows = read_sheet(sheet)
    now = now or datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    have = {post.main_file for post in load_posts(repo)}
    uploaded = item_files(LIBRARY)
    made, there, left_out, missing, wrong = [], 0, 0, [], []
    for number, row in enumerate(rows, 2):
        if row.get("use", "").lower() in ("no", "n", "0", "false"):
            left_out += 1
        elif not row["title"] or not row["file"].startswith("charts/") or not row["file"].lower().endswith(CHART_TYPES):
            wrong.append(f"line {number}: it needs a title, and a file that starts with charts/")
        elif row["file"] in have:
            there += 1
        elif row["file"] not in uploaded:
            missing.append(row["file"])
        else:
            made.append(row)
    if wrong:
        raise Stop("Fix these in the sheet first:\n  " + "\n  ".join(wrong[:20]))
    for number, row in enumerate(made, 1):
        name = row["file"].split("/")[-1].rsplit(".", 1)[0]
        head = front_matter([
            ("title", quoted(row["title"])), ("date", now), ("category", "charts"),
            ("subject", quoted(row["subject"]) if row.get("subject") else ""),
            ("author", quoted(row["author"]) if row.get("author") else ""),
            ("chart_file", row["file"]),
            ("scripture", quoted(row["scripture"]) if row.get("scripture") else ""),
            ("description", quoted(row["description"]) if row.get("description") else ""),
        ])
        out = Path(repo) / "_posts" / "charts" / f"{now[:10]}-{name}.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(head + "{% include chart.html %}\n", encoding="utf-8", newline="\n")
        local, cover = sheet.parent / row["file"], cover_path(repo, row["file"])
        if local.exists() and not cover.exists():
            try:
                from make_covers import save_cover
                save_cover(picture_of(local), cover, "charts")
            except ImportError:
                raise Stop("Covers need two more pieces. Run:  pip install pillow pypdfium2\nThen run this step again.")
            except Exception as problem:         # the website makes this one's cover when it is published
                print(f"  No cover yet for {row['file']}: {problem}")
        if number % 50 == 0:
            print(f"  {number} of {len(made)}")
    return len(made), there, left_out, missing


def main(argv=None):
    options = argparse.ArgumentParser(description="Makes the pages for many charts at once.")
    options.add_argument("step", nargs="?", choices=["ready", "pages"])
    options.add_argument("path", nargs="?")
    args = options.parse_args(argv)
    try:
        step, path = args.step, args.path
        if not step:
            print("The Gospel from Gravel Hill: add many charts\n\n"
                  "  1. Get a folder of charts ready to upload\n"
                  "  2. Make the pages, after uploading\n")
            step = {"1": "ready", "2": "pages"}.get(input("1 or 2: ").strip())
            if not step:
                raise Stop("Choose 1 or 2.")
        if not path:
            path = input("Drag the folder of charts here, then press Enter: " if step == "ready"
                         else "Drag charts.csv here, then press Enter: ")
        path = path.strip().strip('"').strip()
        if step == "ready":
            out, count = ready(path)
            print(f"\n{count} charts are ready in:\n  {out}\n\n"
                  "Next:\n"
                  "  1. Open charts.csv in Excel. Check the titles, and fill in who made them. Save it as CSV.\n"
                  "  2. Upload the charts folder with the Archive Tool, from its own folder:\n"
                  f"     python archive_tool.py upload --account gravelhill --identifier {LIBRARY} \"{out / 'charts'}\" --remote-folder charts --dry-run\n"
                  "     Check the names, then run it again without --dry-run.\n"
                  "  3. Run this again and choose 2.")
        else:
            made, there, left_out, missing = pages(path)
            print(f"\n{made} pages made. {there} already had a page. {left_out} left out.")
            if missing:
                print(f"{len(missing)} aren't on archive.org yet, starting with {missing[0]}.\n"
                      "Upload them, wait a few minutes, and run this step again.")
            if made:
                print("\nNext: look them over, then commit and push to dev and open a pull request into main.")
    except Stop as problem:
        print(f"\n{problem}")
        return 1
    except Unreachable as problem:
        print(f"\narchive.org could not be reached. Try again in a few minutes.\n{problem}")
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
