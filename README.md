# Gospel From Gravel Hill — Website

[![Last Commit](https://img.shields.io/github/last-commit/gospelfromgravelhill/gospelfromgravelhill.github.io?logo=github)](https://github.com/gospelfromgravelhill/gospelfromgravelhill.github.io/commits/main)
![Made with Jekyll](https://img.shields.io/badge/Made%20with-Jekyll-%23cc0000)
![GitHub Pages](https://img.shields.io/badge/Hosted%20on-GitHub%20Pages-222)
[![Pages Build](https://github.com/gospelfromgravelhill/gospelfromgravelhill.github.io/actions/workflows/pages.yml/badge.svg?branch=main)](https://github.com/gospelfromgravelhill/gospelfromgravelhill.github.io/actions/workflows/pages.yml)
[![CI](https://github.com/gospelfromgravelhill/gospelfromgravelhill.github.io/actions/workflows/ci.yml/badge.svg)](https://github.com/gospelfromgravelhill/gospelfromgravelhill.github.io/actions/workflows/ci.yml)
![Code License](https://img.shields.io/badge/Code%20License-MIT-green)
![Content License](https://img.shields.io/badge/Content%20License-CC%20BY--NC--SA%204.0-blue)

The Gospel from Gravel Hill is a gospel resource site maintained by From Gravel Hill Enterprises.

> “…the glorious gospel of the blessed God…” — 1 Timothy 1:11

A structured Jekyll site with sections for **Articles**, **Audio**, **Books**, **Charts**, **Tracts**, and built‑in client‑side search.

## 📁 Structure
- Jekyll: `_includes/`, `_layouts/`, `_posts/`, `_sass/`, `_config.yml`, `Gemfile`
- Pages: `index.html`, `about.md`, `articles.md`, `audio.md`, `books.md`, `charts.md`, `tracts.md`, `recent.md`, `privacy.md`, `404.html`
- Search: `search.md`, `search.json`
- Assets: `assets/` (site images, CSS and JS only)
- Large files (articles, audio, books, tracts) live on the Internet Archive item
  [gospel-from-gravel-hill-library](https://archive.org/details/gospel-from-gravel-hill-library).
  Posts link to them with `{{ site.archive_url }}/<folder>/<file>` (set in `_config.yml`).
- Custom domain via `CNAME`

## ➕ Adding something new

Follow [tools/ADDING-CONTENT.md](tools/ADDING-CONTENT.md). In short: upload the file to archive.org, double-click
`tools/Add-Content.cmd` to make its page, then commit. Everything else is made when the site is published.

| Script in `tools/` | What it does | Who runs it |
|---|---|---|
| `Add-Content.cmd` (`new_post.py`) | Makes the page for a tract, article, book, chart or set of recordings | You |
| `Add-Charts.cmd` (`new_charts.py`) | Makes the pages and covers for many charts at once, from a folder and a sheet | You |
| `make_book_pages.py` | Turns a book's PDF into its "Read online" pages and `.cbz` file | You, for a new book |
| `check_content.py` | Finds mistakes in posts, and files missing from archive.org | Every pull request |
| `make_covers.py` | Makes missing covers | Every publish |
| `make_share_pictures.py` | Makes the share pictures | Every publish |
| `build_catalog.py` | Makes the app's content list | Every publish |
| `tract_info_from_sheet.py` | Brings in the tract tracker's topics and descriptions | You, after changing the tracker |
| `tests/test_tools.py` | Tests all of these with one new file of every kind | Every pull request |

## ✍️ Editing Content
- **Posts**: add to `_posts/` with standard Jekyll front matter.
- **PDFs / MP3s / book pages**: upload to the Internet Archive item first (`ia upload gospel-from-gravel-hill-library ...`), then link with `{{ site.archive_url }}/tracts/Tract-Name.pdf`. Do not add them to `assets/`.
- **Article and tract posts**: show the PDF with one line under the front matter:
  `{% include pdf.html file="tracts/Tract-Name.pdf" %}` (path inside the Internet Archive item).
  Phones get the cover and an "Open the PDF" button; desktops also see the PDF in the page.
  For a PDF stored in another archive.org item use `{% include pdf.html url="https://archive.org/download/..." %}`.
- **Tract library** (`/tracts/`): every post with `category: tracts` appears automatically, A–Z, with search and
  Language / Format menus (`_layouts/tract-library.html`, `assets/js/library.js`, `_sass/modules/_tracts.scss`).
  Language comes from "(Spanish)" etc. at the end of the title and format from "Booklet" or "Card" in the title;
  add `language:` or `format:` to a tract's front matter to override. Tracts whose titles match apart from
  anything in brackets are linked to each other as "Also available".
- **Tract topics, Scripture and descriptions**: kept in `_data/tract_info.json`, made from the tract tracker Sheet.
  To update it, download the tracker's Tracts sheet as a CSV file and run
  `python tools/tract_info_from_sheet.py "Tracts.csv"` from the repo folder (rows marked To do or Needs a look are left out).
  They give the Tract Library its Topic menu, show on each tract page, feed search and the page's description,
  and go into the app's content list. A tract's own `topics:`, `scripture:` or `description:` front matter overrides them.
- **Articles library** (`/articles/`): every post with `category: articles` appears automatically, newest first,
  with search and Author / Series menus (`_layouts/article-library.html`, `assets/js/library.js`). Each article needs
  an `author:` line, and its title should start with the author's name ("Author Name - Title").
- **Article series**: add `series: "Series Name"` and `part: 3` to an article's front matter. The article page then
  lists every part, Previous / Next follow the parts in order, and the Series menu on `/articles/` shows the series.
- **Books** (`/books/`): each book post is front matter plus `{% include book.html %}`. See the notes at the top of
  `_includes/book.html` for the lines to fill in (`author:`, `book_pdf:`, `book_pages_folder:`, `book_pages:` and so on).
- **Charts** (`/charts/`): each chart post is front matter plus `{% include chart.html %}`, and can be a PDF or a picture
  (see the notes at the top of `_includes/chart.html`). The Charts link in the menu, the card on the Home page and the
  section on Recent stay hidden until the first chart is posted, then show by themselves. The page has search, a Subject
  menu and sorting. A chart's subject is its `subject:` line, or the name of the folder it is in under `charts/`.
- **Folded cards**: if a tract's cover shows both sides of a fold, add `cover_crop: right-half` (or `left-half`)
  to its front matter. If its cover is already in `assets/covers/`, run
  `python tools/make_covers.py --force --only Name-of-Tract` and commit the new cover.
- **Old addresses**: each file in `redirects/` sends one old address to its new page. Old file addresses
  (PDFs, recordings and comic-book files under `/assets/`) are sent to the Internet Archive by `404.html`.
- **Covers**: made when the site is published, from page 1 of each PDF, for any tract, article, book or chart that has
  none in `assets/covers/`. Nothing needs to be run or committed. To replace one, see `tools/make_covers.py`.
- **Share pictures**: the publish workflow makes a picture for every tract, article, book, chart and audio page, which
  shows when someone shares the link. The design is a bookshelf: a cover on a shelf with the title beside it, green for
  tracts, brick red for articles, amber for books, slate grey for charts, plum for conferences and blue for speakers.
  Audio pages get a cover made from the harbour photos; only conferences show the date. The pictures aren't stored in the
  repo; to see them, run `python tools/make_share_pictures.py` (needs `pip install pillow`). The colours are at the top
  of that file.
- **Descriptions**: the line search engines and shared links show. A page's own `description:` is used first, then a
  tract's from `_data/tract_info.json`, and otherwise `_includes/auto-description.html` writes one from the title, author
  or speaker, and number of recordings.
- **Audio players**: write `<audio controls preload="none">` so nothing downloads until someone presses play.
- **Previous / Next** on a post stay within the post's first category (tracts, articles, books, or the speaker),
  or follow the parts in order for an article in a series.
- **Audio page**: any post with `category: audio` is listed automatically. Titles containing
  "Conference Audio" go under Conferences (newest first); everything else under Speakers (A to Z).
- **Book pages**: the pages made by `book.html` open in the built-in page viewer (`assets/js/book-viewer.js`).
- **Sections**: update the respective `*.md` pages; many layouts live under `_layouts/` and `_includes/`.
- **Search index**: if you modify collections, ensure `search.json` generation still includes desired fields.

## 🧪 Run Locally

> **Prereqs**: Ruby + Bundler

```bash
# Install Ruby dependencies
gem install bundler
bundle install

# Serve the site
bundle exec jekyll serve --livereload

# Then open:
# http://127.0.0.1:4000
```

## Licensing
- **Code**: MIT — see `LICENSE`.
- **Content**: CC BY-NC-SA 4.0 — see `LICENSE-content`.
