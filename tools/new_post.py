#!/usr/bin/env python3
"""
Makes the page for something new: a tract, article, book, chart, or recordings.

The Gospel from Gravel Hill - built and maintained by From Gravel Hill Enterprises
https://fromgravelhill.ca/

Upload the files to archive.org first. Then double-click tools/Add-Content.cmd, or run:
    python tools/new_post.py

It finds the uploaded files that have no page yet, asks a few questions (press Enter to
accept the answer in brackets), and writes the page into _posts/. Nothing is uploaded or
published: check the page, then commit and push it as usual.

Only the Python standard library is used. See tools/ADDING-CONTENT.md for the full steps.
"""

import datetime
import html
import json
import re
import sys
import urllib.parse
from pathlib import Path

from build_catalog import KNOWN_LANGUAGES
from site_content import (CHART_TYPES, LIBRARY, Unreachable, item_files, load_posts, slug)

REPO = Path(__file__).resolve().parent.parent
AUDIO_TYPES = (".mp3", ".m4a", ".ogg", ".wav", ".flac")
DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})\b[\s_-]*")


class Stop(Exception):
    """Something the person needs to fix first."""


class Questions:
    """Asks on screen. The tests pass ready-made answers instead."""

    def __init__(self, answers=None):
        self.answers = answers

    def ask(self, name, question, default=""):
        if self.answers is not None:
            return str(self.answers.get(name, default)).strip()
        shown = f" [{default}]" if default else ""
        return input(f"{question}{shown}: ").strip() or default

    def choose(self, name, question, options):
        """The position of the chosen option."""
        if self.answers is not None:
            wanted = self.answers.get(name, options[0])
            if wanted not in options:
                raise Stop(f"{wanted} is not one of: {', '.join(options)}")
            return options.index(wanted)
        print()
        for number, option in enumerate(options, 1):
            print(f"  {number}. {option}")
        while True:
            reply = input(f"{question} (1 to {len(options)}): ").strip()
            if reply.isdigit() and 1 <= int(reply) <= len(options):
                return int(reply) - 1


def quoted(text):
    return '"' + str(text).replace("\\", "\\\\").replace('"', '\\"') + '"'


def front_matter(rows):
    lines = ["---", "layout: post"]
    for key, value in rows:
        if value not in ("", None, []):
            lines.append(f"{key}: {value}")
    return "\n".join(lines + ["---", ""])


def words(name):
    return re.sub(r"\s+", " ", name.replace("-", " ").replace("_", " ")).strip()


def speaker_key(name):
    return re.sub(r"[^a-z0-9]", "", slug(name).lower())


def waiting(posts, files):
    """Uploaded files that no page uses yet."""
    used = {path for post in posts for item, path in post.files if item == LIBRARY}
    found = []
    for name in sorted(files):
        folder = name.split("/")[0]
        low = name.lower()
        if name in used or "/" not in name:
            continue
        if (folder in ("tracts", "articles", "books") and low.endswith(".pdf")) or \
                (folder == "charts" and low.endswith(CHART_TYPES)):
            found.append(name)
    return found


def known_authors(posts):
    return {slug(str(p.fm["author"])).lower(): str(p.fm["author"]) for p in posts if p.fm.get("author")}


def split_author(base, posts, folder=""):
    """(author, rest of the name) from a file called Author-Name-Title."""
    authors = known_authors(posts)
    if folder.lower() in authors and folder.lower() != "misc":
        author = authors[folder.lower()]
    elif folder and folder.lower() != "misc":
        author = words(folder)
    else:
        match = [a for a in authors if base.lower().startswith(a + "-")]
        author = authors[max(match, key=len)] if match else ""
    if author and base.lower().startswith(slug(author).lower() + "-"):
        base = base[len(slug(author)) + 1:]
    return author, base


