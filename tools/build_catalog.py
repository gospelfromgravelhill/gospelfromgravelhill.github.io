#!/usr/bin/env python3
"""
Builds catalog.json for The Gospel from Gravel Hill app.

Reads the website's source files (the gospelfromgravelhill.github.io repo)
and writes one JSON file listing every tract, article, book and audio
message, with links to the PDFs, covers and recordings.

Usage:
    python3 tools/build_catalog.py <path-to-website-repo> <output.json>

Only the Python standard library is used, so it runs on any GitHub runner
without installing anything.

Built and maintained by From Gravel Hill Enterprises - https://fromgravelhill.ca/
"""

import datetime as _dt
import html
import json
import os
import re
import subprocess
import sys
import urllib.parse

CATALOG_FORMAT = 1

KNOWN_LANGUAGES = [
    "Ukrainian and English", "Spanish", "Ukrainian", "Tagalog", "Vietnamese",
    "French", "Arabic", "Hindi", "Portuguese", "German", "Russian", "Chinese",
    "Korean", "Inuktitut",
]


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

def read_text(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def parse_scalar(value):
    value = value.strip()
    if value == "":
        return ""
    if value[0] in "\"'" and value[-1] == value[0] and len(value) >= 2:
        inner = value[1:-1]
        if value[0] == '"':
            inner = inner.replace('\\"', '"').replace("\\\\", "\\")
        else:
            inner = inner.replace("''", "'")
        return inner
    if value.startswith("[") and value.endswith("]"):
        return [parse_scalar(v) for v in value[1:-1].split(",") if v.strip()]
    if value in ("true", "True"):
        return True
    if value in ("false", "False"):
        return False
    if re.fullmatch(r"-?\d+", value):
        return int(value)
    # strip trailing comments
    if " #" in value:
        value = value.split(" #", 1)[0].strip()
    return value


def parse_front_matter(text):
    """Very small YAML reader, enough for the site's post front matter."""
    match = re.match(r"\ufeff?---\s*\n(.*?)\n---\s*(?:\n|$)", text, re.S)
    if not match:
        return {}, text
    lines = match.group(1).splitlines()
    body = text[match.end():]
    data = {}
    key = None
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        top = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if top and not line.startswith(" "):
            key, value = top.group(1), top.group(2)
            if value.strip() == "":
                # block list follows (e.g. book_files)
                items = []
                i += 1
                current = None
                while i < len(lines) and (lines[i].startswith(" ") or lines[i].startswith("-")):
                    sub = lines[i].strip()
                    if sub.startswith("- "):
                        sub = sub[2:]
                        kv = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", sub)
                        if kv:
                            current = {kv.group(1): parse_scalar(kv.group(2))}
                            items.append(current)
                        else:
                            current = None
                            items.append(parse_scalar(sub))
                    else:
                        kv = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", sub)
                        if kv and isinstance(current, dict):
                            current[kv.group(1)] = parse_scalar(kv.group(2))
                    i += 1
                data[key] = items
                continue
            data[key] = parse_scalar(value)
        i += 1
    return data, body


def as_list(value):
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    return [p for p in re.split(r"[\s,]+", str(value).strip()) if p]


def parse_date(value, fallback):
    if isinstance(value, str):
        m = re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T](\d{1,2}):(\d{2})(?::(\d{2}))?)?", value.strip())
        if m:
            y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
            hh = int(m.group(4) or 0)
            mm = int(m.group(5) or 0)
            ss = int(m.group(6) or 0)
            return _dt.datetime(y, mo, d, hh, mm, ss)
    return fallback


def strip_tags(text):
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return text


def markdown_links_to_text(text):
    return re.sub(r"\[([^\]]+)\]\((?:[^)]+)\)", r"\1", text)


def clean_label(text):
    text = strip_tags(text)
    text = markdown_links_to_text(text)
    text = text.replace("\u266a", " ").replace("\U0001F3B5", " ").replace("\U0001F3B6", " ")
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\s*\n\s*", "\n", text).strip()
    return text


def last_line(text):
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    return lines[-1] if lines else ""


