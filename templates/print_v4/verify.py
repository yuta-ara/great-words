"""Compare the actual media, including page boundaries, against the source."""

import sys, json, re
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_STORED
import fitz
from contract import normalize, labels, require


def compact(s):
    return "".join(s.split())


def text(svg):
    return [el for el in ET.fromstring(svg).iter("{http://www.w3.org/2000/svg}text")]


def check_plan(book, plan, phone):
    pages = plan["pages"]
    anchors = plan["anchors"]
    actual = {}
    expected = {}
    require(len(pages) == len(anchors) == len(set(anchors)), "ANCHORS")
    for page in pages:
        for el in text(page):
            key = el.get("data-block")
            if key:
                actual[key] = actual.get(key, "") + el.text
    sections = [
        book["front"]["preface"],
        *[i for c in book["chapters"] for i in c["items"]],
        book["back"]["afterword"],
    ]
    for s in sections:
        if "layout" in s:
            key = "it-" + s["id"]
            n = anchors.index(key + ":0:0") + 1
            m = s["layout"]["mode"]
            if "cut" in s["layout"]:
                right = anchors.index(key + ":1:0") + 1
                require(
                    right > n
                    and (phone or right == n + 1 and n % 2 == int(m == "reveal")),
                    key + " SIDE",
                )
                for i, b in enumerate(s["blocks"]):
                    side = int(i >= s["layout"]["cut"])
                    require(
                        any(
                            k.startswith(key + ":" + str(side) + ":")
                            and 'data-block="' + b["_key"] + '"' in p
                            for k, p in zip(anchors, pages)
                        ),
                        key + " CUT",
                    )
        for b in s["blocks"]:
            k = b["_key"]
            if b["type"] == "table":
                expected[k] = b["caption"]
                for i, row in enumerate([b["headers"]] + b["rows"]):
                    for j, cell in enumerate(row):
                        expected[f"{k}/{i}/{j}"] = cell
            else:
                prefix = (
                    b["speaker"] + "　"
                    if b.get("speaker") and b["speaker"] not in labels
                    else ""
                )
                expected[k] = prefix + b["text"]
    require(list(actual) == list(expected), "BLOCK_ORDER")
    for k, v in expected.items():
        require(actual[k].removeprefix("　") == v or actual[k] == v, k + " CONTENT")
    return len(actual)


def verify(data, folder):
    book = normalize(data)
    html = (folder / "book.html").read_text()
    source = html.split('<script type="application/json" id="pages">', 1)[1].split(
        "</script>", 1
    )[0]
    plans = json.loads(source)
    a5 = plans["a5"]
    phone = plans["phone"]
    count = check_plan(book, a5, False)
    require(count == check_plan(book, phone, True), "PHONE")
    with fitz.open(folder / "book.pdf") as doc, ZipFile(folder / "book.epub") as z:
        require(
            z.testzip() is None
            and z.infolist()[0].compress_type == ZIP_STORED
            and z.read("mimetype") == b"application/epub+zip",
            "ZIP",
        )
        opf = ET.fromstring(z.read("EPUB/package.opf"))
        ns = "{http://www.idpf.org/2007/opf}"
        manifest = {el.get("id"): el.get("href") for el in opf.find(ns + "manifest")}
        require(all("EPUB/" + f in z.namelist() for f in manifest.values()), "MANIFEST")
        spine = [manifest[el.get("idref")] for el in opf.find(ns + "spine")]
        require(
            len(doc) == len(a5["pages"]) == len(spine) and doc.get_toc() == a5["toc"],
            "PAGE_COUNT",
        )
        links = []
        for i, page in enumerate(doc):
            require(
                abs(page.rect.width * 25.4 / 72 - 148) < 0.01
                and abs(page.rect.height * 25.4 / 72 - 210) < 0.01,
                "SIZE",
            )
            original = [e.text for e in text(a5["pages"][i])]
            require(
                [e.text for e in text(z.read("EPUB/" + spine[i]))] == original,
                "EPUB " + str(i + 1),
            )
            # PDF extraction may synthesize spaces in Japanese lines.
            require(
                compact(page.get_text()) == compact("".join(original)),
                "PDF " + str(i + 1),
            )
            links.extend(l["page"] + 1 for l in page.get_links())
        require(
            links
            == [
                n
                for _, _, n in a5["toc"]
                if a5["anchors"][n - 1].startswith(
                    ("ch-", "preface:", "afterword:", "it-")
                )
            ],
            "TOC_LINKS",
        )
    return dict(
        pdf_pages=len(a5["pages"]),
        phone_pages=len(phone["pages"]),
        html_values=count,
        epub_values=count,
        pdf_manual_review=False,
    )


if __name__ == "__main__":
    data = json.loads(
        sys.stdin.buffer.read()
        if sys.argv[1] == "-"
        else Path(sys.argv[1]).read_bytes()
    )
    print(json.dumps(verify(data, Path(sys.argv[2]))))