def tract(q, name, posts, topics, now):
    base = name.split("/")[-1][:-4]
    bare = re.sub(r"^Tract-", "", base)
    language = next((l for l in KNOWN_LANGUAGES if bare.endswith("-" + slug(l))), "English")
    if language != "English":
        bare = bare[: -len(slug(language)) - 1]
    title = q.ask("title", "Title", words(bare))
    language = q.ask("language", "Language", language)
    scripture = q.ask("scripture", "Main Bible references, with ; between them (optional)")
    description = q.ask("description", "One sentence about it (optional)")
    if q.answers is None and topics:
        print("Topics: " + ", ".join(topics))
    chosen = [t.strip() for t in q.ask("topics", "One or two topics, with , between them (optional)").split(",") if t.strip()]
    unknown = [t for t in chosen if t not in topics]
    if unknown:
        raise Stop(f"Not a topic on the site: {', '.join(unknown)}. Use the names exactly: {', '.join(topics)}")
    full = "Tract - " + title + (f" ({language})" if language != "English" else "")
    head = front_matter([
        ("title", quoted(full)), ("date", now), ("category", "tracts"),
        ("language", language if language not in KNOWN_LANGUAGES + ["English"] else ""),
        ("topics", "[" + ", ".join(quoted(t) for t in chosen) + "]" if chosen else ""),
        ("scripture", quoted(scripture) if scripture else ""),
        ("description", quoted(description) if description else ""),
    ])
    return f"tracts/{now[:10]}-{base}.md", head + f'\n{{% include pdf.html file="{name}" %}}\n'


def article(q, name, posts, topics, now):
    parts = name.split("/")
    base = parts[-1][:-4]
    author, rest = split_author(base, posts, parts[1] if len(parts) > 2 else "")
    author = q.ask("author", "Author", author)
    if not author:
        raise Stop("An article needs an author.")
    numbered = re.match(r"^(.*?)-(?:Part-)?(\d{1,3})$", rest, re.I)
    series, part = "", ""
    if numbered:
        stem = numbered.group(1)
        known = {slug(str(p.fm["series"])).lower(): str(p.fm["series"]) for p in posts if p.fm.get("series")}
        series, part = known.get(stem.lower(), words(stem)), numbered.group(2)
    series = q.ask("series", "Series name (optional; a single dash for none)", series)
    series = "" if series == "-" else series
    if series:
        part = q.ask("part", "Part number", part)
        if not part.isdigit():
            raise Stop("An article in a series needs a part number.")
    title = q.ask("title", "Title", f"{series} - Part {int(part)}" if series else words(rest))
    description = q.ask("description", "One sentence about it (optional; the site writes one if you leave it)")
    head = front_matter([
        ("title", quoted(f"{author} - {title}")), ("date", now), ("category", "articles"), ("author", author),
        ("series", quoted(series) if series else ""), ("part", int(part) if series else ""),
        ("description", quoted(description) if description else ""),
    ])
    folder = parts[1] if len(parts) > 2 else slug(author)
    return f"articles/{folder}/{now[:10]}-{base}.md", head + f'\n{{% include pdf.html file="{name}" %}}\n'


def book(q, name, posts, topics, now, files=()):
    base = name.split("/")[-1][:-4]
    author, rest = split_author(base, posts)
    author = q.ask("author", "Author", author)
    if not author:
        raise Stop("A book needs an author.")
    if rest.lower().startswith(slug(author).lower() + "-"):
        rest = rest[len(slug(author)) + 1:]
    title = q.ask("title", "Title", words(rest))
    folder = q.ask("pages_folder", "Folder of page pictures on archive.org (optional)",
                   f"books/{base}" if f"books/{base}/page001.jpg" in files else "").strip("/")
    count = 0
    if folder:
        while f"{folder}/page{count + 1:03d}.jpg" in files:
            count += 1
        if not count:
            raise Stop(f"There is no {folder}/page001.jpg on archive.org.")
        extra = [f for f in files if re.match(re.escape(folder) + r"/page\d+\.jpg$", f)]
        if len(extra) != count:
            raise Stop(f"{folder} has {len(extra)} pages, but page {count + 1:03d} is missing.")
        if q.answers is None:
            print(f"Found {count} pages.")
    description = q.ask("description", "One sentence about it (optional; the site writes one if you leave it)")
    head = front_matter([
        ("title", quoted(f"{author} - {title}")), ("date", now), ("category", "books"), ("author", author),
        ("book_pdf", name), ("book_cbz", f"books/{base}.cbz" if f"books/{base}.cbz" in files else ""),
        ("book_pages_folder", folder), ("book_pages", count or ""),
        ("description", quoted(description) if description else ""),
    ])
    return f"books/{now[:10]}-{base}.md", head + "{% include book.html %}\n"


