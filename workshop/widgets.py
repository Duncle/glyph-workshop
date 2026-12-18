"""Shared layout primitives for the desktop shell."""

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from glyph_core.languages import LANGS, characters

from .art import GREEN, INK, MUTED, ORANGE, icon, ui

STYLE = """
QWidget { color:#20242c; font-family:"Segoe UI"; font-size:14px; outline:0; }
QMainWindow, QDialog, QWidget#main { background:#f6f6f3; }
QFrame#card { background:#ffffff; border:1px solid #e3e3df; border-radius:14px; }
QFrame#top { background:#ffffff; border-bottom:1px solid #e3e3df; }
QFrame#side { background:#202127; }
QFrame#side QLabel { color:#f6f6f6; }
QWidget#side QPushButton { text-align:left; background:transparent; color:#c4c6ce; border:none; font-size:14px; padding:0 12px; }
QWidget#side QPushButton:hover { background:#303138; color:#fff; }
QWidget#side QPushButton:checked { background:#37383f; color:white; font-weight:600; }
QWidget#side QPushButton:focus { border:1px solid #6f717b; }
QPushButton { background:white; border:1px solid #dcddd9; border-radius:8px; padding:0 14px; font-weight:600; }
QPushButton:hover { background:#f4f4f2; border-color:#c3c4c1; }
QPushButton:pressed { background:#e9e9e7; }
QPushButton:focus, QComboBox:focus, QLineEdit:focus,QPlainTextEdit:focus { border:1px solid #f07958; }
QPushButton#primary { color:white; background:#e4512a; border:1px solid #d84620; }
QPushButton#primary:hover { background:#ce401c; }
QPushButton#ghost { background:transparent; border:0; color:#52565e; padding:0 8px; }
QPushButton#ghost:hover { background:#e9e9e6; }
QPushButton:checked { background:#fff0e9; color:#cb4522; border-color:#f59b83; }
QPushButton:disabled, QPushButton#primary:disabled {background:#ededeb; color:#a0a3a6; border-color:#e2e2e2;}
QLineEdit,QPlainTextEdit,QComboBox,QSpinBox { background:white; border:1px solid #dcdedc; border-radius:7px; padding:6px 9px; selection-background-color:#ffd1c2; selection-color:#482419; }
QComboBox, QSpinBox { padding-right:22px; }
QComboBox::drop-down { border:0; width:24px; }
QSpinBox::up-button,QSpinBox::down-button {border:0; width:21px; background:#f7f7f5; margin:1px;}
QSpinBox::up-button:hover,QSpinBox::down-button:hover {background:#ffe0d2;}
QSpinBox::up-arrow,QSpinBox::down-arrow {width:9px; height:8px;}
QCheckBox {spacing:7px; padding:2px 0;}
QCheckBox::indicator {width:17px;height:17px;}
QScrollArea, QListWidget, QListView, QTableView {background:transparent; border:0;}
QListWidget::item {padding:6px; border-radius:6px; }
QListWidget::item:selected {background:#ffeadf; color:#29282a;}
QScrollBar:vertical {border:0; width:10px; background:transparent; margin:0;}
QScrollBar::handle:vertical {background:#c9cac9; min-height:32px; border-radius:4px;}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {height:0;}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {background:transparent;}
QSlider::groove:horizontal {background:#dededa; height:4px; border-radius:2px;}
QSlider::sub-page:horizontal {background:#f06b44; border-radius:2px;}
QSlider::handle:horizontal {background:#ed5e34; border:1px solid #d34b26; width:14px; margin:-6px 0; border-radius:7px;}
QToolTip {color:white;background:#25262b;border:0;padding:5px;}
QMenu, QComboBox QAbstractItemView {background:white;border:1px solid #e1e1dc;padding:4px;selection-background-color:#feebe4; selection-color:#23252b;}
QMenu::item {padding:8px 26px 8px 12px;}
QMenu::item:selected {background:#ffede7;}
QMenu::indicator {width:0;}
QPushButton::menu-indicator {image:none;}
QMenu::separator {height:1px; background:#eeeeea; margin:4px;}
QTabWidget::pane {border:0;}
QTabBar::tab {padding:10px 20px; border-bottom:2px solid #dededa;}
QTabBar::tab:selected {border-bottom:2px solid #e4512a; font-weight:bold;}
"""


