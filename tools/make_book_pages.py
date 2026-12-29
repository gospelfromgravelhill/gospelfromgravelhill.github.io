#!/usr/bin/env python3
"""
Turns a book's PDF into the page pictures the website uses for "Read online"
(page001.jpg, page002.jpg ...), and a .cbz file for comic and e-book reader apps.

The Gospel from Gravel Hill - built and maintained by From Gravel Hill Enterprises
https://fromgravelhill.ca/

On your own computer, once:
    pip install pillow pypdfium2

Then, from the folder that holds the PDF:
    python "C:\\path\\to\\repo\\tools\\make_book_pages.py" Author-Name-Book-Title.pdf

It makes a folder named after the PDF, and prints the commands that upload everything.
    --width   how wide each page is, in pixels (1200 unless you say otherwise)
    --no-cbz  leave out the .cbz file
"""

import argparse
import sys
import zipfile
from pathlib import Path

import pypdfium2

LIBRARY = "gospel-from-gravel-hill-library"


def main(argv=None):
    options = argparse.ArgumentParser(description="Makes page pictures from a book's PDF.")
    options.add_argument("pdf")
    options.add_argument("--width", type=int, default=1200)
    options.add_argument("--no-cbz", action="store_true")
    args = options.parse_args(argv)
    source = Path(args.pdf)
    if not source.is_file():
        print(f"Can't find {source}")
        return 1
    if " " in source.name:
        print("Rename the PDF first, with dashes instead of spaces: " + source.name.replace(" ", "-"))
        return 1
    book = pypdfium2.PdfDocument(str(source))
    if len(book) > 999:
        print("The website can show up to 999 pages.")
        return 1
    folder = source.with_suffix("")
    if folder.exists() and any(folder.iterdir()):
        print(f"The folder {folder} already has files in it. Move or rename it, then run this again.")
        return 1
    folder.mkdir(exist_ok=True)
    pages = []
    for number in range(len(book)):
        page = book[number]
        picture = page.render(scale=args.width / page.get_width()).to_pil().convert("RGB")
        out = folder / f"page{number + 1:03d}.jpg"
        picture.save(out, quality=80, optimize=True, progressive=True)
        pages.append(out)
        if (number + 1) % 25 == 0:
            print(f"  {number + 1} of {len(book)} pages")
    print(f"Made {len(pages)} pages in {folder}")
    if not args.no_cbz:
        with zipfile.ZipFile(source.with_suffix(".cbz"), "w", zipfile.ZIP_STORED) as cbz:
            for out in pages:
                cbz.write(out, out.name)
        print(f"Made {source.with_suffix('.cbz')}")
    print("\nUpload them with the Archive Tool, from its folder. Add --dry-run to the end first to check the names:")
    command = f"  python archive_tool.py upload --account gravelhill --identifier {LIBRARY}"
    print(f'{command} "{source.resolve()}" --remote-folder books')
    if not args.no_cbz:
        print(f'{command} "{source.with_suffix(".cbz").resolve()}" --remote-folder books')
    print(f'{command} "{folder.resolve()}" --remote-folder books --keep-folder-name')
    print("\nThen run Add-Content.cmd in the website's tools folder to make the book's page.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
