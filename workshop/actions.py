import string
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QFileDialog,
    QPlainTextEdit,
    QTabWidget,
    QWidget,
)

from glyph_core.builder import build, load_patch
from glyph_core.languages import characters
from glyph_core.source import write_new
from glyph_core.task import Assignment

from .art import INK, MUTED
from .widgets import button, card, divider, field, layout, pill, report_error, row, title, txt


def save_path(parent, title, suggested, pattern, ext):
    path, _ = QFileDialog.getSaveFileName(
        parent, title, str(suggested), pattern, options=QFileDialog.DontConfirmOverwrite
    )
    if path:
        return Path(path if path.lower().endswith(ext) else path + ext)


class TaskDialog(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.setWindowTitle("Подготовить задание для ИИ")
        self.setMinimumSize(720, 580)
        self.resize(790, 676)
        main = layout(self, pad=22, gap=12)
        top = title(main, "Задание для ИИ")
        top.addWidget(pill(win.source.family, INK, "#e8e8e4"))
        main.addWidget(
            txt(
                "Приложение готовит файлы локально. Вы сами выбираете, какой модели их передать.",
                13,
                MUTED,
                wrap=True,
            )
        )
        self.tabs = QTabWidget()
        main.addWidget(self.tabs, 1)
        page = QWidget()
        self.tabs.addTab(page, "Состав задания")
        pane = layout(page, pad=(0, 12, 0, 0), gap=10)
        head = row(pane)
        self.total = txt("", 15, INK, 600)
        head.addWidget(self.total, 1)
        head.addWidget(button("Все пропуски", self.fill, "plus", "ghost"))
        head.addWidget(
            button("Из карты", lambda: self.target.setPlainText("".join(win.notes)), "grid", "ghost")
        )
        self.target = QPlainTextEdit()
        self.target.setStyleSheet("font-size:21px;")
        self.target.setPlaceholderText("Введите буквы для создания или исправления")
        self.target.setMaximumHeight(93)
        initial = set(win.notes) or (win.need - win.source.coverage)
        self.target.setPlainText("".join(sorted(initial)))
        pane.addWidget(self.target, 1)
        pane.addWidget(
            txt(
                "Буквы из исходника будут помечены для исправления. Пробелы и повторы игнорируются.",
                12,
                MUTED,
                wrap=True,
            )
        )
        pane.addWidget(txt("Комментарий дизайнеру", 14, INK, 600))
        self.notes = QPlainTextEdit(win.instructions)
        self.notes.setPlaceholderText(
            "Например, сохранить пиксельную сетку, опустить точки у Ü на один пиксель…"
        )
        self.notes.setMaximumHeight(100)
        pane.addWidget(self.notes, 1)
        self.samples = QCheckBox(f"Включить мои и импортированные тексты ({len(win.samples)})")
        self.samples.setEnabled(bool(win.samples))
        pane.addWidget(self.samples)
        self.source = QCheckBox("Приложить файл шрифта. У меня есть право передать его получателю.")
        pane.addWidget(self.source)
        pane.addWidget(
            txt(
                "В архив входят промпт, метрики, образцы текста, PNG и контуры букв в SVG. Проверьте права на передачу образцов и контуров.",
                12,
                MUTED,
                wrap=True,
            )
        )
        self.prompt = QPlainTextEdit()
        self.prompt.setReadOnly(True)
        self.tabs.addTab(self.prompt, "Промпт")
        controls = row(main)
        self.copy_btn = button("Скопировать промпт", self.copy, "copy")
        controls.addWidget(self.copy_btn)
        controls.addStretch()
        self.dir_btn = button("В папку", lambda: self.export(True), "folder")
        controls.addWidget(self.dir_btn)
        self.zip_btn = button("Экспорт ZIP", lambda: self.export(False), "download", "primary")
        controls.addWidget(self.zip_btn)
        done = row(main)
        self.status = txt("", 12, MUTED, wrap=True)
        done.addWidget(self.status, 1)
        self.show_btn = button("Открыть папку", self.reveal, "folder", "ghost")
        self.show_btn.hide()
        done.addWidget(self.show_btn)
        done.addWidget(button("Закрыть", self.accept, kind="ghost"))
        self.target.textChanged.connect(self.refresh)
        self.notes.textChanged.connect(self.changed)
        self.samples.toggled.connect(self.refresh)
        self.source.toggled.connect(self.refresh)
        self.tabs.currentChanged.connect(self.refresh)
        self.refresh()

    def changed(self):
        self.win.instructions = self.notes.toPlainText()
        self.win.update_actions()

    def fill(self):
        self.target.setPlainText("".join(sorted(self.win.need - self.win.source.coverage)))

    def assignment(self):
        return Assignment(
            self.win.source,
            self.win.codes,
            self.targets,
            self.win.samples if self.samples.isChecked() else [],
            self.notes.toPlainText(),
            self.win.notes,
            self.source.isChecked(),
        )

    def refresh(self):
        self.targets = {c for c in characters(self.target.toPlainText()) if not c.isspace()}
        replace = len(self.targets & self.win.source.coverage)
        self.total.setText(f"Добавить   {len(self.targets) - replace}     Исправить   {replace}")
        ok = 0 < len(self.targets) <= 1024
        for b in (self.copy_btn, self.dir_btn, self.zip_btn):
            b.setEnabled(ok)
        if not ok:
            self.status.setText("Укажите от 1 до 1024 символов.")
        else:
            self.status.clear()
        if self.tabs.currentIndex():
            self.prompt.setPlainText(self.assignment().prompt() if ok else "Укажите символы для задания.")

    def copy(self):
        QApplication.clipboard().setText(self.assignment().prompt())
        self.status.setText("Промпт скопирован")

    def reveal(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.last)))

    def export(self, folder):
        try:
            task = self.assignment()
            if folder:
                root = QFileDialog.getExistingDirectory(self, "Выберите место для новой папки")
                if not root:
                    return
                dest = Path(root) / task.name
                if dest.exists():
                    raise ValueError(f"{dest.name} уже существует. Выберите другую папку.")
            else:
                dest = save_path(self, "Сохранить задание", task.name + ".zip", "ZIP (*.zip)", ".zip")
                if not dest:
                    return
            task.export(dest, self.win.render.contact_sheet(task), folder)
            self.last = dest if folder else dest.parent
            self.status.setText("Готово   " + dest.name)
            self.show_btn.show()
        except Exception as e:
            report_error(self, e)


class BuildPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        f = win.source
        self.result = None
        main = layout(self, gap=13)
        bar = title(main, "Сборка шрифта")
        bar.addWidget(button("Как это работает", win.help, "help", "ghost"))
        settings = card(main, 19, 10)
        settings.addWidget(
            txt(
                "Исходник    " + f.family + "  /  " + f.style + "  ·  " + f.ext[1:].upper(),
                16,
                INK,
                600,
                True,
            )
        )
        settings.addWidget(
            txt(
                "Поддерживаются статические TrueType и CFF1 без CID. Рабочий файл останется без изменений.",
                13,
                MUTED,
                wrap=True,
            )
        )
        divider(settings)
        opts = row(settings)
        opts.addWidget(txt("Новое семейство", 14, INK, 600))
        self.family = field(win.family)
        opts.addWidget(self.family, 1)
        opts = row(settings)
        self.patch = field(win.patch, "Путь к patch.json от ИИ (необязательно)")
        opts.addWidget(self.patch, 1)
        opts.addWidget(button("Выбрать патч", self.select, "folder"))
        self.subset = QCheckBox("Сократить шрифт до языков проекта, моих текстов и печатных ASCII")
        self.subset.setChecked(win.subset)
        settings.addWidget(self.subset)
        line = row(settings)
        line.addWidget(
            txt("Без сокращения сохраняется весь набор символов исходника.", 12, MUTED, wrap=True), 1
        )
        line.addWidget(button("Языки", win.languages, "globe", "ghost"))
        out = card(main, 17, 10, 1)
        controls = row(out)
        controls.addWidget(txt("Проверка результата", 16, INK, 600))
        controls.addStretch()
        self.review = button("Сравнить с A", self.compare, "compare")
        controls.addWidget(self.review)
        controls.addWidget(button("Собрать и проверить", self.generate, "build"))
        self.info = QPlainTextEdit()
        self.info.setReadOnly(True)
        self.info.setStyleSheet("background:#f7f7f4; border:0; color:#42454a;")
        self.info.setMinimumHeight(70)
        out.addWidget(self.info, 1)
        end = row(main)
        end.addWidget(txt("Проверьте лицензию перед выпуском изменённого шрифта.", 12, MUTED, wrap=True), 1)
        self.save = button("Сохранить " + f.ext[1:].upper(), self.export, "download", "primary")
        end.addWidget(self.save)
        self.family.textChanged.connect(self.invalidate)
        self.patch.textChanged.connect(self.invalidate)
        self.subset.toggled.connect(self.invalidate)
        self.invalidate()

    def invalidate(self):
        self.win.family = self.family.text()
        self.win.patch = self.patch.text()
        self.win.subset = self.subset.isChecked()
        self.result = None
        self.review.setEnabled(False)
        self.save.setEnabled(False)
        self.info.setPlainText(
            "Проверьте копию шрифта в памяти. Затем можно сравнить начертания и сохранить результат."
        )
        self.win.update_actions()

    def select(self):
        path, _ = QFileDialog.getOpenFileName(self, "Патч для шрифта", "", "Патч (*.json)")
        if path:
            self.patch.setText(path)
            self.generate()

    def generate(self):
        self.invalidate()
        try:
            win = self.win
            src = win.source
            patch = load_patch(win.patch.strip()) if win.patch.strip() else None
            keep = win.need | set(string.printable[:-5]) if win.subset else None
            font, warnings = build(src, win.family, patch, keep)
            missing = sorted(win.need - font.coverage)
            info = [
                f"{font.family}     ·     {len(font.data) / 1024:.1f} КБ     ·     {len(font.coverage)} симв.",
                f"Добавлено   {len(font.coverage - src.coverage)}     Убрано   {len(src.coverage - font.coverage)}     Не хватает   {len(missing)}",
            ]
            if patch:
                info.append(f"Из патча обработано глифов   {len(patch['glyphs'])}")
            if missing:
                info.append("Нет в файле   " + " ".join(missing[:64]))
            self.info.setPlainText("\n".join(info + warnings))
            self.result = font
            self.changes = {x["char"] for x in patch["glyphs"]} if patch else set()
            self.save.setEnabled(True)
            self.review.setEnabled(True)
        except Exception as e:
            self.info.setPlainText("Проверьте шрифт и параметры сборки.\n" + str(e))

    def compare(self):
        self.win.set_second(self.result, temporary=True, changes=self.changes)

    def export(self):
        try:
            dest = save_path(
                self,
                "Сохранить новую копию",
                self.result.path.name,
                "Шрифт (*" + self.result.ext + ")",
                self.result.ext,
            )
            if dest:
                write_new(dest, self.result.data, [self.win.source.path])
                self.info.appendPlainText("Сохранено   " + str(dest))
                self.win.notify("Шрифт сохранён")
        except Exception as e:
            report_error(self, e)