class Site:
    def __init__(self, root):
        self.root = root
        cfg, _ = parse_front_matter("---\n" + read_text(os.path.join(root, "_config.yml")) + "\n---\n")
        self.url = str(cfg.get("url") or "https://gospel.fromgravelhill.ca").rstrip("/")
        self.archive_url = str(cfg.get("archive_url") or "").rstrip("/")
        self.title = str(cfg.get("title") or "The Gospel from Gravel Hill")
        self.subtitle = str(cfg.get("subtitle") or "")
        self.email = ""
        social = re.search(r"^\s+email:\s*\"?([^\"\n]+)\"?", read_text(os.path.join(root, "_config.yml")), re.M)
        if social:
            self.email = social.group(1).strip()
        self.static_files = set()
        for base, _dirs, files in os.walk(os.path.join(root, "assets")):
            for f in files:
                rel = os.path.relpath(os.path.join(base, f), root).replace(os.sep, "/")
                self.static_files.add("/" + rel)

    def absolute(self, path):
        if re.match(r"^[a-z]+://", path):
            return path
        if not path.startswith("/"):
            path = "/" + path
        return self.url + urllib.parse.quote(path, safe="/%:&?=+#,;@!$'()*~")

    def resolve_liquid(self, text):
        text = text.replace("{{ site.archive_url }}", self.archive_url)
        text = text.replace("{{site.archive_url}}", self.archive_url)
        text = re.sub(r"\{\{\s*'([^']+)'\s*\|\s*(?:relative_url|absolute_url)\s*\}\}",
                      lambda m: self.absolute(m.group(1)), text)
        text = re.sub(r"\{\{\s*\"([^\"]+)\"\s*\|\s*(?:relative_url|absolute_url)\s*\}\}",
                      lambda m: self.absolute(m.group(1)), text)
        return text

    def archive_file_url(self, file_path):
        return self.archive_url + "/" + file_path.lstrip("/")

    def cover_for_archive_file(self, file_path):
        """Same rule as _includes/pdf.html: local cover first, else archive.org page 1."""
        parts = file_path.strip("/").split("/")
        base = re.sub(r"\.pdf$", "", parts[-1], flags=re.I)
        folder = "/".join(parts[:-1])
        local = "/assets/covers/" + (folder + "/" if folder else "") + base + ".jpg"
        if local in self.static_files:
            return self.absolute(local)
        return (self.archive_url + "/" + (folder + "/" if folder else "") + base + "_jp2.zip/"
                + base + "_jp2%2F" + base + "_0000.jp2&ext=jpg")


# --------------------------------------------------------------------------
# Posts
# --------------------------------------------------------------------------

POST_NAME = re.compile(r"^(\d{4})-(\d{2})-(\d{2})-(.+)\.(md|markdown|html)$")


class Post:
    def __init__(self, site, path):
        self.path = path
        name = os.path.basename(path)
        m = POST_NAME.match(name)
        if not m:
            raise ValueError("not a post file: " + path)
        try:
            file_date = _dt.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            self.bad_file_date = False
        except ValueError:
            file_date = _dt.datetime(int(m.group(1)), 1, 1)
            self.bad_file_date = True
        self.file_slug = m.group(4)
        text = read_text(path)
        self.fm, self.body = parse_front_matter(text)
        self.title = str(self.fm.get("title") or self.file_slug.replace("-", " "))
        self.date = parse_date(self.fm.get("date"), file_date)
        self.layout = str(self.fm.get("layout") or "post")
        cats = as_list(self.fm.get("category")) + as_list(self.fm.get("categories"))
        self.categories = [c.lower() for c in cats]
        slug = str(self.fm.get("slug") or self.file_slug)
        self.url_path = "/%04d/%02d/%02d/%s/" % (self.date.year, self.date.month, self.date.day, slug)
        self.url = site.url + self.url_path
        self.id = self.url_path.strip("/")
        self.body = site.resolve_liquid(self.body)

    @property
    def iso_date(self):
        return self.date.strftime("%Y-%m-%d")

    @property
    def sort_key(self):
        return self.date.strftime("%Y%m%d%H%M%S")


def load_posts(site):
    posts = []
    for base, _dirs, files in os.walk(os.path.join(site.root, "_posts")):
        for f in sorted(files):
            if not POST_NAME.match(f):
                continue
            try:
                post = Post(site, os.path.join(base, f))
            except Exception as exc:  # keep going; report at the end
                print("warning: skipped %s (%s)" % (f, exc), file=sys.stderr)
                continue
            if post.fm.get("published") is False:
                continue
            posts.append(post)
    return posts


PDF_INCLUDE = re.compile(r"\{%-?\s*include\s+pdf\.html\s+(.*?)-?%\}", re.S)
INCLUDE_ARG = re.compile(r"(\w+)\s*=\s*\"([^\"]*)\"")


