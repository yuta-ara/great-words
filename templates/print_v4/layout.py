"""Render a v4 book in its own process, so MuPDF never runs in concurrent threads."""

from pathlib import Path
import tempfile, json, sys, os
import fitz
from fontTools import subset
from fontTools.ttLib import TTFont
from convert import convert
from contract import normalize, require
from compose import Composer
from reader import export


def fonts(tmp, book):
    text = json.dumps(book, ensure_ascii=False) + "　0123456789目次表紙裏扉奥付"
    root = Path(os.getenv("NOTO_DIR", "/usr/share/fonts/opentype/noto"))
    result = {}
    for key, face in [
        ("M", "SerifCJK-Regular"),
        ("B", "SerifCJK-Bold"),
        ("S", "SansCJK-Regular"),
        ("D", "SansCJK-Bold"),
    ]:
        with TTFont(
            root / ("Noto" + face + ".ttc"), fontNumber=0, recalcTimestamp=False
        ) as font:
            require(
                "JP" in font["name"].getDebugName(1),
                "Expected Japanese font at TTC index zero",
            )
            sub = subset.Subsetter()
            sub.populate(text=text)
            sub.subset(font)
            target = str(Path(tmp) / (key + ".ttf"))
            convert(font, target)
            result[key] = fitz.Font(fontfile=target)
    return result


def rgb(hex):
    return tuple(int(hex[i : i + 2], 16) / 255 for i in (1, 3, 5))


def pdf(plan, out, tmp):
    with fitz.open() as doc:
        for draft in plan.pages:
            p = doc.new_page(width=plan.w, height=plan.h)
            for op in draft.ops:
                if op[0] == "r":
                    _, x, y, w, h, col = op
                    p.draw_rect((x, y, x + w, y + h), color=None, fill=rgb(col))
                else:
                    _, x, y, s, size, f, col, _ = op
                    p.insert_text(
                        (x, y),
                        s,
                        fontname=f,
                        fontfile=str(Path(tmp) / (f + ".ttf")),
                        fontsize=size,
                        color=rgb(col),
                    )
        for i, draft in enumerate(plan.pages):
            for x, y, w, h, n in draft.links:
                doc[i].insert_link(
                    dict(
                        kind=fitz.LINK_GOTO,
                        **{"from": fitz.Rect(x, y, x + w, y + h)},
                        page=n - 1
                    )
                )
        doc.set_toc(plan.toc)
        doc.set_pagelayout("TwoPageRight")
        doc.set_metadata({k: plan.b[k] for k in ("title", "author")})
        doc.save(out / "book.pdf", garbage=4, deflate=True, no_new_id=True)
        for name, width in [("cover", 1480), ("thumb", 300)]:
            scale = width / plan.w
            doc[0].get_pixmap(matrix=fitz.Matrix(scale, scale)).save(
                out / (name + ".jpg"), jpg_quality=94
            )


def build(data, out):
    b = normalize(data)
    out.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        faces = fonts(tmp, b)
        paper, phone = [Composer(b, faces, small).compose() for small in [False, True]]
        pdf(paper, out, tmp)
        export(paper, phone, out, Path(tmp))
        return {
            name: dict(pages=len(p.pages), items=p.report)
            for name, p in [("a5", paper), ("phone", phone)]
        }


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root / "scripts"))
    from press.discover import strict

    data = strict(
        sys.stdin.buffer.read()
        if sys.argv[1] == "-"
        else Path(sys.argv[1]).read_bytes()
    )
    print(json.dumps(build(data, Path(sys.argv[2])), ensure_ascii=False))
