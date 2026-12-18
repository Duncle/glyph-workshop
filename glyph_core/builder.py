"""Build a static font from a declarative, source-bound glyph patch."""

import io
import json
import math
import re
from pathlib import Path

from fontTools import subset
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import DecomposingRecordingPen, RecordingPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont

from .languages import characters, label
from .source import Typeface, filename, read_limited

SCHEMA = "glyph-workshop/1"


def load_patch(path):
    return json.loads(read_limited(path, 8 * 1024 * 1024).decode("utf-8-sig"))


def integer(v, limit=16000):
    if type(v) is not int or abs(v) > limit:
        raise ValueError("Нужны целые значения в единицах шрифта.")
    return v


def outlines(src, entry):
    # Components always refer to the unmodified source, even for replacements.
    parts = entry["parts"]
    if not isinstance(parts, list) or not 1 <= len(parts) <= 128:
        raise ValueError("Задайте от 1 до 128 частей контура.")
    rec = RecordingPen()
    for part in parts:
        if ("from" in part) == ("path" in part):
            raise ValueError("Укажите один источник контура (from или path).")
        pen = TransformPen(rec, (1, 0, 0, 1, integer(part.get("dx", 0)), integer(part.get("dy", 0))))
        if "from" in part:
            base = part["from"]
            if base not in src.cmap:
                raise ValueError(f"Основа «{base}» отсутствует.")
            original = DecomposingRecordingPen(src.glyphs)
            src.glyphs[src.cmap[base]].draw(original)
            original.replay(pen)
        else:
            d = part["path"]
            if (
                not isinstance(d, str)
                or len(d) > 60000
                or not re.fullmatch(r"[MLHVQCZmlhvqcz .,\d\n\t+-]+", d)
            ):
                raise ValueError("Нужны закрытые SVG-контуры M L H V Q C Z.")
            parse_path(d, pen)
    if not rec.value or len(rec.value) > 20000 or any(op == "endPath" for op, _ in rec.value):
        raise ValueError("Пустой, незакрытый или слишком сложный контур.")
    for op, points in rec.value:
        for point in points:
            if point and not all(math.isfinite(v) and abs(v) <= 16000 for v in point):
                raise ValueError("Координата за пределами допустимого диапазона.")
    bounds = BoundsPen(None)
    rec.replay(bounds)
    if not bounds.bounds or bounds.bounds[0] >= bounds.bounds[2] or bounds.bounds[1] >= bounds.bounds[3]:
        raise ValueError("Нет видимого контура.")
    return rec, bounds.bounds


def apply_patch(src, tt, patch):
    if src.variable or "CFF2" in tt or ("CFF " in tt and hasattr(tt["CFF "].cff.topDictIndex[0], "ROS")):
        raise ValueError("Патчи поддерживаются для статических TrueType и CFF1 без CID.")
    if patch["schema"] != SCHEMA or patch["source_sha256"] != src.digest:
        raise ValueError("Патч предназначен для другого шрифта или версии формата.")
    changes = patch["glyphs"]
    if not isinstance(changes, list) or not 1 <= len(changes) <= 1024:
        raise ValueError("В патче должно быть от 1 до 1024 глифов.")
    # Load tables before adding glyphs. Some use the old glyph order on decompile.
    order = list(tt.getGlyphOrder())
    hmtx = tt["hmtx"]
    tables = [t for t in tt["cmap"].tables if t.isUnicode() and t.format in (4, 12)]
    if not tables:
        raise ValueError("Нет подходящей таблицы cmap.")
    if "glyf" in tt:
        glyf = tt["glyf"]
    else:
        cff = tt["CFF "].cff.topDictIndex[0]
        strings = cff.CharStrings
    touched = set()
    warnings = []
    for entry in changes:
        c = entry["char"]
        if not isinstance(c, str) or len(c) != 1 or not characters(c) or c in touched or c.isspace():
            raise ValueError("Нужен один уникальный видимый символ.")
        touched.add(c)
        replace = c in src.coverage
        if entry.get("op") != ("replace" if replace else "add"):
            raise ValueError(f"Для {c} проверьте операцию add/replace.")
        if replace and list(src.cmap.values()).count(src.cmap[c]) > 1:
            raise ValueError(f"У {c} общий глиф с другими кодами. Замена остановлена.")
        if ord(c) > 65535 and not any(t.format == 12 for t in tables):
            raise ValueError("Нет таблицы для символов за пределами BMP.")
        name = src.cmap[c] if replace else f"gw{ord(c):04X}"
        while not replace and name in order:
            name += "_"
        width = integer(entry["advance"])
        if width < 0:
            raise ValueError("Ширина не может быть отрицательной.")
        rec, (x, y, r, top) = outlines(src, entry)
        if top > src.asc or y < src.desc:
            warnings.append(f"{c} выходит за вертикальные метрики строки")
        if x < 0 or r > width:
            warnings.append(f"{c} выходит за ширину глифа")
        if "glyf" in tt:
            pen = TTGlyphPen(None)
            rec.replay(Cu2QuPen(pen, max_err=max(0.5, src.upem / 2000)))
            glyf[name] = pen.glyph()
        else:
            private = cff.Private
            pen = T2CharStringPen(width - getattr(private, "nominalWidthX", 0), None)
            rec.replay(pen)
            cs = pen.getCharString(private, strings.globalSubrs)
            if not replace:
                cff.charset.append(name)
                if strings.charStringsAreIndexed:
                    idx = strings.charStringsIndex
                    strings.charStrings[name] = len(idx)
                    idx.append(cs)
                else:
                    strings.charStrings[name] = cs
            else:
                strings[name] = cs
        hmtx[name] = (width, round(x))
        if not replace:
            order.append(name)
            for table in tables:
                if table.format == 12 or ord(c) < 65535:
                    table.cmap[ord(c)] = name
    tt.setGlyphOrder(order)
    tt["maxp"].numGlyphs = len(order)
    if "OS/2" in tt:
        tt["OS/2"].recalcUnicodeRanges(tt)
    return touched, warnings