def pdf_of(site, post):
    m = PDF_INCLUDE.search(post.body)
    if not m:
        return None, None
    args = dict(INCLUDE_ARG.findall(m.group(1)))
    if "url" in args:
        return args["url"], None
    if "file" in args:
        return site.archive_file_url(args["file"]), site.cover_for_archive_file(args["file"])
    return None, None


def tract_details(post):
    raw = post.title
    if raw.startswith("Tract - "):
        raw = raw[len("Tract - "):]
    raw = raw.strip()
    language = post.fm.get("language")
    title = raw
    if not language:
        language = "English"
        for lang in KNOWN_LANGUAGES:
            suffix = " (%s)" % lang
            if raw.endswith(suffix):
                language = lang
                title = raw[: -len(suffix)].strip()
                break
    else:
        title = raw.replace(" (%s)" % language, "").strip()
    fmt = post.fm.get("format")
    if not fmt:
        lower = raw.lower()
        if "booklet" in lower:
            fmt = "Booklet"
        elif " card" in lower or "card " in lower:
            fmt = "Card"
        else:
            fmt = "Tract"
    return title, str(language), str(fmt)


def strip_author_prefix(title, author):
    if author and title.startswith(author):
        rest = title[len(author):].strip()
        if rest.startswith("-"):
            return rest[1:].strip()
    return title


# --------------------------------------------------------------------------
# Audio
# --------------------------------------------------------------------------

TOKEN = re.compile(
    r"(?P<heading><h([1-6])[^>]*>(?P<htext>.*?)</h\2>)"
    r"|(?P<mdheading>^#{1,6}[ \t]+(?P<mdtext>[^\n]+)$)"
    r"|(?P<source><source[^>]*\bsrc=\"(?P<src>[^\"]+)\"[^>]*>)"
    r"|(?P<option><option[^>]*\bvalue=\"(?P<oval>[^\"]+)\"[^>]*>(?P<otext>.*?)</option>)"
    r"|(?P<optgroup><optgroup[^>]*\blabel=\"(?P<oglabel>[^\"]+)\"[^>]*>)"
    r"|(?P<img><img[^>]*\bsrc=\"(?P<isrc>[^\"]+)\"[^>]*>)",
    re.S | re.I | re.M,
)

AUDIO_EXT = re.compile(r"\.(mp3|m4a|ogg|oga|opus|wav|aac|flac)(?:$|[?#])", re.I)


def fix_url(site, url):
    url = html.unescape(url.strip())
    # two posts on the site have a stray letter before https://
    url = re.sub(r"^[a-z](https?://)", r"\1", url)
    if url.startswith("/"):
        url = site.absolute(url)
    return url


def parse_media(site, body):
    """Returns (intro_text, tracks, images) for a post body."""
    tracks = []
    images = []
    section = ""
    intro = None
    pos = 0
    pending_text = ""
    for m in TOKEN.finditer(body):
        between = body[pos:m.start()]
        pos = m.end()
        if intro is None and (m.group("source") or m.group("option")):
            intro = body[: m.start()]
        if m.group("heading") or m.group("mdheading"):
            section = clean_label(m.group("htext") or m.group("mdtext") or "")
            pending_text = ""
            continue
        if m.group("optgroup"):
            section = clean_label(m.group("oglabel"))
            continue
        if m.group("img"):
            src = fix_url(site, m.group("isrc"))
            if src.startswith("http"):
                images.append(src)
            continue
        pending_text += between
        if m.group("source"):
            url = fix_url(site, m.group("src"))
            if not AUDIO_EXT.search(url):
                continue
            label = last_line(clean_label(re.sub(r"<audio[^>]*>", " ", pending_text, flags=re.I)))
            pending_text = ""
        else:
            url = fix_url(site, m.group("oval"))
            if not AUDIO_EXT.search(url):
                continue
            label = clean_label(m.group("otext"))
            pending_text = ""
        if not label:
            name = urllib.parse.unquote(url.rsplit("/", 1)[-1])
            label = re.sub(r"\.[A-Za-z0-9]+$", "", name)
        track = {"title": label, "url": url}
        if section:
            track["section"] = section
        tracks.append(track)
    if intro is None:
        intro = body
    intro_text = clean_label(re.sub(r"\{%.*?%\}", " ", intro, flags=re.S))
    intro_text = re.sub(r"(?m)^#{1,6}\s+", "", intro_text)
    intro_text = re.sub(r"\n{2,}", "\n", intro_text).strip()
    if tracks:
        lines = [l for l in intro_text.split("\n") if l.strip()]
        drop = {tracks[0]["title"], tracks[0].get("section", "")}
        while lines and lines[-1].strip() in drop:
            lines.pop()
        intro_text = "\n".join(lines).strip()
    if len(intro_text) > 1500:
        intro_text = intro_text[:1500].rsplit(" ", 1)[0] + "…"
    return intro_text, tracks, images


