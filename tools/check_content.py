#!/usr/bin/env python3
"""
Checks the website's posts for mistakes: missing details, wrong file names, files that
aren't on archive.org, and pages nobody could find.

The Gospel from Gravel Hill - built and maintained by From Gravel Hill Enterprises
https://fromgravelhill.ca/

GitHub runs this on every pull request. To run it yourself, from the repo folder:
    python tools/check_content.py              checks every post's details
    python tools/check_content.py --files      also checks every file on archive.org (slow and thorough)
    python tools/check_content.py --since main checks details everywhere, and files only for posts changed since main

Problems stop a pull request. Notes don't. With --since, a problem in an older post is only a note.
Only the Python standard library is used.
"""

import argparse
import datetime
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from build_catalog import POST_NAME, parse_date
from site_content import CHART_TYPES, LIBRARY, Unreachable, item_files, load_posts

REPO = Path(__file__).resolve().parent.parent
LOCAL = re.compile(r"""['"](/assets/[^'"{}?#]+)['"]""")


def details(post, tract_info, listed, repo):
    """(problems, notes) that can be found without going online."""
    bad, notes = [], []
    name = POST_NAME.match(post.path.name)
    if not name:
        return ["The file name should look like 2027-01-15-Name.md"], notes
    if not post.title:
        bad.append("There is no title: line, or the lines between the --- marks can't be read")
    if post.fm.get("layout") not in ("post", "redirect"):
        bad.append("It needs the line  layout: post")
    if post.redirect:
        if not post.fm.get("redirect_url"):
            bad.append("A redirect needs a redirect_url: line")
        return bad, notes
    when = parse_date(post.fm.get("date"), None)
    if post.fm.get("date") and when is None:
        bad.append("The date: line should look like 2027-01-15 09:00")
    elif when and when > datetime.datetime.now() + datetime.timedelta(hours=1):
        notes.append(f"It is dated {when:%Y-%m-%d %H:%M}, so it won't show until the site is published after that")
    if not post.categories:
        bad.append("There is no category: line")
    if post.kind and post.kind != "audio" and post.kind not in post.categories:
        bad.append(f"It is in _posts/{post.kind}, so it needs  category: {post.kind}")

    if post.kind == "tracts":
        if not post.title.startswith("Tract - "):
            bad.append('A tract\'s title starts with "Tract - "')
        info = tract_info.get(f"/{when or datetime.datetime(int(name[1]), int(name[2]), int(name[3])):%Y/%m/%d}/{post.fm.get('slug') or name[4]}/", {})
        missing = [k for k in ("topics", "description") if not (post.fm.get(k) or info.get(k))]
        if missing:
            notes.append("It has no " + ", ".join(missing) + " yet")
    if post.kind == "articles":
        author = str(post.fm.get("author") or "")
        if not author:
            bad.append("An article needs an author: line")
        elif not post.title.startswith(author + " - "):
            notes.append(f'The title usually starts with "{author} - "')
        if post.fm.get("series") and not isinstance(post.fm.get("part"), int):
            bad.append("An article in a series needs a part: number")
    if post.kind in ("tracts", "articles") and not post.main_file and "pdf.html" not in post.body:
        bad.append('It has no PDF line:  {% include pdf.html file="..." %}')
    if post.kind == "books":
        if not post.fm.get("author"):
            bad.append("A book needs an author: line")
        if not post.main_file:
            bad.append("A book needs a book_pdf: line")
        if "include book.html" not in post.body:
            bad.append("It needs the line  {% include book.html %}")
        if bool(post.fm.get("book_pages_folder")) != isinstance(post.fm.get("book_pages"), int):
            bad.append("book_pages_folder: and book_pages: go together")
    if post.kind == "charts":
        if not post.main_file:
            bad.append("A chart needs a chart_file: line")
        elif not post.main_file.lower().endswith(CHART_TYPES):
            bad.append("chart_file: should be a PDF or a picture (.jpg .png .webp .gif)")
        if "include chart.html" not in post.body:
            bad.append("It needs the line  {% include chart.html %}")
    if post.kind == "audio":
        if "audio" not in post.categories and not any(c in listed for c in post.categories):
            bad.append("No page lists it. Its category needs a speaker or conference page on the Audio page")
        if re.search(r"<audio(?![^>]*preload=\"none\")", post.body):
            notes.append('Write  <audio controls preload="none">  so recordings only download when played')
    if post.fm.get("image") and not (Path(repo) / "assets" / "img" / str(post.fm["image"])).exists():
        bad.append(f"The picture assets/img/{post.fm['image']} isn't in the repo")
    for used in set(LOCAL.findall(post.body)):
        if not (Path(repo) / used.lstrip("/")).exists():
            bad.append(f"{used} isn't in the repo")
    return bad, notes


