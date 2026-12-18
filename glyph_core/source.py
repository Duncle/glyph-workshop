import csv
import hashlib
import io
import json
import re
from functools import cached_property
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

MAX_FONT = 100 * 1024 * 1024
MAX_SAMPLES = 50000
MAX_TEXT = 2500000


def read_limited(path, limit):
    path = Path(path)
    if path.stat().st_size > limit:
        raise ValueError(f"Файл превышает лимит {limit // 1048576} МБ.")
    return path.read_bytes()


class Typeface:
    """Immutable original bytes. Mutating operations always open their own font."""

    def __init__(self, path, data=None):
        self.path = Path(path)
        self.data = read_limited(path, MAX_FONT) if data is None else data
        tt = self.tt = TTFont(io.BytesIO(self.data))
        if tt.flavor or not any(table in tt for table in ("glyf", "CFF ", "CFF2")):
            raise ValueError("Откройте отдельный контурный TTF или OTF.")
        self.ext = ".ttf" if "glyf" in tt else ".otf"
        self.upem = int(tt["head"].unitsPerEm)
        self.asc = tt["hhea"].ascent
        self.desc = tt["hhea"].descent
        self.family = tt["name"].getBestFamilyName() or self.path.stem
        self.style = tt["name"].getBestSubFamilyName() or "Regular"
        self.license = tt["name"].getDebugName(13) or ""
        self.url = tt["name"].getDebugName(14) or ""
        self.cmap = {
            chr(i): name
            for i, name in (tt.getBestCmap() or {}).items()
            if name != ".notdef" and 0 <= i <= 0x10FFFF and not 0xD800 <= i <= 0xDFFF
        }
        if not self.cmap or not self.upem:
            raise ValueError("У файла нет пригодной таблицы Unicode.")
        self.coverage = set(self.cmap)
        self.digest = hashlib.sha256(self.data).hexdigest()
        self.face = hb.Face(self.data)
        self.hb = hb.Font(self.face)
        self.variable = "fvar" in tt

    @cached_property
    def glyphs(self):
        return self.tt.getGlyphSet()

    def detail(self, char):
        name = self.cmap[char]
        pen = BoundsPen(self.glyphs)
        self.glyphs[name].draw(pen)
        advance, bearing = self.tt["hmtx"][name]
        return dict(char=char, glyph=name, advance=advance, left=bearing, bounds=pen.bounds)

    def svg(self, char):
        pen = SVGPathPen(self.glyphs)
        self.glyphs[self.cmap[char]].draw(pen)
        x, y, right, top = self.detail(char)["bounds"] or (0, 0, 0, 0)
        x, y = min(0, x), min(self.desc, y)
        top = max(self.asc, top)
        right = max(self.tt["hmtx"][self.cmap[char]][0], right, 1)
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {-top} {right - x} {top - y}">'
            f'<path transform="scale(1,-1)" d="{pen.getCommands()}"/></svg>'
        )

    def shape(self, text):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.hb, buf)
        return list(zip(buf.glyph_infos, buf.glyph_positions or []))


def checked_samples(samples):
    if not isinstance(samples, list) or not samples or len(samples) > MAX_SAMPLES:
        raise ValueError("Ожидается от 1 до 50 000 строк.")
    size = 0
    for row in samples:
        if not isinstance(row, (tuple, list)) or len(row) != 2 or not all(isinstance(s, str) for s in row):
            raise ValueError("Некорректная запись текста.")
        size += len(row[0]) + len(row[1])
    if size > MAX_TEXT:
        raise ValueError("Слишком много текста. Выберите меньше столбцов.")
    return [(label, value) for label, value in samples]


def parse_text(path, columns=None):
    """Return column names on first CSV pass. JSON imports leaf strings, never keys."""
    path = Path(path)
    text = read_limited(path, 12 * 1024 * 1024).decode("utf-8-sig")
    out = []
    if path.suffix.lower() in (".csv", ".tsv"):
        first = text.partition("\n")[0]
        sep = max(",;\t", key=first.count)
        rows = csv.reader(io.StringIO(text, newline=""), delimiter=sep, strict=True)
        headers = next(rows, [])
        if not headers or len(headers) > 512:
            raise ValueError("Нужна строка заголовков CSV (до 512 колонок).")
        if columns is None:
            return headers
        start = headers[0].lower() in {"key", "id", "ключ", "name", "code"}
        for n, row in enumerate(rows, 2):
            if not row:
                continue
            if len(row) != len(headers):
                raise ValueError(f"Строка {n} не соответствует заголовку.")
            for i in columns:
                if row[i].strip():
                    out.append((f"{headers[i]} / {row[0] if start else n}", row[i]))
            if len(out) > MAX_SAMPLES:
                raise ValueError("Больше 50 000 строк.")
    elif path.suffix.lower() == ".json":

        def walk(v, key):
            if len(out) > MAX_SAMPLES:
                raise ValueError("Больше 50 000 строк.")
            if isinstance(v, str) and v.strip():
                out.append((key, v))
            elif isinstance(v, dict):
                for k, item in v.items():
                    walk(item, f"{key}.{k}" if key else k)
            elif isinstance(v, list):
                for n, item in enumerate(v):
                    walk(item, f"{key}[{n}]")

        walk(json.loads(text), "")
    else:
        out = [(str(n), s) for n, s in enumerate(text.splitlines(), 1) if s.strip()]
    return checked_samples(out)


def filename(name):
    return re.sub(r"[^\w-]+", "-", name).strip("-")[:60] or "font"


def write_new(path, data, protected=()):
    path = Path(path)
    if any(
        path.resolve() == Path(p).resolve() or (path.exists() and Path(p).exists() and path.samefile(p))
        for p in protected
    ):
        raise ValueError("Исходный шрифт защищён. Выберите другое имя.")
    if path.exists():
        raise ValueError("Файл уже существует. Выберите новое имя.")
    with path.open("xb") as f:
        try:
            f.write(data)
        except Exception:
            f.close()
            path.unlink(missing_ok=True)
            raise
