import unicodedata as ud

from PySide6.QtCore import QAbstractListModel, QModelIndex, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QListView,
    QPlainTextEdit,
    QStyledItemDelegate,
    QWidget,
)

from glyph_core.languages import label

from .art import GREEN, INK, MUTED, ORANGE, RED, ui
from .widgets import Dropdown, button, card, divider, field, layout, row, title, txt


class CharModel(QAbstractListModel):
    def __init__(self, parent):
        super().__init__(parent)
        self.items = []

    def rowCount(self, parent=QModelIndex()):
        return len(self.items) if not parent.isValid() else 0

    def data(self, index, role):
        if not index.isValid() or index.row() >= len(self.items):
            return
        c = self.items[index.row()]
        if role == Qt.DisplayRole:
            return c
        if role in (Qt.ToolTipRole, Qt.AccessibleTextRole):
            return label(c) + "  " + ud.name(c, "")

    def reset(self, items):
        self.beginResetModel()
        self.items = items
        self.endResetModel()


class GlyphCell(QStyledItemDelegate):
    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner

    def sizeHint(self, option, index):
        return QSize(78, 87)

    def paint(self, p, option, index):
        win = self.owner.win
        c = index.data()
        if not c:
            return
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(option.rect).adjusted(3, 3, -3, -3)
        chosen = c in win.notes
        missing = c not in win.source.coverage
        added = win.other and c in win.other.coverage and missing
        color = GREEN if added else RED if missing else INK
        selected = self.owner.current == c
        p.setBrush(QColor("#eaf7f1" if added else "#fff4ef" if missing else "#ffffff"))
        p.setPen(QPen(QColor(ORANGE if selected else "#e2e4e6"), 2 if selected else 1))
        p.drawRoundedRect(r, 8, 8)
        box = r.adjusted(6, 3, -6, -23)
        if missing and not added:
            p.setFont(ui(30))
            p.setPen(QColor(color))
            p.drawText(box, Qt.AlignCenter, c)
        else:
            (win.second if added else win.render).draw(p, box, c, 34, color, center=True, fit=True)
        p.setPen(QColor(color if missing else MUTED))
        p.setFont(ui(11, 400, True))
        p.drawText(r.adjusted(0, r.height() - 24, 0, -4), Qt.AlignCenter, label(c))
        if chosen:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(ORANGE))
            p.drawEllipse(r.topRight() + QRectF(-10, 10, 0, 0).topLeft(), 4, 4)
        p.restore()


class Inspector(QWidget):
    def __init__(self, page):
        super().__init__()
        self.page = page
        self.setFixedHeight(123)

    def paintEvent(self, e):
        c = self.page.current
        if c:
            p = QPainter(self)
            win = self.page.win
            if c in win.source.coverage:
                win.render.draw(p, self.rect(), c, 100, guides=True, fit=True, center=True)
            elif win.other and c in win.other.coverage:
                win.second.draw(p, self.rect(), c, 100, GREEN, guides=True, fit=True, center=True)
            else:
                p.setPen(QColor(RED))
                p.setFont(ui(86))
                p.drawText(self.rect(), Qt.AlignCenter, c)
            p.end()


