# Adding something new to the site

The Gospel from Gravel Hill. Built and maintained by [From Gravel Hill Enterprises](https://fromgravelhill.ca/).

Every new tract, article, book, chart or set of recordings takes the same four steps:

1. **Name the file** and **upload it** to archive.org.
2. Double-click **`tools/Add-Content.cmd`** and answer its questions. It makes the page.
3. **Commit** it to `dev`, then open a pull request into `main`.
4. **Merge** once the checks are green.

## One-time setup

Install Python from https://www.python.org/downloads/ and tick **Add python.exe to PATH**. For new books and replacing covers, also run:

```
pip install pillow pypdfium2
```

## 1. Name it and upload it

Use dashes instead of spaces, and leave out apostrophes and other marks. **Never rename a file on archive.org afterwards**: the site links to it by name.

| Adding | File name | Folder on archive.org |
|---|---|---|
| Tract | `Tract-The-Title.pdf`; in another language, `Tract-The-Title-Spanish.pdf` | `tracts` |
| Article | `Author-Name-The-Title.pdf`; in a series, `Author-Name-Series-Name-4.pdf` | `articles/Author-Name` |
| Book | `Author-Name-The-Title.pdf` | `books` |
| Chart | `The-Title.pdf`, or a picture: `.jpg` `.png` `.webp` `.gif` | `charts`, or `charts/Subject-Name` |
| Recordings | `2027-01-15 - Speaker - Subject.mp3`, together in a folder named `2027-01-15 - Event Name` | their own archive.org item |

Everything except recordings goes in the item `gospel-from-gravel-hill-library`. With the Archive Tool, from its folder:

```
python archive_tool.py upload --account gravelhill --identifier gospel-from-gravel-hill-library "C:\path\to\Tract-The-Title.pdf" --remote-folder tracts --dry-run
```

Check the name it shows, then run it again without `--dry-run`. For the others, change the end to `--remote-folder articles/Author-Name`, `--remote-folder books` or `--remote-folder charts`. For recordings, use their own item and `--keep-folder-name`:

```
python archive_tool.py upload --account gravelhill --identifier 2027-gospel-conference-audio "C:\path\to\2027-01-15 - Event Name" --keep-folder-name --dry-run
```

A brand-new item also needs a title and type: see "Create a brand-new item" in the Archive Tool manual.

### Books: make the "Read online" pages first

```
python tools\make_book_pages.py "C:\path\to\Author-Name-The-Title.pdf"
```

This makes a folder of page pictures and a `.cbz` file beside the PDF, and shows the three upload commands.

## 2. Make the page

In the repo, open the `tools` folder and double-click **Add-Content.cmd**.

- It lists the uploaded files that have no page yet. Type the number of the one you want.
- Press Enter to accept the answer in brackets. Check titles: file names have no apostrophes or commas, so add them back.
- For recordings, it asks for the archive.org item, then which folder in it. It writes a player for each recording, in order, with a heading for each day.
- It then checks the site's pages and tells you about anything to fix.

It also takes care of these:

- A new speaker gets their own page on the Audio page.
- The first conference of a new year gets that year's page.
- A conference is also listed under any speaker who has a page and is named in the recordings.
- A series article carries on the series.

If the file you uploaded isn't listed, check that it's in the right folder, and give archive.org a few minutes.

## 3. Commit it

Commit the new file in `_posts` to `dev`, and open a pull request into `main`. GitHub then checks that:

- the page has everything it needs, and its web address isn't taken
- its files are on archive.org, spelled exactly the same
- a book's pages are all there
- the tools and the whole site still work

A red cross means something needs fixing: open **Details** to see which file and why. Yellow notes don't stop you.

## 4. Merge it

The site is published, and these are made for you:

| What | Tract | Article | Book | Chart | Recordings |
|---|---|---|---|---|---|
| Cover | Yes | Yes | Yes | Yes | Drawn for the share picture |
| Share picture | Green | Brick red | Amber | Slate grey | Plum for conferences, blue for speakers |
| Description for search engines | Yes, unless you wrote one | Yes, unless you wrote one | Yes, unless you wrote one | Yes, unless you wrote one | Yes |
| Its section's page, Recent, Previous and Next | Yes | Yes | Yes | Yes | Yes |
| Site search, sitemap and feed | Yes | Yes | Yes | Yes | Yes |
| The app's content list | Yes | Yes | Yes | Yes, from app version 0.0.7 | Yes |

**The first chart** also switches on the Charts link in the menu, the Charts card on the Home page and the Charts section on Recent. Until then they stay hidden.

## Many charts at once

For more than a few charts, use **`tools/Add-Charts.cmd`** in place of Add-Content.cmd. It needs the `pip install` line under One-time setup.

1. **Sort them.** Put the charts in one folder, with a folder inside it for each subject, such as `My Charts/Bible books/`. The folder names become the subjects on the Charts page.
2. **Get them ready.** Double-click `Add-Charts.cmd`, choose **1**, and drag the folder in. It makes a second folder ending in `- ready` with copies named for the website and a sheet, `charts.csv`. Your own files aren't changed.
3. **Check the sheet** in Excel, and save it as CSV again:
   - `title` is a first guess from the file name. Put back any missing `&`, `:` or apostrophe.
   - `author` is who made the chart. Fill it in for every chart that isn't yours.
   - `scripture` and `description` are optional.
   - Put `no` under `use` to leave one out. Don't change `file`.
4. **Upload** the `charts` folder. Add-Charts.cmd prints the command. It is this one, from the Archive Tool's folder:

   ```
   python archive_tool.py upload --account gravelhill --identifier gospel-from-gravel-hill-library "C:\path\to\My Charts - ready\charts" --remote-folder charts --dry-run
   ```

   Every name it shows should start with `charts/`, then the subject. If so, run it again without `--dry-run`.
5. **Make the pages.** Double-click `Add-Charts.cmd` again, choose **2**, and drag in `charts.csv`. It writes a page and a cover for each chart. It skips any that already have a page or aren't uploaded yet, so it is safe to run again.
6. **Commit** to `dev` and merge as usual.

Only post charts you have permission to share.

## Still done by hand

- **Tract topics, Bible references and descriptions.** Add-Content.cmd asks for them. If you skip them, add them to the tract later, or to the tract tracker.
- **Replacing a file.** Upload it under the same name. If its cover changed, run `python tools\make_covers.py --force --only Part-Of-The-Name` and commit the new cover.

## If something goes wrong

| What you see | What to do |
|---|---|
| "Every uploaded tract, article, book and chart already has a page" | The file isn't in the right folder on archive.org yet |
| "archive.org could not be reached" | Try again in a few minutes. Nothing was written |
| "capital letters must match" | Change the name in the post to match archive.org |
| "No page lists it" | The category at the top of the post doesn't match a speaker or conference year |
| "It is dated ..., so it won't show" | The date is in the future. Change it, or publish again after that date |
| A new page shares a plain cover | archive.org was busy. In GitHub, open **Actions → Build and Deploy → Run workflow** |

To run the checks yourself: `python tools\check_content.py --since main`. To test the tools: `python tools\tests\test_tools.py`.
