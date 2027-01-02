#!/usr/bin/env python3
"""
Tests the scripts in tools/ with one new file of every kind, using a pretend archive.org
on this computer. Nothing is downloaded, and the repo isn't changed.

    pip install pillow pypdfium2
    python tools/tests/test_tools.py

Built and maintained by From Gravel Hill Enterprises - https://fromgravelhill.ca/
"""

import http.server
import io
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.parse
from contextlib import redirect_stdout
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent
REAL = TOOLS.parent
sys.path.insert(0, str(TOOLS))
sys.dont_write_bytecode = True

SERVED = {}        # "item/path" -> bytes
ASKED = []         # every address asked for
DOWN = threading.Event()


class PretendArchive(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path = urllib.parse.unquote(self.path)
        ASKED.append(path)
        if DOWN.is_set():
            return self.send_error(503)
        data = None
        if path.startswith("/metadata/"):
            item = path.split("/")[2]
            rows = [{"name": k.split("/", 1)[1], "source": "original", "size": str(len(v))}
                    for k, v in SERVED.items() if k.split("/")[0] == item and "_jp2" not in k]
            if rows:
                rows += [{"name": "tracts/Tract-New-One_text.pdf", "source": "derivative", "size": "1"},
                         {"name": "history/files/tracts/Tract-Old.pdf.~1~", "source": "original", "size": "1"}]
            data = json.dumps({"result": rows} if rows else {}).encode()
        elif path.startswith("/download/"):
            data = SERVED.get(path[len("/download/"):])
        if data is None:
            return self.send_error(404)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), PretendArchive)
threading.Thread(target=server.serve_forever, daemon=True).start()
os.environ["GOSPEL_ARCHIVE"] = f"http://127.0.0.1:{server.server_port}"
os.environ["GOSPEL_PAUSE"] = "0"

from PIL import Image, ImageDraw                    # noqa: E402
import build_catalog                                # noqa: E402
import check_content                                # noqa: E402
import make_book_pages                              # noqa: E402
import make_covers                                  # noqa: E402
import make_share_pictures                          # noqa: E402
import new_post                                     # noqa: E402
import site_content                                 # noqa: E402

LIB = site_content.LIBRARY
NOW = "2026-12-20 09:00"


