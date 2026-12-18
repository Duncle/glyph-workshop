from PySide6.QtCore import QAbstractListModel, QModelIndex, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QAbstractSpinBox,
    QCheckBox,
    QDialog,
    QListView,
    QPlainTextEdit,
    QSlider,
    QStyledItemDelegate,
    QWidget,
)

from glyph_core.languages import LANGS, characters
from glyph_core.source import checked_samples

from .art import INK, MUTED, ORANGE, RED, ui
from .widgets import Dropdown, NumberBox, button, card, field, layout, report_error, row, title, txt


class SampleModel(QAbstractListModel):
    def __init__(self, parent):
        super().__init__(parent)
        self.items = []

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.items)

    def data(self, index, role):
        if not index.isValid() or index.row() >= len(self.items):
            return
        key, text, _ = self.items[index.row()]
        if role in (Qt.DisplayRole, Qt.AccessibleTextRole, Qt.ToolTipRole):
            return key + "\n" + text[:2000]

    def reset(self, items):
        self.beginResetModel()
        self.items = items
        self.endResetModel()


class SampleDelegate(QStyledItemDelegate):
    def __init__(self, page):
        super().__init__(page)
        self.page = page

    def sizeHint(self, option, index):
        size = self.page.size.value()
        h = int(1.42 * size) + 33
        return QSize(100, 44 + h * (2 if self.page.compare else 1))

    def paint(self, p, option, index):
        page = self.page
        win = page.win
        k, s, _ = page.model.items[index.row()]
        p.save()
        r = QRectF(option.rect)
        dark = page.night.isChecked()
        ink = "#fafaf8" if dark else INK
        muted = "#c3c4cb" if dark else MUTED
        p.fillRect(r, QColor("#25262d" if dark else "#ffffff"))
        p.setPen(QColor("#464750" if dark else "#e7e8e4"))
        p.drawLine(r.bottomLeft(), r.bottomRight())
        left = r.left() + 19
        p.setFont(ui(13, 600))
        p.setPen(QColor(muted))
        p.drawText(
            r.adjusted(19, 10, -10, -r.height() + 33),
            Qt.AlignVCenter,
            p.fontMetrics().elidedText(k, Qt.ElideRight, int(r.width() - 40)),
        )
        size = page.size.value()
        height = int(size * 1.42) + 33
        max_width = page.width_limit.value()
        offset = 35 if page.compare else 0
        for n, renderer in enumerate([win.render, win.second] if page.compare else [win.render]):
            y = r.top() + 34 + n * height
            if page.compare:
                p.setPen(QColor("#ff865f" if n else muted))
                p.setFont(ui(14, 600))
                p.drawText(QRectF(left, y, 24, height - 20), Qt.AlignVCenter, "AB"[n])
            x = left + offset
            space = r.width() - offset - 40
            box = QRectF(x, y, min(max_width, space) if max_width else space, height - 22)
            if max_width:
                p.setPen(QPen(QColor("#797d88"), 1, Qt.DashLine))
                p.drawRect(box)
            overflow = renderer.draw(
                p,
                box,
                s,
                size,
                ink,
                page.spacing.value(),
                guides=page.guides.isChecked(),
                fallback=page.fallback.isChecked(),
                highlight=win.added | win.changes if n else (),
            )
            absent = sorted(characters(s) - renderer.font.coverage)
            extra = []
            if absent:
                extra.append("Нет " + " ".join(absent[:18]) + ("…" if len(absent) > 18 else ""))
            if overflow or len(s) > 2000:
                extra.append("Не помещается")
            if max_width > space:
                extra.append("Шире окна")
            if extra:
                p.setPen(QColor("#ffa787" if dark else RED))
                p.setFont(ui(12, 600))
                p.drawText(
                    QRectF(x, y + height - 21, space, 20),
                    Qt.AlignLeft | Qt.AlignVCenter,
                    "   ·   ".join(extra),
                )
        p.restore()


