import io
import os

import pytest
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.ttGlyphPen import TTGlyphPen

from glyph_core.source import Typeface

os.environ["QT_QPA_PLATFORM"] = "offscreen"


def fixture_font(ttf=True):
    """Build a deliberately incomplete, original geometric test alphabet."""
    fb = FontBuilder(1000, isTTF=ttf)
    names = [".notdef", "space", "A", "B"]
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap({32: "space", 65: "A", 66: "B"})
    glyphs = {}
    for name in names:
        pen = TTGlyphPen(None) if ttf else T2CharStringPen(600, None)
        if name != "space":
            pen.moveTo((50, 0))
            pen.lineTo((250, 700))
            pen.lineTo((350, 700))
            pen.lineTo((550, 0))
            pen.closePath()
        glyphs[name] = pen.glyph() if ttf else pen.getCharString()
    if ttf:
        fb.setupGlyf(glyphs)
    else:
        fb.setupCFF(
            "Demo-Regular",
            {"FullName": "Demo Regular", "FamilyName": "Demo", "Weight": "Regular"},
            glyphs,
            {},
        )
    fb.setupHorizontalMetrics({k: (600, 50) for k in names})
    fb.setupHorizontalHeader(ascent=900, descent=-200)
    fb.setupNameTable(
        {
            "familyName": "Demo",
            "styleName": "Regular",
            "fullName": "Demo Regular",
            "psName": "Demo-Regular",
            "licenseDescription": "Test license text",
        }
    )
    fb.setupOS2(sTypoAscender=900, sTypoDescender=-200, usWinAscent=900, usWinDescent=200)
    fb.setupPost()
    buf = io.BytesIO()
    fb.save(buf)
    return buf.getvalue()


@pytest.fixture(params=["ttf", "otf"])
def face(request, tmp_path):
    path = tmp_path / ("Demo." + request.param)
    path.write_bytes(fixture_font(request.param == "ttf"))
    return Typeface(path)


@pytest.fixture
def patch(face):
    return {
        "schema": "glyph-workshop/1",
        "source_sha256": face.digest,
        "glyphs": [
            {
                "char": "Á",
                "op": "add",
                "advance": 600,
                "parts": [{"from": "A"}, {"path": "M200 745 L310 745 L425 860 L320 860 Z"}],
            },
            {"char": "B", "op": "replace", "advance": 660, "parts": [{"from": "B", "dx": 30}]},
        ],
    }
