#!/usr/bin/env python3
"""
Turns the tract tracker (downloaded from the Sheet as a CSV file) into
_data/tract_info.json, which gives each tract its topics, Scripture and
one-line description on the website and in the app.

Usage (from the repo folder):
    python tools/tract_info_from_sheet.py "Tracts.csv"

The CSV needs the tracker's columns: Topic, Topic 2, Scripture, Description,
Status and Page. Rows marked "To do" or "Needs a look" are left out, so only
rows that are drafted or confirmed go on the site.

Only the Python standard library is used.
Built and maintained by From Gravel Hill Enterprises - https://fromgravelhill.ca/
"""

import csv
import json
import os
import sys
from urllib.parse import urlparse

LEAVE_OUT = {"to do", "needs a look", ""}


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 1
    info = {}
    with open(argv[1], encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            status = (row.get("Status") or "").strip().lower()
            if status in LEAVE_OUT:
                continue
            page = (row.get("Page") or "").strip()
            if not page:
                continue
            path = urlparse(page).path or page
            if not path.endswith("/"):
                path += "/"
            topics = [t.strip() for t in (row.get("Topic"), row.get("Topic 2")) if t and t.strip()]
            entry = {}
            if topics:
                entry["topics"] = topics
            for key, col in (("scripture", "Scripture"), ("description", "Description")):
                value = (row.get(col) or "").strip()
                if value:
                    entry[key] = value
            if entry:
                info[path] = entry
    os.makedirs("_data", exist_ok=True)
    with open("_data/tract_info.json", "w", encoding="utf-8") as out:
        json.dump(dict(sorted(info.items())), out, ensure_ascii=False, indent=1)
        out.write("\n")
    print("wrote _data/tract_info.json with %d tracts" % len(info))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