GROUP_KEY = re.compile(r"site\.categories(?:\.([\w-]+)|\[\s*[\"']([^\"']+)[\"']\s*\])")
GROUP_SORT = re.compile(r"sort:\s*[\"'](\w+)[\"'](\s*\|\s*reverse)?")


# --------------------------------------------------------------------------
# Pages (About, Privacy)
# --------------------------------------------------------------------------

def markdown_blocks(site, text):
    """Turns a simple Markdown/HTML page into blocks the app can show."""
    text = re.sub(r"\{%.*?%\}", "", text, flags=re.S)
    text = re.sub(r"\{\{.*?\}\}", "", text, flags=re.S)
    text = re.sub(r"<script.*?</script>", "", text, flags=re.S | re.I)
    text = re.sub(r"<form.*?</form>", "", text, flags=re.S | re.I)
    text = re.sub(r"<(?:BR|br)\s*/?>", "\n", text)
    blocks = []
    for chunk in re.split(r"\n\s*\n", text):
        chunk = chunk.strip()
        if not chunk:
            continue
        if re.fullmatch(r"-{3,}|\*{3,}|<hr\s*/?>", chunk):
            blocks.append({"type": "rule"})
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", chunk)
        if m:
            blocks.append({"type": "heading", "text": clean_inline(m.group(2))})
            continue
        m = re.match(r"^<h[1-6][^>]*>(.*?)</h[1-6]>$", chunk, re.S | re.I)
        if m:
            blocks.append({"type": "heading", "text": clean_inline(m.group(1))})
            continue
        if "text-align:center" in chunk.replace(" ", "") or chunk.startswith(">"):
            blocks.append({"type": "quote", "text": clean_inline(re.sub(r"^>\s?", "", chunk, flags=re.M))})
            continue
        lines = chunk.split("\n")
        if all(re.match(r"^\s*(\d+\.|[-*])\s+", l) for l in lines if l.strip()):
            for l in lines:
                if l.strip():
                    blocks.append({"type": "item", "text": clean_inline(re.sub(r"^\s*(\d+\.|[-*])\s+", "", l))})
            continue
        blocks.append({"type": "paragraph", "text": clean_inline(chunk)})
    return [b for b in blocks if b.get("type") == "rule" or b.get("text")]


