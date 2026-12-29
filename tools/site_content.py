"""
Shared by the scripts in this folder: reads the website's posts, and asks the
Internet Archive which files are there.

Only the Python standard library is used.
Built and maintained by From Gravel Hill Enterprises - https://fromgravelhill.ca/
"""

import json
import os
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from build_catalog import KNOWN_LANGUAGES, POST_NAME, as_list, parse_date, parse_front_matter, read_text

# The tests set GOSPEL_ARCHIVE to a pretend archive on the same computer.
ARCHIVE = os.environ.get("GOSPEL_ARCHIVE", "https://archive.org").rstrip("/")
LIBRARY = "gospel-from-gravel-hill-library"
PAUSE = float(os.environ.get("GOSPEL_PAUSE", "1"))        # seconds between requests, to go easy on the site
CHART_TYPES = (".pdf", ".jpg", ".jpeg", ".png", ".webp", ".gif")

PDF_INCLUDE = re.compile(r'\{%-?\s*include\s+pdf\.html\s+file="([^"]+)"')
AUDIO_SRC = re.compile(r'(?:src|href)="(?:https?://(?:www\.)?archive\.org/download/|\{\{\s*site\.archive_url\s*\}\}/)([^"]+)"')


class Unreachable(Exception):
    """The Internet Archive could not be reached. This says nothing about the file."""


class Missing(Exception):
    """The Internet Archive answered, and the file is not there."""


def fetch(url, tries=3, timeout=120):
    """The bytes at an address. Raises Missing or Unreachable."""
    request = urllib.request.Request(url, headers={"User-Agent": "gospel.fromgravelhill.ca site tools"})
    for attempt in range(1, tries + 1):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as answer:
                data = answer.read()
            time.sleep(PAUSE)
            return data
        except urllib.error.HTTPError as problem:
            if problem.code in (403, 404):
                raise Missing(url)
            reason = f"error {problem.code}"
        except (OSError, ValueError) as problem:
            reason = str(problem)
        if attempt < tries:
            time.sleep(PAUSE * 5 * attempt)
    raise Unreachable(f"{url} ({reason})")


def download_url(item, path):
    return f"{ARCHIVE}/download/{item}/{urllib.parse.quote(path, safe='/')}"


_items = {}


def item_files(item):
    """Every file uploaded to an archive.org item, as {name: size}. One request for the whole item."""
    if item not in _items:
        try:
            data = json.loads(fetch(f"{ARCHIVE}/metadata/{item}/files"))
        except Missing:
            data = {}
        except ValueError:
            raise Unreachable(f"archive.org sent an unreadable list for {item}")
        rows = data.get("result") if isinstance(data, dict) else None
        _items[item] = {
            row["name"]: int(row.get("size") or 0) for row in rows or []
            if row.get("source") == "original" and not row["name"].startswith("history/")
        }
    return _items[item]


class Post:
    """One post: what kind of page it is, its details, and the files it uses."""

    def __init__(self, repo, path):
        self.path = Path(path)
        self.name = self.path.relative_to(repo).as_posix()
        self.text = read_text(str(path))
        self.fm, self.body = parse_front_matter(self.text)
        self.title = str(self.fm.get("title") or "")
        self.redirect = self.fm.get("layout") == "redirect"
        self.categories = [c.lower() for c in as_list(self.fm.get("category")) + as_list(self.fm.get("categories"))]
        self.folder = self.path.relative_to(Path(repo) / "_posts").parts[0]
        self.kind = self.folder if self.folder in ("tracts", "articles", "books", "charts", "audio") else ""

    @property
    def main_file(self):
        """The PDF or chart this page is about, as a path inside the library item. Blank if none."""
        if self.kind == "charts":
            return str(self.fm.get("chart_file") or "")
        if self.kind == "books":
            return str(self.fm.get("book_pdf") or "")
        found = PDF_INCLUDE.search(self.body)
        return found.group(1) if found else ""

    @property
    def files(self):
        """Every file on archive.org the page uses, as (item, path)."""
        found = [(LIBRARY, self.main_file)] if self.main_file else []
        found += [(LIBRARY, f) for f in PDF_INCLUDE.findall(self.body)]
        if self.fm.get("book_cbz"):
            found.append((LIBRARY, str(self.fm["book_cbz"])))
        for extra in self.fm.get("book_files") or []:
            if isinstance(extra, dict) and extra.get("file"):
                found.append((LIBRARY, str(extra["file"])))
        for match in AUDIO_SRC.finditer(self.body):
            path = urllib.parse.unquote(match.group(1).replace("&amp;", "&"))
            if "archive.org/download/" in match.group(0):
                item, _, path = path.partition("/")
            else:
                item = LIBRARY
            if path:
                found.append((item, path))
        return list(dict.fromkeys(found))


def load_posts(repo):
    return [Post(repo, p) for p in sorted((Path(repo) / "_posts").rglob("*.md"))]


def slug(text):
    """"Who's There?" -> "Whos-There", the way the site names its files."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"['\u2019`]", "", text).replace("&", " and ")
    return re.sub(r"[^A-Za-z0-9.]+", "-", text).strip("-.")


def cover_path(repo, main_file):
    return Path(repo) / "assets" / "covers" / (os.path.splitext(main_file)[0] + ".jpg")