def chart(q, name, posts, topics, now):
    base = name.split("/")[-1].rsplit(".", 1)[0]
    author, rest = split_author(base, posts)
    title = q.ask("title", "Title", words(rest))
    author = q.ask("author", "Author (optional; a single dash for none)", author)
    author = "" if author == "-" else author
    folders = name.split("/")
    subject = q.ask("subject", "Subject, to group it on the Charts page (optional)", words(folders[1]) if len(folders) > 2 else "")
    scripture = q.ask("scripture", "Main Bible references, with ; between them (optional)")
    description = q.ask("description", "One sentence about it (optional; the site writes one if you leave it)")
    head = front_matter([
        ("title", quoted(f"{author} - {title}" if author else title)), ("date", now), ("category", "charts"),
        ("subject", quoted(subject) if subject else ""), ("author", author), ("chart_file", name),
        ("scripture", quoted(scripture) if scripture else ""),
        ("description", quoted(description) if description else ""),
    ])
    return f"charts/{now[:10]}-{base}.md", head + "{% include chart.html %}\n"


# ---------- Recordings ----------

def natural(text):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", text)]


def item_name(reply):
    found = re.search(r"archive\.org/(?:details|download)/([^/?#]+)", reply)
    return found.group(1) if found else reply.strip()


def track_label(path):
    label = path.split("/")[-1].rsplit(".", 1)[0]
    return DATE.sub("", label).strip() or label


def player(item, path):
    address = f"https://archive.org/download/{item}/{urllib.parse.quote(path, safe='/')}"
    kind = {"mp3": "audio/mpeg", "m4a": "audio/mp4", "ogg": "audio/ogg", "wav": "audio/wav", "flac": "audio/flac"}
    return (f"<p>\n🎵 {html.escape(track_label(path), quote=False)} <br>\n<audio controls preload=\"none\">\n"
            f"  <source src=\"{address}\" type=\"{kind[path.rsplit('.', 1)[1].lower()]}\">\n"
            "  Your browser does not support the audio element.\n</audio>\n</p>\n")


def listing(title, date, key):
    """The page on the Audio page that lists a speaker's messages or a year's conferences."""
    conference = title.endswith("Conference Audio")
    group = f'site.categories["{key}"] | sort: "title"' if conference else f'site.categories.{key} | sort: "date"'
    if not re.match(r"^[a-z]\w*$", key):
        group = group.replace(f"categories.{key}", f'categories["{key}"]')
    return front_matter([("title", quoted(title)), ("date", date), ("category", "audio")]) + f"""
<ul>
  {{% assign conf_posts = {group} | reverse %}}
  {{% for post in conf_posts %}}
    <li>
      <a href="{{{{ post.url | relative_url }}}}">{{{{ post.title }}}}</a>
    </li>
  {{% endfor %}}
</ul>
"""


