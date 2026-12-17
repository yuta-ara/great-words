"""Use the same measured lines in every output. Inline assets for offline Web reading."""

import json, base64
from pathlib import Path
from html import escape
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED


def num(v):
    return str(round(v, 3))


def svg(plan, page, epub=False):
    w, h = num(plan.w), num(plan.h)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="100%">'
    ]
    for op in page.ops:
        if op[0] == "r":
            _, x, y, a, b, c = op
            parts.append(
                f'<rect x="{num(x)}" y="{num(y)}" width="{num(a)}" height="{num(b)}" fill="{c}"/>'
            )
        else:
            _, x, y, s, z, f, c, k = op
            attr = "" if epub or not k else f' data-block="{k}"'
            parts.append(
                f'<text x="{num(x)}" y="{num(y)}" fill="{c}" font-family="Araki{f}" font-size="{num(z)}"{attr}>{escape(s)}</text>'
            )
    for x, y, a, b, n in page.links:
        dest = f"p{n}.xhtml" if epub else "#page-" + str(n)
        parts.append(
            f'<a href="{dest}"><rect x="{num(x)}" y="{num(y)}" width="{num(a)}" height="{num(b)}" fill="transparent"/></a>'
        )
    return "".join(parts) + "</svg>"


def css(fonts, embed):
    result = "svg{font-kerning:none;font-variant-ligatures:none;display:block}text{white-space:pre}"
    for key, data in fonts.items():
        url = (
            ("data:font/ttf;base64," + base64.b64encode(data).decode())
            if embed
            else key + ".ttf"
        )
        result += (
            "@font-face{font-family:Araki"
            + key
            + ";src:url("
            + url
            + ') format("truetype")}'
        )
    return result


def epub(plan, out, fonts):
    meta = plan.b
    title = escape(meta["title"])
    author = escape(meta["author"])
    files = {
        "book.css": css(fonts, False) + "html,body{margin:0;width:100%;height:100%}",
        "cover.jpg": (out / "cover.jpg").read_bytes(),
    }
    manifest = [
        '<item id="cover" href="cover.jpg" properties="cover-image" media-type="image/jpeg"/>',
        '<item id="css" href="book.css" media-type="text/css"/>',
        '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
    ]
    for k, data in fonts.items():
        files[k + ".ttf"] = data
        manifest.append(f'<item id="font{k}" href="{k}.ttf" media-type="font/ttf"/>')
    spine = []
    start = '<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="ja" lang="ja">'
    nav = "".join(
        f'<li><a href="p{n}.xhtml">{escape(s)}</a></li>' for _, s, n in plan.toc
    )
    files["nav.xhtml"] = (
        start
        + f'<head><title>目次</title></head><body><nav xmlns:epub="http://www.idpf.org/2007/ops" epub:type="toc"><h1>目次</h1><ol>{nav}</ol></nav></body></html>'
    )
    for n, p in enumerate(plan.pages, 1):
        files[f"p{n}.xhtml"] = (
            start
            + f'<head><title>{title} {n}</title><meta name="viewport" content="width=840,height=1192"/><link rel="stylesheet" href="book.css" type="text/css"/></head><body>'
            + svg(plan, p, True)
            + "</body></html>"
        )
        manifest.append(
            f'<item id="p{n}" href="p{n}.xhtml" properties="svg" media-type="application/xhtml+xml"/>'
        )
        side = "right" if n % 2 else "left"
        spine.append(f'<itemref idref="p{n}" properties="page-spread-{side}"/>')
    files[
        "package.opf"
    ] = f"""<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid" xml:lang="ja"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="uid">urn:araki:{meta['id']}:{meta['version']}</dc:identifier><dc:title>{title}</dc:title><dc:creator>{author}</dc:creator><dc:language>ja</dc:language>
<meta property="dcterms:modified">2026-12-17T00:00:00Z</meta><meta property="rendition:layout">pre-paginated</meta><meta property="rendition:spread">landscape</meta>
</metadata><manifest>{''.join(manifest)}</manifest><spine page-progression-direction="ltr">{''.join(spine)}</spine></package>"""
    with ZipFile(out / "book.epub", "w") as z:

        def add(name, data):
            info = ZipInfo(name)
            info.compress_type = ZIP_STORED if name == "mimetype" else ZIP_DEFLATED
            z.writestr(info, data)

        add("mimetype", "application/epub+zip")
        add(
            "META-INF/container.xml",
            '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container" version="1.0"><rootfiles><rootfile full-path="EPUB/package.opf" media-type="application/oebps-package+xml"/></rootfiles></container>',
        )
        for path, data in files.items():
            add("EPUB/" + path, data)


def export(paper, phone, out, tmp):
    fonts = {p.stem: p.read_bytes() for p in sorted(tmp.glob("*.ttf"))}
    epub(paper, out, fonts)
    data = {
        k: dict(
            toc=plan.toc,
            anchors=[p.anchor for p in plan.pages],
            pages=[svg(plan, p) for p in plan.pages],
        )
        for k, plan in [("a5", paper), ("phone", phone)]
    }
    data["id"] = paper.b["id"] + "@" + paper.b["version"]
    html = Path(__file__).with_name("reader.html").read_text()
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    (out / "book.html").write_text(
        html.replace("/*fonts*/", css(fonts, True))
        .replace("<!--name-->", escape(paper.b["title"]))
        .replace("<!--pages-->", text),
        encoding="utf8",
    )