class Dropdown(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        icon("down", MUTED).paint(p, self.width() - 23, (self.height() - 16) // 2, 16, 16)
        p.end()


class NumberBox(QSpinBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setPen(QPen(QColor(MUTED), 1.3))
        x = self.width() - 11
        for sign, y in [(1, self.height() // 4), (-1, self.height() * 3 // 4)]:
            p.drawLine(x - 4, y, x + 4, y)
            if sign > 0:
                p.drawLine(x, y - 4, x, y + 4)
        p.end()


def layout(owner=None, horizontal=False, pad=0, gap=10):
    obj = (QHBoxLayout if horizontal else QVBoxLayout)(owner)
    obj.setContentsMargins(*((pad,) * 4 if isinstance(pad, int) else pad))
    obj.setSpacing(gap)
    return obj


def row(parent=None, gap=10, pad=0):
    obj = layout(None, True, pad, gap)
    if parent is not None:
        parent.addLayout(obj)
    return obj


def card(parent, pad=18, gap=12, weight=0):
    box = QFrame()
    box.setObjectName("card")
    parent.addWidget(box, weight)
    return layout(box, pad=pad, gap=gap)


def txt(value, size=14, color=INK, weight=400, wrap=False):
    obj = QLabel(str(value))
    obj.setTextFormat(Qt.PlainText)
    obj.setStyleSheet(
        f"QLabel {{ font-size:{size}px; color:{color}; font-weight:{weight}; background:transparent; }}"
    )
    obj.setWordWrap(wrap)
    return obj


def button(text, action=None, ico="", kind="", tip="", h=37):
    obj = QPushButton(text)
    obj.setAutoDefault(False)
    obj.setObjectName(kind)
    if ico:
        obj.setIcon(icon(ico, "white" if kind == "primary" else "#454953"))
        obj.setIconSize(QSize(17, 17))
        if text:
            obj.setText(" " + text)
        else:
            obj.setFixedWidth(h)
            obj.setStyleSheet("padding:0;")
    obj.setFixedHeight(h)
    obj.setCursor(Qt.PointingHandCursor)
    if tip:
        obj.setToolTip(tip)
        obj.setAccessibleName(tip)
    if action is not None:
        obj.clicked.connect(lambda _: action())
    return obj


def field(text="", placeholder=""):
    w = QLineEdit(text)
    w.setPlaceholderText(placeholder)
    w.setClearButtonEnabled(True)
    w.setMinimumHeight(36)
    return w


def pill(value, fg=ORANGE, bg="#fff0eb"):
    lab = txt(value)
    lab.setStyleSheet(
        f"color:{fg}; background:{bg}; font-weight:600; font-size:12px; padding:4px 8px; border-radius:6px;"
    )
    lab.setAlignment(Qt.AlignCenter)
    return lab


def scroll(parent):
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    inner = QWidget()
    area.setWidget(inner)
    inner.setStyleSheet("QWidget {background:transparent;}")
    parent.addWidget(area, 1)
    return layout(inner, gap=0)


def title(parent, heading, info=""):
    bar = row(parent)
    bar.addWidget(txt(heading, 25, INK, 650))
    bar.addStretch()
    if info:
        parent.addWidget(txt(info, 13, MUTED, wrap=True))
    return bar


def divider(parent):
    d = QFrame()
    d.setFixedHeight(1)
    d.setStyleSheet("background:#ededeb;")
    parent.addWidget(d)


def report_error(parent, error):
    box = QMessageBox(QMessageBox.Warning, "Glyph Workshop", "", parent=parent)
    box.setTextFormat(Qt.PlainText)
    box.setText(str(error)[:1600] or type(error).__name__)
    box.exec()


def pick(parent, title, options, selected):
    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    dlg.setMinimumWidth(440)
    dlg.resize(480, 535)
    panel = layout(dlg, pad=20, gap=16)
    bar = row(panel)
    bar.addWidget(txt(title, 20, INK, 600))
    bar.addStretch()
    box = QListWidget()
    panel.addWidget(box, 1)
    for k, s in options.items():
        item = QListWidgetItem(s)
        item.setData(Qt.UserRole, k)
        item.setCheckState(Qt.Checked if k in selected else Qt.Unchecked)
        box.addItem(item)
    items = [box.item(i) for i in range(box.count())]
    bar.addWidget(button("Все", lambda: [x.setCheckState(Qt.Checked) for x in items], kind="ghost"))
    bar.addWidget(button("Снять", lambda: [x.setCheckState(Qt.Unchecked) for x in items], kind="ghost"))
    buttons = row(panel)
    buttons.addStretch()
    buttons.addWidget(button("Отмена", dlg.reject))
    buttons.addWidget(button("Применить", dlg.accept, "check", "primary"))
    if dlg.exec():
        return [x.data(Qt.UserRole) for x in items if x.checkState() == Qt.Checked]


class Hero(QWidget):
    clicked = Signal()

    def __init__(self, renderer):
        super().__init__()
        self.r = renderer
        self.setMinimumHeight(130)
        self.setMaximumHeight(176)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Открыть образцы текста")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def mouseReleaseEvent(self, event):
        self.clicked.emit()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.r
        f = r.font
        w, h = self.width(), self.height()
        face = "Aa" if {"A", "a"} <= f.coverage else "".join(sorted(f.coverage - {" "}))[:2]
        panel = int(w * 0.60)
        p.save()
        p.setClipRect(panel, 0, w - panel, h)
        p.fillRect(panel, 0, w - panel, h, QColor("#fff6ef"))
        p.setPen(QPen(QColor("#f9e6d9"), 0.8))
        for x in range(panel, w, 18):
            p.drawLine(x, 0, x, h)
        for y in range(h // 2 % 18, h, 18):
            p.drawLine(panel, y, w, y)
        size = min(h * 1.03, (w - panel - 24) / max(1, r.width(face, 1)))
        base = h * 0.5 + size * 0.338
        color = "#df522f"
        for y in (base - size * 0.7, base - size * 0.47, base):
            p.setPen(QPen(QColor("#f2af97"), 1, Qt.DashLine))
            p.drawLine(QPointF(panel, y), QPointF(w, y))
        r.draw(p, QRectF(panel, 0, w - panel, h), face, size, color, center=True, baseline=base)
        p.restore()
        p.setPen(QColor(MUTED))
        p.setFont(ui(12, 600))
        p.drawText(26, 29, "ГАРНИТУРА")
        box = QRectF(25, 34, panel - 40, h - 71)
        if characters(f.family) <= f.coverage:
            r.draw(p, box, f.family, min(61, h * 0.4), fit=True)
        else:
            p.setFont(ui(34, 600))
            p.setPen(QColor(INK))
            p.drawText(
                box, Qt.AlignVCenter, p.fontMetrics().elidedText(f.family, Qt.ElideRight, int(box.width()))
            )
        p.setFont(ui(14, 500))
        p.setPen(QColor("#636873"))
        p.drawText(
            26,
            h - 20,
            p.fontMetrics().elidedText(
                f.style + "    /    " + f.ext[1:].upper() + "    /    " + f"{len(f.data) / 1024:,.0f} КБ",
                Qt.ElideRight,
                panel - 40,
            ),
        )
        p.end()


class LanguageRow(QWidget):
    clicked = Signal(str)

    def __init__(self, renderer, key):
        super().__init__()
        self.r = renderer
        self.key = key
        self.setFixedHeight(57)
        self.setCursor(Qt.PointingHandCursor)
        alphabet = set(LANGS[key].alphabet)
        self.missing = alphabet - renderer.font.coverage
        self.total = len(alphabet)
        self.setToolTip(
            ("Нет " + " ".join(sorted(self.missing)) if self.missing else "Все буквы есть")
            + " · Открыть пример"
        )

    def mouseReleaseEvent(self, event):
        self.clicked.emit(self.key)

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        if self.underMouse():
            p.fillRect(self.rect(), QColor("#fafaf7"))
        p.setPen(QColor("#efefec"))
        p.drawLine(18, h - 1, w - 18, h - 1)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#f1f2f3"))
        p.drawRoundedRect(QRectF(20, 14, 36, 28), 6, 6)
        p.setPen(QColor("#666c74"))
        p.setFont(ui(12, 600))
        p.drawText(QRectF(20, 14, 36, 28), Qt.AlignCenter, self.key.upper())
        p.setFont(ui(14, 600))
        p.setPen(QColor(INK))
        p.drawText(69, 34, LANGS[self.key].title)
        miss = len(self.missing)
        color = ORANGE if miss else GREEN
        x = w - 243
        box = QRectF(205, 4, x - 223, h - 8)
        text = LANGS[self.key].sample
        if box.width() > 18:
            if self.r.width(text, 20) > box.width() - 5:
                suffix = "…" if "…" in self.r.font.coverage else "..."
                while len(text) > 1 and self.r.width(text + suffix, 20) > box.width() - 5:
                    text = text[:-1]
                text = text.rstrip() + suffix
            self.r.draw(p, box, text, 20)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#e9eae6"))
        p.drawRoundedRect(QRectF(x, 25, 100, 6), 3, 3)
        p.setBrush(QColor(color))
        f = 1 - miss / self.total
        p.drawRoundedRect(QRectF(x, 25, 100 * f, 6), 3, 3)
        p.setFont(ui(13, 600))
        p.setPen(QColor(color))
        p.drawText(QRectF(x + 104, 0, 48, h), Qt.AlignVCenter | Qt.AlignRight, str(int(f * 100)) + "%")
        p.setFont(ui(12))
        p.setPen(QColor(MUTED))
        p.drawText(
            QRectF(x + 153, 0, 70, h),
            Qt.AlignVCenter | Qt.AlignRight,
            f"{self.total - miss} / {self.total}",
        )
        p.end()