def rename(tt, family, style):
    family = family.strip()
    if not family or len(family) > 64 or not family.isprintable():
        raise ValueError("Задайте новое название семейства до 64 знаков.")
    ps = re.sub("[^A-Za-z0-9-]", "", filename(family + "-" + style))[:63]
    if not ps or not re.search("[a-zA-Z]", family):
        raise ValueError("Добавьте латинские буквы в название семейства.")
    table = tt["name"]
    names = {
        1: family,
        2: style,
        3: ps + ";GlyphWorkshop",
        4: family + " " + style,
        6: ps,
        16: family,
        17: style,
    }
    for key, value in names.items():
        table.removeNames(nameID=key)
        table.setName(value, key, 3, 1, 0x409)
        if value.isascii():
            table.setName(value, key, 1, 0, 0)
    if "CFF " in tt:
        cff = tt["CFF "].cff
        cff.fontNames[0] = ps
        top = cff.topDictIndex[0]
        top.FamilyName = family.encode("ascii", "ignore").decode()
        top.FullName = names[4].encode("ascii", "ignore").decode()


def build(src, family, patch=None, keep=None):
    if family.strip().casefold() == src.family.casefold():
        raise ValueError("Для копии нужно другое название семейства.")
    if src.variable or "CFF2" in src.tt:
        raise ValueError("Для сборки выберите статический шрифт.")
    tt = TTFont(io.BytesIO(src.data), recalcTimestamp=False)
    touched, warnings = apply_patch(src, tt, patch) if patch is not None else (set(), [])
    expected = src.coverage | touched
    if keep is not None:
        expected &= set(keep) | touched
        if not expected:
            raise ValueError("Нет символов для сборки.")
        opts = subset.Options()
        opts.name_IDs = ["*"]
        opts.name_languages = ["*"]
        opts.name_legacy = True
        opts.layout_features = ["*"]
        job = subset.Subsetter(options=opts)
        job.populate(unicodes=[ord(c) for c in expected])
        job.subset(tt)
    if "DSIG" in tt:
        del tt["DSIG"]
    rename(tt, family, src.style)
    result = io.BytesIO()
    tt.save(result)
    out = Typeface(Path(filename(family) + src.ext), result.getvalue())
    if not expected <= out.coverage:
        raise ValueError(
            "После сборки потеряны символы " + ", ".join(map(label, sorted(expected - out.coverage)[:10]))
        )
    for c in touched:
        if not out.detail(c)["bounds"] or not out.shape(c) or not out.shape(c)[0][0].codepoint:
            raise ValueError(f"{c} не отображается после сборки.")
    return out, warnings