def drawing(size, colour="#cfe3f5", kind="PNG", pages=1):
    made = []
    for number in range(pages):
        img = Image.new("RGB", size, colour)
        ImageDraw.Draw(img).rectangle((20, 20, size[0] // 2, size[1] // 2), fill="#7a1f1f")
        made.append(img)
    out = io.BytesIO()
    if kind == "PDF":
        made[0].save(out, "PDF", save_all=True, append_images=made[1:])
    else:
        made[0].save(out, kind)
    return out.getvalue()


class NewContent(unittest.TestCase):
    def setUp(self):
        SERVED.clear()
        ASKED.clear()
        DOWN.clear()
        site_content._items.clear()
        self.box = tempfile.TemporaryDirectory()
        self.repo = Path(self.box.name) / "site"
        for folder in ("_posts", "_data", "assets/covers", "assets/img", "tools/fonts"):
            if (REAL / folder).exists():
                shutil.copytree(REAL / folder, self.repo / folder)
        shutil.copy(REAL / "_config.yml", self.repo)
        # Every file the site already uses is on the pretend archive.
        for post in site_content.load_posts(self.repo):
            for item, path in post.files:
                SERVED.setdefault(f"{item}/{path}", b"x")
        make_share_pictures.REPO = self.repo

    def tearDown(self):
        self.box.cleanup()

    def add(self, **answers):
        site_content._items.clear()
        written = new_post.run(self.repo, answers, NOW)
        return [w.relative_to(self.repo / "_posts").as_posix() for w in written], [w.read_text("utf-8") for w in written]

    def problems(self, *names):
        site_content._items.clear()
        found, _ = check_content.check(self.repo, files=False)
        out = []
        for post in site_content.load_posts(self.repo):
            if post.name[len("_posts/"):] in names:
                out += found.get(post.name, ([], []))[0] + check_content.online(post)[0]
        return out

    def publish(self, only=("2026-12-20", "2031-", "2026-05-01")):
        """What the website does each time it is published."""
        said = io.StringIO()
        with redirect_stdout(said):
            make_covers.main(["--keep", str(Path(self.box.name) / "keep")], self.repo)
            make_share_pictures.main(only)
        return said.getvalue()

    def share_picture(self, name):
        made = json.loads((self.repo / "_data" / "share_pictures.json").read_text("utf-8"))
        with Image.open(self.repo / made["_posts/" + name].lstrip("/")) as img:
            self.assertEqual(img.size, (1200, 630))
            return img.convert("RGB").getpixel((1190, 20))

    # ---------- one of each kind ----------

    def test_tract(self):
        SERVED[f"{LIB}/tracts/Tract-New-One-Spanish.pdf"] = drawing((600, 930), kind="PDF")
        names, texts = self.add(what="A tract, article, book or chart", file="tracts/Tract-New-One-Spanish.pdf",
                                title='Say "Yes"', topics="The Cross, Assurance", scripture="John 3:16",
                                description="A short one.")
        self.assertEqual(names, ["tracts/2026-12-20-Tract-New-One-Spanish.md"])
        fm, body = build_catalog.parse_front_matter(texts[0])
        self.assertEqual(fm["title"], 'Tract - Say "Yes" (Spanish)')
        self.assertEqual(fm["topics"], ["The Cross", "Assurance"])
        self.assertEqual(self.problems(*names), [])
        self.publish()
        with Image.open(self.repo / "assets/covers/tracts/Tract-New-One-Spanish.jpg") as cover:
            self.assertEqual(cover.width, 300)
        self.share_picture(names[0])

    def test_article_in_a_series(self):
        SERVED[f"{LIB}/articles/Bernie-Payne/Bernie-Payne-His-Name-Shall-Be-Called-Wonderful-99.pdf"] = drawing((600, 776), kind="PDF")
        names, texts = self.add(file="articles/Bernie-Payne/Bernie-Payne-His-Name-Shall-Be-Called-Wonderful-99.pdf")
        fm, _ = build_catalog.parse_front_matter(texts[0])
        self.assertEqual(fm["title"], "Bernie Payne - His Name Shall Be Called Wonderful - Part 99")
        self.assertEqual((fm["author"], fm["series"], fm["part"]), ("Bernie Payne", "His Name Shall Be Called Wonderful", 99))
        self.assertEqual(self.problems(*names), [])

    def test_article_by_someone_new(self):
        SERVED[f"{LIB}/articles/Jane-Example/Jane-Example-Grace-Abounding.pdf"] = drawing((600, 776), kind="PDF")
        names, texts = self.add(file="articles/Jane-Example/Jane-Example-Grace-Abounding.pdf")
        self.assertIn('title: "Jane Example - Grace Abounding"', texts[0])
        self.assertNotIn("series:", texts[0])
        self.assertEqual(self.problems(*names), [])

    def test_book_with_pages(self):
        work = Path(self.box.name) / "book"
        work.mkdir()
        (work / "Jane-Example-A-New-Book.pdf").write_bytes(drawing((600, 900), kind="PDF", pages=3))
        with redirect_stdout(io.StringIO()):
            self.assertEqual(make_book_pages.main([str(work / "Jane-Example-A-New-Book.pdf"), "--width", "500"]), 0)
        pages = sorted(p.name for p in (work / "Jane-Example-A-New-Book").iterdir())
        self.assertEqual(pages, ["page001.jpg", "page002.jpg", "page003.jpg"])
        for path in work.rglob("*"):
            if path.is_file():
                SERVED[f"{LIB}/books/{path.relative_to(work).as_posix()}"] = path.read_bytes()
        names, texts = self.add(file="books/Jane-Example-A-New-Book.pdf", author="Jane Example")
        self.assertIn('title: "Jane Example - A New Book"', texts[0])
        self.assertIn("book_pages: 3", texts[0])
        self.assertIn("book_cbz: books/Jane-Example-A-New-Book.cbz", texts[0])
        self.assertEqual(self.problems(*names), [])
        del SERVED[f"{LIB}/books/Jane-Example-A-New-Book/page002.jpg"]
        self.assertIn("page 2", self.problems(*names)[0])

    def test_charts(self):
        SERVED[f"{LIB}/charts/The-Seventy-Weeks.png"] = drawing((1800, 1000))
        SERVED[f"{LIB}/charts/The-Tabernacle.pdf"] = drawing((700, 1000), kind="PDF")
        first, texts = self.add(file="charts/The-Seventy-Weeks.png", scripture="Daniel 9:24-27")
        second, _ = self.add(file="charts/The-Tabernacle.pdf", author="Jane Example")
        self.assertIn("chart_file: charts/The-Seventy-Weeks.png", texts[0])
        self.assertEqual(self.problems(*first, *second), [])
        self.publish()
        with Image.open(self.repo / "assets/covers/charts/The-Seventy-Weeks.jpg") as cover:
            self.assertEqual(cover.width, 480)
        red, green, blue = self.share_picture(first[0])
        self.assertTrue(red < green < blue, "a chart's share picture is slate grey")
        self.share_picture(second[0])
        catalog, _, _ = build_catalog.build(str(self.repo))
        charts = {c["title"]: c for c in catalog["charts"]}
        self.assertEqual(charts["The Seventy Weeks"]["kind"], "image")
        self.assertEqual((charts["The Tabernacle"]["kind"], charts["The Tabernacle"]["author"]), ("pdf", "Jane Example"))
        self.assertTrue(charts["The Tabernacle"]["cover"].endswith("/assets/covers/charts/The-Tabernacle.jpg"))

    def test_many_charts(self):
        import new_charts
        with tempfile.TemporaryDirectory() as temp:
            mine = Path(temp) / "My Charts"
            for name in ("Kings and timelines/Kings of Israel.pdf", "Kings and timelines/Davids Family 2.pdf",
                         "Bible books/Outline of Acts & Romans.pdf", "Bible books/Overview.pdf",
                         "Kings and timelines/Overview.pdf"):
                (mine / name).parent.mkdir(parents=True, exist_ok=True)
                (mine / name).write_bytes(drawing((700, 1000), kind="PDF"))
            out, count = new_charts.ready(mine)
            self.assertEqual(count, 5)
            with self.assertRaises(new_post.Stop):      # never writes over a sheet you have worked on
                new_charts.ready(mine)
            rows = {r["original"].split("/")[-1]: r for r in new_charts.read_sheet(out / "charts.csv")}
            self.assertEqual(rows["Davids Family 2.pdf"]["title"], "David\u2019s Family 2")
            self.assertEqual(rows["Kings of Israel.pdf"]["file"], "charts/Kings-and-timelines/Kings-of-Israel.pdf")
            self.assertEqual(len({r["file"].split("/")[-1].lower() for r in new_charts.read_sheet(out / "charts.csv")}), 5)
            for path in (out / "charts").rglob("*.pdf"):
                if path.name != "Kings-of-Israel.pdf":
                    SERVED[f"{LIB}/{path.relative_to(out).as_posix()}"] = path.read_bytes()
            sheet = (out / "charts.csv").read_text(encoding="utf-8-sig")
            sheet = sheet.replace("yes,Outline of Acts", "no,Outline of Acts")
            (out / "charts.csv").write_bytes(sheet.encode("cp1252"))       # as Excel saves it
            with redirect_stdout(io.StringIO()):
                made, there, left_out, missing = new_charts.pages(out / "charts.csv", self.repo, "2031-05-01 09:00")
                self.assertEqual((made, there, left_out), (3, 0, 1))
                self.assertEqual(missing, ["charts/Kings-and-timelines/Kings-of-Israel.pdf"])
                self.assertEqual(new_charts.pages(out, self.repo, "2031-05-02 09:00")[:2], (0, 3))
        names = [f"charts/{p.name}" for p in (self.repo / "_posts/charts").glob("2031-05-01-*.md")]
        self.assertEqual(len(names), 3)
        self.assertEqual(self.problems(*names), [])
        self.assertTrue((self.repo / "assets/covers/charts/Kings-and-timelines/Davids-Family-2.jpg").exists())
        self.publish()
        catalog, _, _ = build_catalog.build(str(self.repo))
        chart = next(c for c in catalog["charts"] if c["title"].startswith("David"))
        self.assertEqual((chart["title"], chart["subject"]), ("David\u2019s Family 2", "Kings and timelines"))

    def test_conference_in_a_new_year(self):
        for name in ("2031-02-01 - Ministry - John Meekin - Hope & Glory.mp3", "2031-02-01 - Gospel - A Visitor - 10.mp3",
                     "2031-02-01 - Gospel - A Visitor - 9.mp3", "2031-02-02 - Ministry - A Visitor - Peace.mp3"):
            SERVED[f"2031-audio/2031-02-01 - Test Conference/{name}"] = b"x"
        names, texts = self.add(what="Recordings", item="https://archive.org/details/2031-audio",
                                folder="2031-02-01 - Test Conference")
        self.assertEqual(names, ["audio/Conferences/2031-Conference/2031-02-01-Test-Conference.md",
                                 "audio/Conferences/2031-01-01-Conference-Audio.md"])
        fm, body = build_catalog.parse_front_matter(texts[0])
        self.assertEqual(fm["title"], "2031-02-01 - Test Conference")
        self.assertEqual(fm["category"], ["2031conference", "johnmeekin"])
        self.assertEqual(body.count("<audio"), 4)
        self.assertLess(body.index("A Visitor - 9"), body.index("A Visitor - 10"))
        self.assertIn("## Day 2", body)
        self.assertIn("Hope &amp; Glory", body)
        self.assertEqual(self.problems(*names), [])
        self.publish()
        self.share_picture(names[0])
        catalog, _, orphans = build_catalog.build(str(self.repo))
        self.assertEqual(orphans, [])
        listing = [g for g in catalog["audioGroups"] if g["title"] == "2031 Conference Audio"]
        self.assertEqual(len(listing[0]["sessions"]), 1)

    def test_speakers(self):
        SERVED["new-speaker/2026-05-01 - Jane Example - The Shepherd/Night 1.mp3"] = b"x"
        names, texts = self.add(what="Recordings", item="new-speaker", folder="2026-05-01 - Jane Example - The Shepherd",
                                kind="One speaker's messages", speaker="Jane Example")
        self.assertEqual(names, ["audio/Speakers/Jane-Example/2026-05-01-Jane-Example-The-Shepherd.md",
                                 "audio/Speakers/2026-12-20-Jane-Example-Messages.md"])
        self.assertIn('title: "2026-05-01 - Jane Example - The Shepherd"', texts[0])
        self.assertEqual(self.problems(*names), [])
        SERVED["john-meekin-more/2026-06-01 - John Meekin - Ruth/Night 1.mp3"] = b"x"
        names, _ = self.add(what="Recordings", item="john-meekin-more", folder="2026-06-01 - John Meekin - Ruth",
                            kind="One speaker's messages")
        self.assertEqual(len(names), 1, "a speaker who already has a page doesn't get another")
        self.assertEqual(self.problems(*names), [])

    # ---------- covers ----------

    def test_archive_page_picture_is_used_first_and_covers_are_kept(self):
        SERVED[f"{LIB}/tracts/Tract-New-One.pdf"] = b"not needed"
        SERVED[f"{LIB}/tracts/Tract-New-One_jp2.zip/Tract-New-One_jp2/Tract-New-One_0000.jp2&ext=jpg"] = drawing((600, 930), kind="JPEG")
        self.add(file="tracts/Tract-New-One.pdf")
        self.assertIn("1 made", self.publish())
        self.assertFalse([a for a in ASKED if a.endswith("Tract-New-One.pdf")])
        cover = self.repo / "assets/covers/tracts/Tract-New-One.jpg"
        cover.unlink()
        ASKED.clear()
        self.assertIn("1 from last time", self.publish())
        self.assertTrue(cover.exists())
        self.assertEqual(ASKED, [])

    def test_folded_card(self):
        SERVED[f"{LIB}/tracts/Tract-New-Card.pdf"] = drawing((1200, 600), kind="PDF")
        names, texts = self.add(file="tracts/Tract-New-Card.pdf")
        path = self.repo / "_posts" / names[0]
        path.write_text(texts[0].replace("category: tracts", "category: tracts\ncover_crop: right-half"), "utf-8")
        self.publish()
        with Image.open(self.repo / "assets/covers/tracts/Tract-New-Card.jpg") as cover:
            self.assertAlmostEqual(cover.width / cover.height, 1, delta=0.02)
            self.assertGreater(min(cover.convert("RGB").getpixel((30, 30))), 150, "the right half has no red box")

    def test_everything_still_works_when_the_archive_is_down(self):
        SERVED[f"{LIB}/tracts/Tract-New-One.pdf"] = drawing((600, 930), kind="PDF")
        names, _ = self.add(file="tracts/Tract-New-One.pdf")
        DOWN.set()
        said = self.publish()
        self.assertIn("Plain cover for now", said)
        self.share_picture(names[0])
        self.assertEqual(self.problems(*names), [], "an unreachable archive is a note, not a problem")
        with self.assertRaises(site_content.Unreachable):
            self.add(file="tracts/Tract-New-One.pdf")

    # ---------- mistakes ----------

    def test_mistakes_are_caught(self):
        SERVED[f"{LIB}/tracts/Tract-New-One.pdf"] = b"x"
        def post(place, text):
            path = self.repo / "_posts" / place
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, "utf-8")
            return " ".join(self.problems(place))
        head = "---\nlayout: post\ntitle: \"%s\"\ndate: 2026-12-20 09:00\ncategory: %s\n---\n"
        pdf = '{%% include pdf.html file="%s" %%}'
        self.assertIn("capital letters", post("tracts/2026-12-20-A.md", head % ("Tract - A", "tracts") + pdf % "tracts/tract-new-one.pdf"))
        self.assertIn("isn't in the archive.org item", post("tracts/2026-12-20-B.md", head % ("Tract - B", "tracts") + pdf % "tracts/Nope.pdf"))
        self.assertIn('starts with "Tract - "', post("tracts/2026-12-20-C.md", head % ("C", "tracts") + pdf % "tracts/Tract-New-One.pdf"))
        self.assertIn("needs an author", post("articles/2026-12-20-D.md", head % ("D", "articles") + pdf % "tracts/Tract-New-One.pdf"))
        self.assertIn("chart_file", post("charts/2026-12-20-E.md", head % ("E", "charts") + "{% include chart.html %}"))
        self.assertIn("No page lists it", post("audio/Speakers/2026-12-20-F.md", head % ("F", "nobody") + "<audio controls preload=\"none\">"))
        self.assertIn("file name", post("tracts/New.md", head % ("Tract - G", "tracts")))
        self.assertIn("category: tracts", post("tracts/2026-12-20-H.md", head % ("Tract - H", "tract") + pdf % "tracts/Tract-New-One.pdf"))
        with self.assertRaises(new_post.Stop):
            self.add(file="tracts/Tract-New-One.pdf", topics="Not a Topic")

    def test_nothing_waiting(self):
        with self.assertRaises(new_post.Stop):
            self.add()

    def test_the_site_as_it_is(self):
        found, _ = check_content.check(REAL)
        self.assertEqual({k: v[0] for k, v in found.items() if v[0]}, {})


if __name__ == "__main__":
    unittest.main(verbosity=2)
