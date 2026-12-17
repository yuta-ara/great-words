from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.fontBuilder import FontBuilder


def convert(font, target):
    gl = font.getGlyphSet()
    b = FontBuilder(font["head"].unitsPerEm, isTTF=True)
    b.setupGlyphOrder(font.getGlyphOrder())
    b.setupCharacterMap(font.getBestCmap())
    d = {}
    for name in font.getGlyphOrder():
        p = TTGlyphPen(None)
        gl[name].draw(Cu2QuPen(p, 1, reverse_direction=True))
        d[name] = p.glyph()
    b.setupGlyf(d)
    b.setupHorizontalMetrics(font["hmtx"].metrics)
    b.setupHorizontalHeader(ascent=880, descent=-120)
    b.setupNameTable(
        {
            "familyName": "Araki Proof " + target.split("/")[-1][0],
            "styleName": "Regular",
            "psName": "ArakiProof-" + target.split("/")[-1][0],
            "fullName": "Araki Proof " + target.split("/")[-1][0],
            "copyright": font["name"].getDebugName(0) or "Adobe",
            "licenseDescription": font["name"].getDebugName(13)
            or "SIL Open Font License 1.1",
        }
    )
    b.setupOS2(
        sTypoAscender=880, sTypoDescender=-120, usWinAscent=1160, usWinDescent=290
    )
    b.font.recalcTimestamp = False
    b.font["head"].created = b.font["head"].modified = 3786912000
    b.setupPost()
    b.setupMaxp()
    b.save(target)