def clean_inline(text):
    """Keeps **bold**, *italic* and [links](url); removes other markup."""
    text = re.sub(r"<(strong|b)>(.*?)</\1>", r"**\2**", text, flags=re.S | re.I)
    text = re.sub(r"<(em|i)>(.*?)</\1>", r"*\2*", text, flags=re.S | re.I)
    text = re.sub(r"<a [^>]*href=\"([^\"]+)\"[^>]*>(.*?)</a>", r"[\2](\1)", text, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    return text.strip()


# --------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------

def build(site_root):
    site = Site(site_root)
    posts = [p for p in load_posts(site)]
    warnings = ["file name has an impossible date (front matter date used): " + p.path
                for p in posts if p.bad_file_date]

    tracts, articles, books, charts, sessions, groups = [], [], [], [], [], []
    session_by_id = {}

    # Topics, Scripture and descriptions for tracts, made from the tract tracker
    # (keyed by the tract's address, e.g. "/2026/11/14/Tract-3-Things/").
    tract_info = {}
    info_path = os.path.join(site_root, "_data", "tract_info.json")
    if os.path.exists(info_path):
        try:
            tract_info = json.loads(read_text(info_path))
        except ValueError as err:
            warnings.append("_data/tract_info.json could not be read: %s" % err)

    for post in posts:
        cats = post.categories
        if "tracts" in cats:
            if post.layout == "redirect":
                continue
            pdf, cover = pdf_of(site, post)
            if not pdf:
                warnings.append("tract without PDF: " + post.path)
                continue
            title, language, fmt = tract_details(post)
            item = {
                "id": post.id, "title": title, "language": language, "format": fmt,
                "date": post.iso_date, "sort": post.sort_key, "url": post.url, "pdf": pdf,
            }
            if cover:
                item["cover"] = cover
            if post.fm.get("author"):
                item["author"] = str(post.fm["author"])
            if post.fm.get("cover_crop"):
                item["coverCrop"] = str(post.fm["cover_crop"])
            info = tract_info.get("/" + post.id + "/", {})
            topics = post.fm.get("topics") or info.get("topics") or []
            if isinstance(topics, str):
                topics = [topics]
            if topics:
                item["topics"] = [str(t) for t in topics]
            for key in ("scripture", "description"):
                value = post.fm.get(key) or info.get(key)
                if value:
                    item[key] = str(value)
            tracts.append(item)
        elif "articles" in cats:
            if post.layout == "redirect":
                continue
            pdf, cover = pdf_of(site, post)
            if not pdf:
                warnings.append("article without PDF: " + post.path)
                continue
            author = str(post.fm.get("author") or "")
            item = {
                "id": post.id, "title": strip_author_prefix(post.title, author), "author": author,
                "date": post.iso_date, "sort": post.sort_key, "url": post.url, "pdf": pdf,
            }
            if cover:
                item["cover"] = cover
            if post.fm.get("series"):
                item["series"] = str(post.fm["series"])
                try:
                    item["part"] = int(post.fm.get("part"))
                except (TypeError, ValueError):
                    pass
            if post.fm.get("cover_crop"):
                item["coverCrop"] = str(post.fm["cover_crop"])
            articles.append(item)
        elif "charts" in cats:
            if post.layout == "redirect":
                continue
            chart = str(post.fm.get("chart_file") or "")
            if not chart:
                warnings.append("chart without chart_file: " + post.path)
                continue
            author = str(post.fm.get("author") or "")
            item = {
                "id": post.id, "title": strip_author_prefix(post.title, author), "author": author,
                "date": post.iso_date, "sort": post.sort_key, "url": post.url,
                "file": site.archive_file_url(chart),
                "kind": "pdf" if chart.lower().endswith(".pdf") else "image",
            }
            cover = "/assets/covers/" + os.path.splitext(chart)[0] + ".jpg"
            if cover in site.static_files:
                item["cover"] = site.absolute(cover)
            folders = chart.split("/")
            subject = str(post.fm.get("subject") or (folders[1].replace("-", " ") if len(folders) > 2 else ""))
            if subject:
                item["subject"] = subject
            for key in ("scripture", "description"):
                if post.fm.get(key):
                    item[key] = str(post.fm[key])
            charts.append(item)
        elif "books" in cats:
            fm = post.fm
            bits = post.title.split(" - ", 1)
            author = str(fm.get("author") or (bits[0] if len(bits) > 1 else ""))
            title = bits[1].strip() if len(bits) > 1 else post.title
            item = {"id": post.id, "title": title, "author": author, "date": post.iso_date,
                    "sort": post.sort_key, "url": post.url}
            if fm.get("book_pdf"):
                item["pdf"] = site.archive_file_url(str(fm["book_pdf"]))
                item["pdfLabel"] = str(fm.get("book_pdf_label") or "")
                item["cover"] = site.cover_for_archive_file(str(fm["book_pdf"]))
            extra = []
            for f in fm.get("book_files") or []:
                if isinstance(f, dict) and f.get("file"):
                    extra.append({"label": str(f.get("label") or "PDF"), "url": site.archive_file_url(str(f["file"]))})
            if extra:
                item["files"] = extra
            if fm.get("book_pages_folder") and fm.get("book_pages"):
                item["pages"] = int(fm["book_pages"])
            _intro, tracks, _imgs = parse_media(site, post.body)
            if tracks:
                item["tracks"] = tracks
            if "pdf" not in item:
                warnings.append("book without PDF: " + post.path)
                continue
            books.append(item)
        else:
            # Audio: index posts ("category: audio") and message posts.
            if "audio" in cats and GROUP_KEY.search(post.body):
                gm = GROUP_KEY.search(post.body)
                key = (gm.group(1) or gm.group(2)).lower()
                sm = GROUP_SORT.search(post.body)
                kind = "conference" if "conference audio" in post.title.lower() else "speaker"
                groups.append({
                    "id": post.id, "title": post.title, "kind": kind, "key": key,
                    "date": post.iso_date, "sort": post.sort_key, "url": post.url,
                    "order": (sm.group(1) if sm else "date") + ("-desc" if (sm and sm.group(2)) else "-asc"),
                })
                continue
            intro, tracks, images = parse_media(site, post.body)
            if post.layout == "redirect":
                ext = str(post.fm.get("redirect_url") or "")
                if not ext:
                    continue
                session = {"id": post.id, "title": post.title, "date": post.iso_date, "sort": post.sort_key,
                           "url": post.url, "external": ext, "keys": cats, "tracks": []}
            elif tracks:
                session = {"id": post.id, "title": post.title, "date": post.iso_date, "sort": post.sort_key,
                           "url": post.url, "keys": cats, "tracks": tracks}
                if intro:
                    session["intro"] = intro
                if images:
                    session["images"] = images
            else:
                if "audio" in cats:
                    warnings.append("audio post with no recordings: " + post.path)
                continue
            if "audio" in cats:
                # A message post that is itself listed on the Audio page.
                kind = "conference" if "conference audio" in post.title.lower() else "speaker"
                groups.append({"id": post.id + "#group", "title": post.title, "kind": kind,
                               "key": "__self__" + post.id, "date": post.iso_date, "sort": post.sort_key,
                               "url": post.url, "order": "date-asc"})
                session["keys"] = session["keys"] + ["__self__" + post.id]
            sessions.append(session)
            session_by_id[session["id"]] = session

    # Fill each group with its sessions, in the order the site uses.
    for g in groups:
        members = [s for s in sessions if g["key"] in s["keys"]]
        field, direction = g["order"].split("-")
        if field == "title":
            members.sort(key=lambda s: s["title"].lower())
        else:
            members.sort(key=lambda s: s["sort"])
        if direction == "desc":
            members.reverse()
        g["sessions"] = [s["id"] for s in members]
        if not members:
            warnings.append("audio group with no messages: " + g["title"])
        del g["key"]
        del g["order"]

    used = {sid for g in groups for sid in g["sessions"]}
    orphans = [s for s in sessions if s["id"] not in used]
    for s in sessions:
        del s["keys"]

    tracts.sort(key=lambda t: t["title"].lower())
    articles.sort(key=lambda a: a["sort"], reverse=True)
    books.sort(key=lambda b: b["title"].lower())
    charts.sort(key=lambda c: c["sort"], reverse=True)
    groups.sort(key=lambda g: g["title"].lower())

    recent = []
    for kind, items in (("tract", tracts), ("article", articles), ("book", books), ("audio", sessions)):
        for it in items:
            recent.append((it["sort"], kind, it["id"]))
    recent.sort(reverse=True)

    pages = []
    for name, page_id in (("about.md", "about"), ("privacy.md", "privacy")):
        path = os.path.join(site.root, name)
        if os.path.exists(path):
            fm, body = parse_front_matter(read_text(path))
            pages.append({"id": page_id, "title": str(fm.get("title") or page_id.title()),
                          "url": site.url + "/" + page_id + "/", "blocks": markdown_blocks(site, body)})

    commit = ""
    try:
        commit = subprocess.check_output(["git", "-C", site.root, "rev-parse", "--short", "HEAD"],
                                         stderr=subprocess.DEVNULL, text=True).strip()
    except Exception:
        pass

    catalog = {
        "format": CATALOG_FORMAT,
        "generated": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": commit,
        "site": {"title": site.title, "subtitle": site.subtitle, "url": site.url,
                 "email": site.email, "contact": site.url + "/contact/"},
        "tracts": tracts,
        "articles": articles,
        "books": books,
        "charts": charts,
        "audioGroups": groups,
        "audioSessions": sessions,
        "recent": [{"kind": k, "id": i} for _s, k, i in recent[:30]],
        "pages": pages,
    }
    return catalog, warnings, orphans


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    catalog, warnings, orphans = build(argv[1])
    out = argv[2]
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(catalog, fh, ensure_ascii=False, separators=(",", ":"))
    tracks = sum(len(s["tracks"]) for s in catalog["audioSessions"])
    print("catalog: %d tracts, %d articles, %d books, %d audio groups, %d audio posts (%d recordings)"
          % (len(catalog["tracts"]), len(catalog["articles"]), len(catalog["books"]),
             len(catalog["audioGroups"]), len(catalog["audioSessions"]), tracks))
    print("written to %s (%d KB)" % (out, os.path.getsize(out) // 1024))
    for w in warnings:
        print("note: " + w)
    for s in orphans:
        print("note: audio post not listed under any speaker or conference: " + s["title"])
    if len(catalog["tracts"]) == 0 or len(catalog["audioSessions"]) == 0:
        print("error: the catalog looks empty; check the website path", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