def online(post):
    """(problems, notes) about the post's files on archive.org."""
    bad, notes = [], []
    for item, path in post.files:
        try:
            files = item_files(item)
        except Unreachable:
            notes.append(f"archive.org could not be reached, so {path} was not checked")
            continue
        if not files:
            bad.append(f"There is no archive.org item called {item}")
        elif path not in files:
            near = next((f for f in files if f.lower() == path.lower()), "")
            bad.append(f"{path} isn't in the archive.org item {item}" +
                       (f". It is there as {near}: capital letters must match" if near else ""))
    folder, count = post.fm.get("book_pages_folder"), post.fm.get("book_pages")
    if post.kind == "books" and folder and isinstance(count, int):
        try:
            files = item_files(LIBRARY)
            gone = [n for n in range(1, count + 1) if f"{folder}/page{n:03d}.jpg" not in files]
            if gone:
                bad.append(f"{len(gone)} of the book's {count} pages aren't in {folder} on archive.org, starting with page {gone[0]}")
            elif f"{folder}/page{count + 1:03d}.jpg" in files:
                notes.append(f"There are more than {count} pages in {folder}")
        except Unreachable:
            notes.append("archive.org could not be reached, so the book's pages were not checked")
    return bad, notes


def changed_since(repo, base):
    out = subprocess.run(["git", "-C", str(repo), "diff", "--name-only", "-z", "--diff-filter=d", base, "--", "_posts"],
                         capture_output=True, text=True, encoding="utf-8")
    if out.returncode:
        raise SystemExit(f"Can't compare with {base}: {out.stderr.strip()}")
    names = set(filter(None, out.stdout.split("\0")))
    new = subprocess.run(["git", "-C", str(repo), "ls-files", "-z", "--others", "--exclude-standard", "_posts"],
                         capture_output=True, text=True, encoding="utf-8")
    return names | set(filter(None, new.stdout.split("\0")))


def check(repo=REPO, since="", files=False):
    """{post name: (problems, notes)}, and the names of the posts whose problems count."""
    posts = load_posts(repo)
    try:
        tract_info = json.loads((Path(repo) / "_data" / "tract_info.json").read_text(encoding="utf-8"))
        broken = ""
    except ValueError as problem:
        tract_info, broken = {}, str(problem)
    except OSError:
        tract_info, broken = {}, ""
    listed = set()
    for post in posts:
        if "audio" in post.categories:
            listed |= {(a or b).lower() for a, b in re.findall(r'site\.categories(?:\.(\w+)|\["([^"]+)"\])', post.body)}
    changed = changed_since(repo, since) if since else {p.name for p in posts}
    results, addresses = {}, {}
    if broken:
        results["_data/tract_info.json"] = ([f"The file can't be read: {broken}"], [])
        changed = changed | {"_data/tract_info.json"}
    for post in posts:
        bad, notes = details(post, tract_info, listed, repo)
        match = POST_NAME.match(post.path.name)
        if match:
            when = parse_date(post.fm.get("date"), None)
            day = f"{when:%Y-%m-%d}" if when else "-".join(match.groups()[:3])
            address = (day, str(post.fm.get("slug") or match.group(4)))
            if address in addresses:
                bad.append(f"It has the same web address as {addresses[address]}")
            addresses[address] = post.name
        if (files or since) and post.name in changed and not post.redirect:
            more_bad, more_notes = online(post)
            bad += more_bad
            notes += more_notes
        if bad or notes:
            results[post.name] = (bad, notes)
    return results, changed


def main(argv=None):
    options = argparse.ArgumentParser(description="Checks the website's posts.")
    options.add_argument("--since", default="")
    options.add_argument("--files", action="store_true")
    args = options.parse_args(argv)
    results, changed = check(REPO, args.since, args.files)
    github = os.environ.get("GITHUB_ACTIONS") == "true"
    problems = shown = 0
    for name, (bad, notes) in results.items():
        counts = name in changed
        if args.since and not counts and not bad:
            continue
        for text in bad:
            problems += counts
            shown += 1
            word = "error" if counts else "warning"
            print(f"::{word} file={name}::{text}" if github else f"{'PROBLEM' if counts else 'older post'}  {name}\n    {text}")
        for text in notes if counts else []:
            shown += 1
            print(f"::warning file={name}::{text}" if github else f"note     {name}\n    {text}")
    print(f"{problems} to fix, {shown - problems} to note." if shown else "Everything looks right.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
