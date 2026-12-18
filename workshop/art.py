"""Application artwork and strict outline renderer. No system font installation."""

import math
from functools import lru_cache

from fontTools.pens.basePen import BasePen
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer

from glyph_core.languages import label

INK = "#20242c"
MUTED = "#717680"
ACCENT = "#f05a32"
ORANGE = "#dc4822"
EDGE = "#e5e5e1"
GREEN = "#16856c"
RED = "#c13e31"
ICONS = {
    "overview": "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
    "grid": "M4 3h16q1 0 1 1v16q0 1-1 1H4q-1 0-1-1V4q0-1 1-1z M9 3v18 M15 3v18 M3 9h18 M3 15h18",
    "type": "M3 6V3h14v3 M10 3v17 M7 20h6 M14 11h8 M18 11v9 M16 20h4",
    "compare": "M12 2v20 M8 5H4q-1 0-1 1v12q0 1 1 1h4 M16 5h4q1 0 1 1v12q0 1-1 1h-4 M7 10l-2 2 2 2 M17 10l2 2-2 2",
    "folder": "M2 19V5q0-1 1-1h6l2 3h9q1 0 1 1v2 M2 19l3-8h17l-3 9H3z",
    "new": "M4 4h7l3 3h6v5 M4 4v15h8 M18 13v8 M14 17h8",
    "spark": "M10 4q1 8 8 9-7 1-8 9-1-8-8-9 7-1 8-9z M18 1v7 M14.5 4.5h7",
    "build": "M4 7l8-4 8 4-8 4z M4 7v10l8 4 8-4V7 M12 11v10 M8 5l8 4",
    "down": "M6 9l6 6 6-6",
    "arrow": "M4 12h16 M14 6l6 6-6 6",
    "plus": "M5 12h14 M12 5v14",
    "close": "M6 6l12 12M6 18L18 6",
    "check": "M4 12l5 5L20 6",
    "more": "M4 11h1v1H4z M11 11h1v1h-1z M18 11h1v1h-1z",
    "copy": "M9 9h12v12H9z M5 15H3V3h12v2",
    "save": "M4 3h13l4 4v14H3V3h1 M8 3v6h8V3 M7 21v-8h10v8",
    "download": "M12 3v12 M6 9l6 6 6-6 M3 16v5h18v-5",
    "upload": "M12 16V4 M6 10l6-6 6 6 M3 16v5h18v-5",
    "globe": "M12 2a10 10 0 1 1 0 20a10 10 0 1 1 0-20 M2 12h20 M12 2q-9 10 0 20 9-10 0-20",
    "settings": "M3 6h4m4 0h10 M3 12h10m4 0h4 M3 18h4m4 0h10 M7 4h4v4H7z M13 10h4v4h-4z M7 16h4v4H7z",
    "help": "M12 2a10 10 0 1 1 0 20a10 10 0 1 1 0-20 M9 9a3 3 0 1 1 5 2q-2 1-2 3 M12 17v.3",
    "file": "M5 3h9l5 5v13H5z M13 3v6h6 M8 13h8 M8 17h5",
    "edit": "M4 16L17 3l4 4L8 20l-5 1z M14 6l4 4",
    "info": "M12 2a10 10 0 1 1 0 20a10 10 0 1 1 0-20 M12 11v6 M12 7v.5",
    "bin": "M4 6h16 M9 6V3h6v3 M6 6l1 15h10l1-15 M10 10v7 M14 10v7",
    "history": "M3 11a9 9 0 1 1 2 7 M3 5v6h6 M12 7v5l4 2",
}
LOGO = """<svg width="64" height="64" viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg"><rect x="1" y="1" width="62" height="62" rx="15" fill="#f46238"/><path fill="#fffaf4" d="M50 24H40C35 14 20 19 20 32C20 47 37 49 41 37H31V29H52V51H45L44 46C34 57 10 52 10 32C10 9 41 3 50 24Z"/><path d="M50 6V16 M45 11H55" stroke="white" stroke-width="3"/></svg>"""


def svg(data, size):
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    paint = QPainter(pix)
    QSvgRenderer(QByteArray(data.encode())).render(paint)
    paint.end()
    return pix


@lru_cache(maxsize=128)
def icon(name, color=INK):
    if name == "logo":
        return QIcon(svg(LOGO, 256))
    data = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{ICONS[name]}" stroke="{color}" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" fill="none"/></svg>'
    pix = svg(data, 64)
    result = QIcon(pix)
    result.addPixmap(pix, QIcon.Active)
    result.addPixmap(pix, QIcon.Selected)
    return result


def ui(px=14, weight=400, mono=False):
    f = QFont("Consolas" if mono else "Segoe UI")
    f.setPixelSize(px)
    f.setWeight(QFont.Weight(weight))
    return f