class Preview(QWidget):
    def __init__(self, win, compare=False, focus=""):
        super().__init__()
        self.win = win
        self.compare = compare
        main = layout(self, gap=12)
        top = title(main, "Сравнение" if compare else "Образцы текста")
        if compare:
            top.addWidget(
                button("Открыть B" if not win.second else "Заменить B", win.choose_second, "folder")
            )
            if not win.second:
                msg = card(main, 26, 15, 1)
                msg.addStretch()
                msg.addWidget(txt("Выберите второй шрифт", 24, INK, 600), 0, Qt.AlignHCenter)
                msg.addWidget(
                    txt(
                        "Сравните одинаковые строки при одном размере. Новые символы будут выделены.",
                        14,
                        MUTED,
                        wrap=True,
                    ),
                    0,
                    Qt.AlignHCenter,
                )
                msg.addWidget(
                    button("Открыть для сравнения", win.choose_second, "compare", "primary"),
                    0,
                    Qt.AlignHCenter,
                )
                msg.addStretch()
                return
            bar = row(main)
            for letter, face in [("A", win.source), ("B", win.other)]:
                item = txt(
                    f"{letter}    {face.family}  ·  {face.style}", 14, ORANGE if letter == "B" else INK, 600
                )
                item.setToolTip(str(face.path))
                item.setMinimumWidth(30)
                bar.addWidget(item, 1)
            bar.addWidget(
                txt(
                    f"+{len(win.added)}   /   −{len(win.source.coverage - win.other.coverage)}   симв.",
                    13,
                    MUTED,
                )
            )
            bar.addWidget(button("Разница", win.differences, "info", "ghost"))
            if win.temporary:
                bar.addWidget(button("Сохранить B", self.export_second, "save"))
        top.addWidget(button("Импорт", win.import_samples, "upload", tip="CSV, TSV, JSON, TXT"))
        top.addWidget(button("Свой текст", lambda: self.edit(None), "plus"))
        controls = card(main, 14, 9)
        bar = row(controls)
        self.size = QSlider(Qt.Horizontal)
        self.size.setRange(12, 112)
        self.size.setValue(win.view["size"])
        self.size.setMinimumWidth(80)
        self.value = txt("", 14, INK, 600)
        self.value.setFixedWidth(55)
        bar.addWidget(txt("Размер", 13, MUTED))
        bar.addWidget(self.size, 1)
        bar.addWidget(self.value)
        self.spacing = NumberBox()
        self.spacing.setButtonSymbols(QAbstractSpinBox.PlusMinus)
        self.spacing.setRange(-4, 30)
        self.spacing.setSuffix(" px")
        self.spacing.setValue(win.view["spacing"])
        bar.addWidget(txt("Интервал", 13, MUTED))
        bar.addWidget(self.spacing)
        bar.addSpacing(6)
        self.width_limit = NumberBox()
        self.width_limit.setButtonSymbols(QAbstractSpinBox.PlusMinus)
        self.width_limit.setRange(0, 2000)
        self.width_limit.setSingleStep(40)
        self.width_limit.setSuffix(" px")
        self.width_limit.setSpecialValueText("По окну")
        self.width_limit.setValue(win.view["width"])
        bar.addWidget(txt("Ширина", 13, MUTED))
        bar.addWidget(self.width_limit)
        opts = row(controls, 18)
        for key, text in [
            ("guides", "Направляющие"),
            ("night", "Тёмный фон"),
            ("fallback", "Подстановка"),
            ("missing", "Только с пропусками"),
        ]:
            box = QCheckBox(text)
            box.setChecked(win.view[key])
            opts.addWidget(box)
            setattr(self, key, box)
        self.fallback.setToolTip("Системная замена выводится красным. Без замены пропуск выделен рамкой.")
        opts.addStretch()
        filt = row(main)
        self.origin = Dropdown()
        self.origin.addItems(["Все образцы", "Языки", "Свои и импорт"])
        self.origin.setCurrentIndex(0 if focus else win.view["origin"])
        filt.addWidget(self.origin)
        self.query = field("", "Поиск по тексту или ключу")
        filt.addWidget(self.query, 1)
        self.total = txt("", 13, MUTED)
        filt.addWidget(self.total)
        filt.addWidget(
            button("", win.clear_samples, "bin", "ghost", "Удалить свои и импортированные строки")
        )
        box = card(main, 6, 0, 1)
        self.list = QListView()
        self.list.setVerticalScrollMode(QListView.ScrollPerPixel)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setSelectionMode(QAbstractItemView.NoSelection)
        self.list.setResizeMode(QListView.Adjust)
        self.list.setUniformItemSizes(True)
        self.model = SampleModel(self)
        self.list.setModel(self.model)
        self.list.setItemDelegate(SampleDelegate(self))
        box.addWidget(self.list, 1)
        self.empty = txt("Нет подходящих строк. Измените фильтр или добавьте текст.", 14, MUTED, wrap=True)
        self.empty.setAlignment(Qt.AlignCenter)
        box.addWidget(self.empty, 1)
        main.addWidget(
            txt(
                "Двойной щелчок по строке открывает редактор. Пропущенные символы показаны красным.",
                12,
                MUTED,
                wrap=True,
            )
        )
        self.list.doubleClicked.connect(lambda index: self.edit(self.model.items[index.row()]))
        if focus:
            self.missing.setChecked(False)
        for obj in [self.size, self.spacing, self.width_limit]:
            obj.valueChanged.connect(self.redraw)
        for obj in [self.guides, self.night, self.fallback]:
            obj.toggled.connect(self.redraw)
        self.missing.toggled.connect(self.filter)
        self.origin.currentIndexChanged.connect(self.filter)
        self.query.textChanged.connect(self.filter)
        self.focus = focus
        self.filter()

    def export_second(self):
        from glyph_core.source import write_new

        from .actions import save_path

        f = self.win.other
        dest = save_path(self, "Сохранить новую копию", f.path.name, "Шрифт (*" + f.ext + ")", f.ext)
        if dest:
            try:
                write_new(dest, f.data, [self.win.source.path])
                self.win.notify("Шрифт сохранён")
            except Exception as e:
                report_error(self, e)

    def redraw(self):
        self.win.view.update(
            size=self.size.value(),
            spacing=self.spacing.value(),
            width=self.width_limit.value(),
            origin=self.origin.currentIndex(),
            **{k: getattr(self, k).isChecked() for k in ("guides", "night", "fallback", "missing")},
        )
        self.value.setText(str(self.size.value()) + " px")
        self.list.setStyleSheet("background:#25262d;" if self.night.isChecked() else "")
        self.list.doItemsLayout()
        self.list.viewport().update()

    def filter(self):
        win = self.win
        pool = []
        if self.origin.currentIndex() != 2:
            if self.compare and win.changes:
                signs = sorted(win.changes)
                pool.extend(
                    ("Правки из патча", "  ".join(signs[i : i + 10]), None)
                    for i in range(0, len(signs), 10)
                )
            ordered = sorted(win.codes, key=lambda k: k != self.focus)
            pool.extend((LANGS[c].title, LANGS[c].sample, None) for c in ordered)
        if self.origin.currentIndex() != 1:
            pool.extend((k, s, i) for i, (k, s) in enumerate(win.samples))
        q = self.query.text().casefold()
        if q:
            pool = [i for i in pool if q in (i[0] + " " + i[1]).casefold()]
        if self.missing.isChecked():
            chars = win.source.coverage if not self.compare else win.source.coverage & win.other.coverage
            pool = [i for i in pool if characters(i[1]) - chars]
        self.model.reset(pool)
        self.empty.setVisible(not pool)
        self.list.setVisible(bool(pool))
        self.total.setText(f"Строк   {len(pool)}")
        self.redraw()

    def edit(self, record):
        key, val, idx = record or ("Мой текст", "", None)
        dlg = QDialog(self)
        dlg.setWindowTitle("Образец текста")
        dlg.resize(580, 310)
        root = layout(dlg, pad=20, gap=12)
        name = field(key, "Имя образца")
        root.addWidget(name)
        content = QPlainTextEdit(val)
        content.setPlaceholderText("Введите фразу для проверки шрифта")
        root.addWidget(content, 1)
        actions = row(root)
        if idx is not None:
            actions.addWidget(button("Удалить", lambda: dlg.done(2), "bin", "ghost"))
        actions.addStretch()
        actions.addWidget(button("Отмена", dlg.reject))
        save = button("Сохранить" if idx is not None else "Добавить", dlg.accept, "check", "primary")
        actions.addWidget(save)
        save.setEnabled(bool(val.strip()))
        content.textChanged.connect(lambda: save.setEnabled(bool(content.toPlainText().strip())))
        content.setFocus()
        result = dlg.exec()
        if not result:
            return
        entries = self.win.samples.copy()
        if result == 2:
            entries.pop(idx)
        else:
            item = (name.text() or "Текст", content.toPlainText())
            if idx is None:
                entries.insert(0, item)
            else:
                entries[idx] = item
        try:
            self.win.samples = checked_samples(entries) if entries else []
        except Exception as e:
            report_error(self, e)
            return
        self.win.recalculate()
        self.origin.setCurrentIndex(2 if entries else 0)
        self.query.clear()
        self.missing.setChecked(False)
        self.filter()
        if entries:
            self.list.scrollTo(self.model.index(min(idx or 0, len(entries) - 1)))