class Glyphs(QWidget):
    def __init__(self, win, missing=False):
        super().__init__()
        self.win = win
        self.current = None
        main = layout(self, gap=15)
        bar = title(main, "Карта глифов")
        self.count = txt("", 13, MUTED)
        bar.addWidget(self.count)
        bar.addWidget(button("Языки", win.languages, "globe"))
        line = row(main)
        self.search = field("", "Буква, U+00F1 или название Unicode")
        line.addWidget(self.search, 1)
        self.filter = Dropdown()
        self.filter.addItems(
            [
                "Все символы",
                "Только в шрифте",
                "Нужны для проекта",
                "Отсутствуют",
                "Добавлены в B",
                "Выбраны для ИИ",
            ]
        )
        self.filter.setCurrentIndex(3 if missing else 0)
        line.addWidget(self.filter)
        line.addWidget(button("Выбрать видимые", self.select_all, "plus"))
        content = row(main, 16)
        body = card(content, 10, 6, 1)
        self.list = QListView()
        self.list.setViewMode(QListView.IconMode)
        self.list.setMovement(QListView.Static)
        self.list.setResizeMode(QListView.Adjust)
        self.list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.list.setVerticalScrollMode(QListView.ScrollPerPixel)
        self.list.setUniformItemSizes(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.model = CharModel(self)
        self.list.setModel(self.model)
        self.list.setItemDelegate(GlyphCell(self))
        body.addWidget(self.list, 1)
        self.empty = txt("Нет символов по этому фильтру", 14, MUTED)
        self.empty.setAlignment(Qt.AlignCenter)
        body.addWidget(self.empty, 1)
        body.addWidget(
            txt("Красным показана системная подстановка   ·   Зелёным — новые в B", 12, MUTED, wrap=True)
        )
        side = card(content, 16, 9)
        side.parentWidget().setFixedWidth(248)
        self.name = txt("", 15, INK, 600)
        top = row(side)
        top.addWidget(self.name, 1)
        top.addWidget(button("", self.copy, "copy", "ghost", "Скопировать символ", 31))
        self.view = Inspector(self)
        side.addWidget(self.view)
        self.info = txt("", 13, MUTED, wrap=True)
        self.info.setMinimumHeight(78)
        side.addWidget(self.info)
        divider(side)
        side.addWidget(txt("Комментарий для ИИ", 13, INK, 600))
        self.note = QPlainTextEdit()
        self.note.setPlaceholderText("Например, уменьшить расстояние между точками")
        self.note.setMinimumHeight(60)
        self.note.setMaximumHeight(110)
        side.addWidget(self.note, 1)
        self.include = button("Добавить в задание", self.toggle)
        side.addWidget(self.include)
        self.search.textChanged.connect(self.refresh)
        self.filter.currentIndexChanged.connect(self.refresh)
        self.list.selectionModel().currentChanged.connect(self.inspect)
        self.list.doubleClicked.connect(lambda _: self.toggle())
        self.note.textChanged.connect(self.annotate)
        self.refresh()

    def refresh(self):
        src = self.win.source.coverage
        need = self.win.need
        added = self.win.other.coverage - src if self.win.other else set()
        pool = [
            src | need | added | set(self.win.notes),
            src,
            need,
            need - src,
            added,
            set(self.win.notes),
        ][self.filter.currentIndex()]
        q = self.search.text().strip()
        if len(q) == 1:
            pool = {q} if not q.isspace() else pool
        elif q:
            pool = {c for c in pool if q.upper() in label(c) or q.upper() in ud.name(c, "")}
        values = sorted(pool, key=ord)
        self.count.setText(f"{len(values):,} симв.")
        current = self.current
        self.model.reset(values)
        self.empty.setVisible(not values)
        self.list.setVisible(bool(values))
        if values:
            idx = (
                values.index(current)
                if current in values
                else next((i for i, c in enumerate(values) if not c.isspace()), 0)
            )
            self.list.setCurrentIndex(self.model.index(idx))
        else:
            self.inspect(QModelIndex())

    def inspect(self, index, *args):
        c = index.data()
        self.current = c
        self.note.blockSignals(True)
        self.note.setPlainText(self.win.notes.get(c, ""))
        self.note.blockSignals(False)
        self.note.setEnabled(bool(c and not c.isspace()))
        self.view.update()
        self.name.setText(label(c) if c else "Нет выбора")
        if not c:
            self.info.clear()
        else:
            info = ud.name(c, "") + "\n"
            font = self.win.source
            if c in font.coverage:
                d = font.detail(c)
                info += f"Ширина   {d['advance']} ед.\nПоле слева   {d['left']} ед."
            else:
                info += "Нет в исходнике A"
                if self.win.other and c in self.win.other.coverage:
                    info += "\nПоказан шрифт B"
                else:
                    info += "\nПоказан системный символ"
            self.info.setText(info)
        self.state()

    def copy(self):
        if self.current:
            QApplication.clipboard().setText(self.current)
            self.win.notify("Символ скопирован")

    def state(self):
        c = self.current
        self.include.setEnabled(bool(c and not c.isspace()))
        self.include.setText("Убрать из задания" if c in self.win.notes else "Добавить в задание")
        self.list.viewport().update()
        self.win.update_actions()

    def select_all(self):
        choices = {c for c in self.model.items if not c.isspace()}
        if len(choices | set(self.win.notes)) > 1024:
            self.win.notify("Выберите до 1024 символов за раз")
            return
        for c in choices:
            self.win.notes.setdefault(c, "")
        self.state()

    def annotate(self):
        if self.current:
            self.win.notes[self.current] = self.note.toPlainText()
            self.state()

    def toggle(self):
        c = self.current
        if not c or c.isspace():
            return
        if c in self.win.notes:
            del self.win.notes[c]
            if self.filter.currentIndex() == 5:
                self.refresh()
                return
        else:
            self.win.notes[c] = self.note.toPlainText()
        self.inspect(self.list.currentIndex())