class PathPen(BasePen):
    def __init__(self):
        super().__init__(None)
        self.path = QPainterPath()
        self.path.setFillRule(Qt.WindingFill)

    def _moveTo(self, p):
        self.path.moveTo(*p)

    def _lineTo(self, p):
        self.path.lineTo(*p)

    def _curveToOne(self, p, q, r):
        self.path.cubicTo(*p, *q, *r)

    def _qCurveToOne(self, p, q):
        self.path.quadTo(*p, *q)

    def _closePath(self):
        self.path.closeSubpath()


class Renderer:
    def __init__(self, font):
        self.font = font
        self._paths = {}
        self._shapes = {}

    def path(self, gid):
        if gid not in self._paths:
            if len(self._paths) > 2048:
                self._paths.clear()
            pen = PathPen()
            self.font.hb.draw_glyph_with_pen(gid, pen)
            self._paths[gid] = pen.path
        return self._paths[gid]

    def shape(self, text):
        if text not in self._shapes:
            if len(self._shapes) > 384:
                self._shapes.clear()
            self._shapes[text] = [
                (g.codepoint, g.cluster, p.x_offset, p.y_offset, p.x_advance)
                for g, p in self.font.shape(text)
            ]
        return self._shapes[text]

    def width(self, text, size, spacing=0):
        seq = self.shape(text)
        return sum(i[-1] for i in seq) * size / self.font.upem + max(0, len(seq) - 1) * spacing

    def draw(
        self,
        p,
        box,
        text,
        size,
        color=INK,
        spacing=0,
        center=False,
        fit=False,
        fallback=None,
        guides=False,
        highlight=(),
        baseline=None,
    ):
        """Draw shaped glyphs from the actual source. Mark glyph 0 explicitly."""
        text = text.replace("\n", " ").replace("\t", " ").replace("\r", "")[:2000]
        if not text:
            return False
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(box)
        p.setClipRect(r, Qt.IntersectClip)
        width = self.width(text, size, spacing)
        if fit and width > r.width() and width:
            size *= r.width() / width
            width = self.width(text, size, spacing)
        scale = size / self.font.upem
        origin = r.x() + (r.width() - width) / 2 if center else r.x()
        base = baseline if baseline is not None else r.center().y() + size * 0.32
        if guides:
            p.setPen(QPen(QColor("#8196ac"), 0.75, Qt.DashLine))
            for y in (base - size * 0.7, base, base + size * 0.2):
                p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
        overflow = width > r.width()
        x = origin
        for gid, idx, dx, dy, advance in self.shape(text):
            char = text[idx]
            if not gid:
                w = max(size * 0.50, advance * scale)
                target = QRectF(x, base - size * 0.8, w - 1, size)
                p.setPen(QColor(RED))
                if not fallback:
                    p.fillRect(target, QColor("#ffe6de"))
                    p.drawRect(target.adjusted(1, 1, -1, -1))
                p.setFont(ui(max(8, round(size * (0.8 if fallback else 0.61)))))
                if fallback is not False:
                    p.drawText(target, Qt.AlignCenter, char)
                x += w + spacing
            else:
                path = self.path(gid)
                px = x + scale * dx
                py = base - scale * dy
                bounds = path.boundingRect()
                if not path.isEmpty():
                    overflow |= (
                        px + scale * bounds.right() > r.right() + 0.5
                        or py - scale * bounds.bottom() < r.top() - 0.5
                        or py - scale * bounds.top() > r.bottom() + 0.5
                        or px + scale * bounds.left() < r.left() - 0.5
                    )
                p.save()
                p.translate(px, py)
                p.scale(scale, -scale)
                p.fillPath(path, QColor(ACCENT if char in highlight else color))
                p.restore()
                x += advance * scale + spacing
            if x > r.right() + 1:
                overflow = True
                break
        p.restore()
        return overflow

    def contact_sheet(self, task):
        chars = task.refs + list(task.targets)
        rows = math.ceil(len(chars) / 10)
        image = QImage(1200, 128 + rows * 125, QImage.Format_RGB32)
        image.fill(QColor("#f5f5f2"))
        p = QPainter(image)
        p.setFont(ui(30, 600))
        p.drawText(28, 53, self.font.family + "   /   " + self.font.style)
        p.setFont(ui(18))
        p.drawText(
            28, 89, "References and targets   ·   Red = missing (system preview)   ·   Orange = revision"
        )
        for i, c in enumerate(chars):
            x = 25 + (i % 10) * 115
            y = 110 + (i // 10) * 125
            p.fillRect(x, y, 111, 121, QColor("white"))
            self.draw(
                p,
                QRectF(x + 5, y + 4, 101, 86),
                c,
                59,
                center=True,
                fit=True,
                guides=True,
                highlight=task.targets,
            )
            p.setPen(QColor(MUTED))
            p.setFont(ui(16, 400, True))
            p.drawText(QRectF(x, y + 87, 111, 25), Qt.AlignCenter, label(c))
        p.end()
        out = QByteArray()
        buf = QBuffer(out)
        buf.open(QIODevice.WriteOnly)
        if not image.save(buf, "PNG"):
            raise ValueError("Не удалось создать PNG.")
        return bytes(out)