def recordings(q, posts, now):
    """The page for a set of recordings, plus its listing page when the speaker or year is new."""
    item = item_name(q.ask("item", "archive.org item (its web address or its name)"))
    if not item:
        raise Stop("Which archive.org item are the recordings in?")
    sound = [f for f in item_files(item) if f.lower().endswith(AUDIO_TYPES)]
    if not sound:
        raise Stop(f"No recordings found in the archive.org item {item}.")
    used = {path for post in posts for i, path in post.files if i == item}
    folders = sorted({f.rpartition("/")[0] for f in sound if f not in used}, reverse=True)
    if not folders:
        raise Stop("Every recording in that item already has a page.")
    names = [f or "(not in a folder)" for f in folders]
    folder = folders[q.choose("folder", "Which folder", names)]
    tracks = sorted((f for f in sound if f.rpartition("/")[0] == folder and f not in used), key=natural)

    last = folder.split("/")[-1]
    dated = DATE.match(last) or DATE.match(tracks[0].split("/")[-1])
    date = q.ask("date", "Date it began, as YYYY-MM-DD", dated.group(0).strip(" -_") if dated else "")
    try:
        datetime.date.fromisoformat(date)
    except ValueError:
        raise Stop("The date needs to look like 2027-01-15.")
    kind = q.choose("kind", "What is it", ["Conference or special meetings", "One speaker's messages"])
    existing = [p for p in posts if p.folder == "audio" and "audio" in p.categories]
    speakers = {speaker_key(p.title[:-9]): p.title[:-9] for p in existing if p.title.endswith(" Messages")}
    listed = "\n".join(p.body for p in existing)
    made = []
    title = q.ask("title", "Title", words(DATE.sub("", last)) if last else "")
    if not title:
        raise Stop("It needs a title.")
    labels = " ".join(track_label(t) for t in tracks)
    if kind == 0:
        year = date[:4]
        keys = [f"{year}conference"]
        also = [k for k, who in sorted(speakers.items()) if who.lower() in labels.lower()]
        keys += also
        if also and q.answers is None:
            print("It will also be listed under: " + ", ".join(speakers[k] for k in also))
        place = f"audio/Conferences/{year}-Conference"
        if f'"{keys[0]}"' not in listed:
            made.append((f"audio/Conferences/{year}-01-01-Conference-Audio.md",
                         listing(f"{year} Conference Audio", f"{year}-01-01", keys[0])))
        full = f"{date} - {title}"
    else:
        guess = next((who for who in speakers.values() if who.lower() in (last + " " + labels).lower()), "")
        who = q.ask("speaker", "Speaker", guess)
        if not who:
            raise Stop("Whose messages are they?")
        keys = [speaker_key(who)]
        place = f"audio/Speakers/{slug(who)}"
        if keys[0] not in speakers:
            made.append((f"audio/Speakers/{now[:10]}-{slug(who)}-Messages.md",
                         listing(f"{who} Messages", now[:10], keys[0])))
        title = re.sub(r"^" + re.escape(who) + r"\s*-?\s*", "", title, flags=re.I) or "Messages"
        full = f"{date} - {who} - {title}"
    note = q.ask("note", "A line to show above the recordings (optional)")

    days = []
    for name in tracks:
        found = DATE.match(name.split("/")[-1])
        day = found.group(0).strip(" -_") if found else ""
        if not days or days[-1][0] != day:
            days.append((day, []))
        days[-1][1].append(name)
    show_days = len(days) > 1 and all(day for day, _ in days)
    body = [html.escape(note, quote=False) + "\n"] if note else []
    for number, (_, group) in enumerate(days, 1):
        if show_days:
            body.append(f"## Day {number}\n")
        body.append("".join(player(item, name) for name in group))
    head = front_matter([
        ("title", quoted(full)), ("date", date), ("category", keys[0] if len(keys) == 1 else "[" + ", ".join(keys) + "]"),
    ])
    return [(f"{place}/{date}-{slug(re.sub(DATE, '', full))}.md", head + "\n" + "\n".join(body))] + made


# ---------- Running it ----------

def topics_on_site(repo):
    try:
        info = json.loads((Path(repo) / "_data" / "tract_info.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return sorted({t for row in info.values() for t in row.get("topics", [])})


def run(repo=REPO, answers=None, now=None):
    """Returns the files it wrote."""
    q = Questions(answers)
    now = now or datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    posts = load_posts(repo)
    what = q.choose("what", "What are you adding", ["A tract, article, book or chart", "Recordings"])
    if what == 1:
        pages = recordings(q, posts, now)
    else:
        files = item_files(LIBRARY)
        found = waiting(posts, files)
        if not found:
            raise Stop("Every uploaded tract, article, book and chart already has a page.\n"
                       f"Upload the new file to {LIBRARY} first, inside tracts/, articles/Author-Name/, books/ or charts/.")
        name = found[q.choose("file", "Which file", found)]
        kind = name.split("/")[0]
        topics = topics_on_site(repo)
        if kind == "books":
            pages = [book(q, name, posts, topics, now, files)]
        else:
            pages = [{"tracts": tract, "articles": article, "charts": chart}[kind](q, name, posts, topics, now)]
    written = []
    for place, _ in pages:
        if (Path(repo) / "_posts" / place).exists():
            raise Stop(f"_posts/{place} is already there.")
    for place, text in pages:
        out = Path(repo) / "_posts" / place
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8", newline="\n")
        written.append(out)
    return written


def main():
    print("The Gospel from Gravel Hill: add a new page\n")
    try:
        written = run()
    except Stop as problem:
        print(f"\n{problem}\nNothing was written.")
        return 1
    except Unreachable as problem:
        print(f"\narchive.org could not be reached. Try again in a few minutes.\n{problem}\nNothing was written.")
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nStopped. Nothing was written.")
        return 1
    print("\nMade:")
    for path in written:
        print(f"  {path.relative_to(REPO)}")
    print("\nNext: open it to check the wording, then commit and push it to dev and open a pull request into main.\n"
          "The cover, share picture, search and lists are made when the site is published.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
