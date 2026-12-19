"""Build one private v4 manuscript with the same media and volume checks as publication."""

import argparse
from pathlib import Path
from tempfile import mkdtemp

from press.build import build_one
from press.discover import PressError, read
from press.quality import volume_ok


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manuscript", type=Path, help="Path to the private {id}.json file")
    args = parser.parse_args()
    try:
        book, _ = read(args.manuscript)
        if book["schema_version"] != 4:
            parser.error("Use the v4 format for browser editions.")
        preview = Path(mkdtemp(prefix="araki-preview-"))
        print(f"Private preview: {preview}", flush=True)
        record, _ = build_one(args.manuscript, preview, epubcheck=True)
    except PressError as error:
        parser.exit(1, f"{error}\n")

    checks = record["checks"]
    pages = checks["pdf_pages"]
    body_pages = pages - 2
    folder = preview / "objects" / record["id"] / record["key"]
    print(f"{record['id']} v{record['version']} | {len(record['items'])} sections")
    print(f"Body characters: {record['body_characters']}")
    print(f"A5: {pages} pages including covers, {body_pages} without covers")
    print(f"Phone: {checks['phone_pages']} pages")
    print(f"HTML: {folder / 'book.html'}")
    if not volume_ok(record):
        parser.exit(1, "VOLUME: check body length and page count before submission.\n")
    if not 180 <= body_pages <= 220:
        parser.exit(1, "Editorial length: target 180-220 pages excluding covers.\n")
    print("Local v4 media and volume checks passed.")


if __name__ == "__main__":
    main()
