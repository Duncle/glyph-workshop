"""Glyph Workshop application shell and local project lifecycle."""

import json
import os
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QSettings, QSize, QStandardPaths, Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QFrame,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QSizePolicy,
    QWidget,
)

from glyph_core.languages import DEFAULT, LANGS, label, required
from glyph_core.source import Typeface, checked_samples, filename, parse_text, read_limited, write_new
from glyph_core.task import as_json

from .actions import BuildPage, TaskDialog, save_path
from .art import GREEN, INK, MUTED, ORANGE, Renderer, icon
from .glyphs import Glyphs
from .preview import Preview
from .widgets import (
    STYLE,
    Hero,
    LanguageRow,
    button,
    card,
    divider,
    layout,
    pick,
    pill,
    report_error,
    row,
    scroll,
    title,
    txt,
)

PAGES = [
    ("Обзор", "overview"),
    ("Карта глифов", "grid"),
    ("Образцы текста", "type"),
    ("Сравнение", "compare"),
    ("Сборка шрифта", "build"),
]
DEFAULT_VIEW = dict(
    size=32, spacing=0, width=0, origin=0, guides=False, night=False, fallback=False, missing=False
)
FONT_FILTER = "Шрифты (*.ttf *.otf)"
PROJECT_FILTER = "Проект Glyph Workshop (*.gwproj)"


def system_example():
    fonts = Path(QStandardPaths.writableLocation(QStandardPaths.FontsLocation))
    for path in [
        fonts / "georgia.ttf",
        Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/georgia.ttf",
        Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/arial.ttf",
        Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/segoeui.ttf",
        Path("/System/Library/Fonts/Supplemental/Georgia.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"),
    ]:
        if path.is_file():
            return path


def view_settings(data):
    view = DEFAULT_VIEW.copy()
    for key in view:
        if type(data.get(key)) is type(view[key]):
            view[key] = data[key]
    for key, lo, hi in [("size", 12, 112), ("origin", 0, 2), ("spacing", -4, 30), ("width", 0, 2000)]:
        view[key] = min(hi, max(lo, view[key]))
    return view


class Workshop(QMainWindow):
    def __init__(self, path=None, settings=None):
        super().__init__()
        self.settings = settings or QSettings("Glyph Workshop", "Desktop")
        self.setWindowIcon(icon("logo"))
        self.setWindowTitle("Glyph Workshop")
        self.setAcceptDrops(True)
        self.resize(1240, 828)
        self.setMinimumSize(980, 650)
        self.source = self.other = self.second = self.page = None
        self.project = None
        self.saved = ""
        self.index = 0
        self.recent = self.settings.value("recent", [], type=list) or []
        self.temporary = False
        self.shell()
        self.hotkeys()
        if path:
            self.open(path)
        else:
            for candidate in self.recent + [system_example()]:
                if (
                    candidate
                    and Path(candidate).is_file()
                    and Path(candidate).suffix.lower() in (".ttf", ".otf")
                ):
                    try:
                        self.use(Typeface(candidate), demo=str(candidate) not in self.recent)
                        break
                    except Exception:
                        continue
        if not self.source:
            self.show_page(0)

    def shell(self):
        main = QWidget()
        main.setObjectName("main")
        self.setCentralWidget(main)
        outer = layout(main, True, 0, 0)
        side = QFrame()
        side.setObjectName("side")
        side.setFixedWidth(212)
        outer.addWidget(side)
        panel = layout(side, pad=(14, 17, 14, 12), gap=5)
        logo = row(panel, 9, (7, 3, 0, 24))
        mark = QLabel()
        mark.setPixmap(icon("logo").pixmap(38, 38))
        logo.addWidget(mark)
        brand = layout(gap=0)
        brand.addWidget(txt("Glyph Workshop", 16, "#ffffff", 650))
        brand.addWidget(txt("FONT TOOLS   /   1.0", 10, "#989aa5", 600))
        logo.addLayout(brand, 1)
        panel.addWidget(txt("   МАСТЕРСКАЯ", 11, "#9799a5", 600))
        panel.addSpacing(3)
        self.nav = []
        for i, (name, _) in enumerate(PAGES):
            item = button(name, lambda i=i: self.show_page(i), h=43)
            item.setCheckable(True)
            item.setText("   " + name)
            item.setIconSize(QSize(19, 19))
            self.nav.append(item)
            panel.addWidget(item)
        panel.addSpacing(19)
        panel.addWidget(txt("   ПРОЕКТ", 11, "#9799a5", 600))
        panel.addSpacing(4)
        self.projects = []
        for name, action, pic, tip in [
            ("Импорт текстов", self.import_samples, "upload", "Ctrl+I"),
            ("Языки", self.languages, "globe", "Выбрать алфавиты"),
            ("Сохранить", self.save_project, "save", "Ctrl+S"),
            ("Открыть проект", self.choose_project, "folder", "Ctrl+Shift+O"),
        ]:
            item = button("  " + name, action, pic, tip=tip, h=38)
            item.setIcon(icon(pic, "#bbbdc6"))
            self.projects.append(item)
            panel.addWidget(item)
        panel.addStretch()
        self.side_info = txt("", 12, "#aaabb4", wrap=True)
        self.side_info.setContentsMargins(11, 0, 4, 8)
        panel.addWidget(self.side_info)
        helper = button("  Справка", self.help, "help", tip="F1", h=38)
        helper.setIcon(icon("help", "#bbbdc6"))
        panel.addWidget(helper)
        right = layout(gap=0)
        outer.addLayout(right, 1)
        head = QFrame()
        head.setObjectName("top")
        head.setFixedHeight(75)
        top = layout(head, True, (26, 12, 26, 12), 9)
        top.addWidget(button("Открыть шрифт", self.choose, "folder", tip="Ctrl+O   ·   TTF / OTF"))
        self.file = button("Недавние", kind="ghost", h=35)
        self.file.setMinimumWidth(60)
        self.file.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.file.setStyleSheet("text-align:left;color:#717580; font-weight:400;")
        self.menu = QMenu(self)
        self.file.setMenu(self.menu)
        self.menu.aboutToShow.connect(self.recent_menu)
        top.addWidget(self.file, 1)
        self.task_btn = button(
            "Задание для ИИ", self.task, "spark", "primary", "Подготовить задание для ИИ   ·   Ctrl+E", 39
        )
        top.addWidget(self.task_btn)
        right.addWidget(head)
        self.body = layout(pad=(26, 21, 26, 22), gap=0)
        right.addLayout(self.body, 1)
        self.toast = txt("", 14, "white", 600)
        self.toast.setParent(self)
        self.toast.setStyleSheet("color:white;background:#202127; padding:10px 17px; border-radius:9px")
        self.toast.hide()
        self.timer = QTimer(self, singleShot=True)
        self.timer.timeout.connect(self.toast.hide)

    def hotkeys(self):
        pairs = [
            ("Ctrl+O", self.choose),
            ("Ctrl+Shift+O", self.choose_project),
            ("Ctrl+S", self.save_project),
            ("Ctrl+Shift+S", lambda: self.save_project(True)),
            ("Ctrl+E", self.task),
            ("Ctrl+I", self.import_samples),
            ("F1", self.help),
        ]
        pairs.extend((f"Ctrl+{i + 1}", lambda i=i: self.show_page(i)) for i in range(len(PAGES)))
        for key, callback in pairs:
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(lambda action=callback: action())

    def recent_menu(self):
        self.menu.clear()
        for name in self.recent:
            item = self.menu.addAction(Path(name).name)
            item.triggered.connect(lambda _, name=name: self.open(name))
            item.setToolTip(name)
        if self.recent:
            self.menu.addSeparator()
            self.menu.addAction("Очистить список", self.clean_history)
        self.menu.addAction("Открыть другой шрифт…", self.choose)

    def clean_history(self):
        self.recent = []
        self.settings.remove("recent")

    def remember(self, path):
        value = str(Path(path).absolute())
        self.recent = ([value] + [p for p in self.recent if p != value])[:10]
        self.settings.setValue("recent", self.recent)

    def notify(self, msg):
        self.toast.setText(msg)
        self.toast.adjustSize()
        self.toast.move(
            max(12, (self.width() - self.toast.width() + 195) // 2),
            self.height() - self.toast.height() - 30,
        )
        self.toast.raise_()
        self.toast.show()
        self.timer.start(3100)

    def use(self, font, doc=None, project=None, other=None, demo=False):
        doc = doc or {}
        codes = doc.get("codes", DEFAULT)
        if not isinstance(codes, list) or not all(isinstance(k, str) and k in LANGS for k in codes):
            raise ValueError("Неизвестный язык в проекте.")
        samples = checked_samples(doc["samples"]) if doc.get("samples") else []
        notes = doc.get("notes", {})
        if not isinstance(notes, dict) or not all(
            len(k) == 1 and isinstance(v, str) for k, v in notes.items()
        ):
            raise ValueError("Некорректные пометки.")
        first = Renderer(font)
        second = Renderer(other) if other else None
        view = view_settings(doc.get("view", {}))
        self.view = view
        self.source = font
        self.render = first
        self.demo = demo
        self.codes = list(dict.fromkeys(codes))
        self.samples = samples
        self.notes = notes
        self.instructions = str(doc.get("instructions", ""))
        self.patch = ""
        self.family = str(doc.get("family", font.family + " Workshop"))
        self.subset = bool(doc.get("subset", False))
        self.other = other
        self.second = second
        self.temporary = False
        self.changes = set()
        self.project = project
        if not demo:
            self.remember(project or font.path)
        self.recalculate()
        self.saved = self.snapshot()
        self.show_page(0)

    def recalculate(self):
        self.need = required(self.codes, self.samples)
        self.added = self.other.coverage - self.source.coverage if self.other else set()
        self.update_actions()

    def update_actions(self):
        self.task_btn.setEnabled(bool(self.source))
        for btn in self.projects[:-1]:
            btn.setEnabled(bool(self.source))
        if not self.source:
            return
        f = self.source
        info = (self.project.name + "   /   " if self.project else "") + f.path.name
        self.file.setText(("Пример    ·    " if self.demo else "") + info[:38] + "   ▾")
        self.file.setToolTip(f"{f.path}\nНедавние файлы")
        self.setWindowTitle(
            (self.project.name + "   ·   " if self.project else "") + f.family + " — Glyph Workshop"
        )
        self.side_info.setText(f"Языков    {len(self.codes)}     Строк    {len(self.samples)}")
        n = len(self.notes)
        self.task_btn.setText(" Задание для ИИ" + (f"   ·   {n}" if n else ""))

    def show_page(self, idx, focus="", missing=False):
        idx = idx if self.source else 0
        self.index = idx
        self.update_actions()
        for i, b in enumerate(self.nav):
            b.setEnabled(bool(self.source))
            b.setChecked(i == idx)
            b.setIcon(icon(PAGES[i][1], "#ff815e" if i == idx else "#b9bbc6"))
        if self.page:
            self.body.removeWidget(self.page)
            self.page.hide()
            self.page.deleteLater()
        if not self.source:
            self.page = QWidget()
            pane = layout(self.page)
            pane.addStretch()
            pane.addWidget(txt("Перетащите TTF или OTF в окно", 26, INK, 600), 0, Qt.AlignCenter)
            pane.addWidget(button("Открыть шрифт", self.choose, "folder", "primary"), 0, Qt.AlignCenter)
            pane.addStretch()
        elif idx == 0:
            self.page = self.overview()
        elif idx == 1:
            self.page = Glyphs(self, missing)
        elif idx in (2, 3):
            self.page = Preview(self, idx == 3, focus)
        else:
            self.page = BuildPage(self)
        self.body.addWidget(self.page)
        self.page.show()

    def overview(self):
        f = self.source
        missing = self.need - f.coverage
        content = QWidget()
        main = layout(content, gap=17)
        top = title(main, "Обзор шрифта")
        top.addWidget(button("Сведения", self.font_info, "info", "ghost"))
        top.addWidget(button("Сравнить", self.choose_second, "compare"))
        meta = card(main, (1, 1, 1, 1), 0)
        hero = Hero(self.render)
        hero.clicked.connect(lambda: self.show_page(2))
        meta.addWidget(hero)
        divider(meta)
        line = row(meta, 18, (24, 12, 17, 14))
        for value, text, color in [
            (len(f.coverage), "В шрифте", INK),
            (len(self.need), "Нужно проекту", INK),
            (len(self.need) - len(missing), "Доступно", GREEN),
            (len(missing), "Отсутствует", ORANGE if missing else INK),
        ]:
            block = layout(gap=0)
            block.addWidget(txt(f"{value:,}".replace(",", " "), 23, color, 650))
            block.addWidget(txt(text, 13, MUTED))
            line.addLayout(block, 1)
        line.addWidget(
            button("К глифам", lambda: self.show_page(1, missing=bool(missing)), "arrow", "ghost")
        )
        langs = card(main, (1, 12, 1, 6), 4, 1)
        head = row(langs, 10, (18, 0, 15, 3))
        head.addWidget(txt("Языковое покрытие", 18, INK, 600))
        head.addWidget(pill(str(len(self.codes)), MUTED, "#f1f1ee"))
        head.addStretch()
        head.addWidget(button("Выбрать языки", self.languages, "settings", "", h=33))
        caption = row(langs, 10, (19, 1, 18, 8))
        caption.addWidget(
            txt(
                "Доля символов основного алфавита. Нажмите на язык, чтобы проверить текст.",
                12,
                MUTED,
                wrap=True,
            )
        )
        divider(langs)
        lines = scroll(langs)
        for key in self.codes:
            item = LanguageRow(self.render, key)
            item.clicked.connect(lambda code: self.show_page(2, focus=code))
            lines.addWidget(item)
        if not self.codes:
            lines.addWidget(
                txt("Выберите языки или импортируйте свои тексты.", 14, MUTED), 1, Qt.AlignCenter
            )
        lines.addStretch()
        return content

    def choose(self):
        path, _ = QFileDialog.getOpenFileName(self, "Открыть шрифт", "", FONT_FILTER)
        if path:
            self.open(path)

    def choose_project(self):
        path, _ = QFileDialog.getOpenFileName(self, "Открыть проект", "", PROJECT_FILTER)
        if path:
            self.open(path)

    def choose_second(self):
        path, _ = QFileDialog.getOpenFileName(self, "Шрифт B", "", FONT_FILTER)
        if path:
            try:
                self.set_second(Typeface(path))
            except Exception as e:
                report_error(self, e)

    def set_second(self, font, temporary=False, changes=()):
        self.changes = set(changes)
        self.other = font
        self.second = Renderer(font)
        self.temporary = temporary
        self.recalculate()
        self.show_page(3)

    def languages(self):
        if not self.source:
            return
        result = pick(
            self,
            "Языки проекта",
            {k: k.upper() + "    " + lang.title for k, lang in LANGS.items()},
            self.codes,
        )
        if result is not None:
            self.codes = result
            self.recalculate()
            self.show_page(self.index)

    def task(self):
        if self.source:
            TaskDialog(self).exec()

    def import_samples(self, path=None):
        if not self.source:
            return
        if not path:
            path, _ = QFileDialog.getOpenFileName(
                self, "Импорт текстов UTF-8", "", "Тексты (*.csv *.tsv *.json *.txt)"
            )
        if not path:
            return
        try:
            rows = parse_text(path)
            if Path(path).suffix.lower() in (".csv", ".tsv"):
                options = dict(enumerate(rows))
                chosen = pick(
                    self,
                    "Столбцы переводов",
                    options,
                    [
                        i
                        for i, k in options.items()
                        if k.lower() not in ("key", "id", "name", "ключ", "code")
                    ],
                )
                if not chosen:
                    return
                rows = parse_text(path, chosen)
            self.samples = checked_samples(self.samples + rows)
            self.view.update(origin=2, missing=False)
            self.recalculate()
            self.show_page(2)
            self.notify(f"Строк импортировано   {len(rows)}")
        except Exception as e:
            report_error(self, e)

    def clear_samples(self):
        if (
            self.samples
            and QMessageBox.question(
                self, "Убрать тексты", "Удалить из проекта все свои и импортированные строки?"
            )
            == QMessageBox.Yes
        ):
            self.samples = []
            self.view["origin"] = 0
            self.recalculate()
            self.show_page(self.index)

    def snapshot(self):
        return as_json(
            dict(
                version=1,
                font=str(self.source.path.absolute()),
                digest=self.source.digest,
                other=str(self.other.path.absolute()) if self.other and not self.temporary else None,
                codes=self.codes,
                notes=self.notes,
                instructions=self.instructions,
                samples=self.samples,
                family=self.family,
                subset=self.subset,
            )
        )

    def save_project(self, copy=False):
        if not self.source:
            return False
        path = None if copy else self.project
        fresh = not path
        if fresh:
            path = save_path(
                self,
                "Сохранить проект",
                filename(self.source.family) + ".gwproj",
                PROJECT_FILTER,
                ".gwproj",
            )
        if not path:
            return False
        try:
            data = json.loads(self.snapshot())
            data["view"] = self.view
            raw = as_json(data).encode()
            if fresh:
                write_new(path, raw)
            else:
                with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
                    tmp.write(raw)
                try:
                    os.replace(tmp.name, path)
                finally:
                    Path(tmp.name).unlink(missing_ok=True)
            self.project = path
            self.saved = self.snapshot()
            self.update_actions()
            self.remember(path)
            self.notify("Проект сохранён")
            return True
        except Exception as e:
            report_error(self, e)
            return False

    def discard(self):
        if not self.source or self.snapshot() == self.saved:
            return True
        reply = QMessageBox.question(
            self,
            "Проект изменён",
            "Сохранить проект перед закрытием?",
            QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
        )
        return reply == QMessageBox.Discard or (reply == QMessageBox.Save and self.save_project())

    def open(self, path):
        try:
            path = Path(path)
            if path.suffix.lower() in (".csv", ".tsv", ".json", ".txt"):
                self.import_samples(path)
                return
            if path.suffix.lower() == ".gwproj":
                data = json.loads(read_limited(path, 32 * 1024 * 1024).decode("utf-8-sig"))
                if not isinstance(data, dict) or data.get("version") != 1:
                    raise ValueError("Неизвестная версия проекта.")

                def locate(name, primary):
                    ref = Path(name)
                    if (
                        str(ref).startswith(("\\\\", "//"))
                        or ref.suffix.lower() not in (".ttf", ".otf")
                        or not ref.is_file()
                    ):
                        chosen, _ = QFileDialog.getOpenFileName(
                            self, "Укажите расположение " + ref.name, "", FONT_FILTER
                        )
                        if not chosen:
                            if primary:
                                raise ValueError("Нужен основной файл шрифта.")
                            return None
                        ref = Path(chosen)
                    return Typeface(ref)

                f = locate(data["font"], True)
                if (
                    f.digest != data["digest"]
                    and QMessageBox.question(
                        self, "Другой файл", "Шрифт изменился. Пересчитать покрытие с новой версией?"
                    )
                    != QMessageBox.Yes
                ):
                    return
                other = locate(data["other"], False) if data.get("other") else None
                if self.discard():
                    self.use(f, data, path, other)
            else:
                f = Typeface(path)
                if self.discard():
                    self.use(f)
        except Exception as e:
            report_error(self, e)

    def text_dialog(self, heading, content):
        dlg = QDialog(self)
        dlg.setWindowTitle(heading)
        dlg.resize(660, 500)
        body = layout(dlg, pad=20, gap=14)
        body.addWidget(txt(heading, 21, INK, 600))
        view = QPlainTextEdit(content)
        view.setReadOnly(True)
        body.addWidget(view, 1)
        body.addWidget(button("Закрыть", dlg.accept), 0, Qt.AlignRight)
        dlg.exec()

    def font_info(self):
        f = self.source
        text = f"{f.family}   /   {f.style}\n{f.path}\n\nКонтуры    {f.ext[1:].upper()}"
        if f.variable:
            text += "   ·   Вариативный шрифт, стандартная ось"
        text += f"\nГлифов    {len(f.tt.getGlyphOrder())}\nСимволов Unicode    {len(f.coverage)}\nЕдиниц на em    {f.upem}\nВерхняя метрика    {f.asc}\nНижняя метрика    {f.desc}"
        text += "\n\nСведения о лицензии из шрифта\n" + (f.license or "Нет описания") + "\n" + f.url
        text += "\n\nSHA-256\n" + f.digest
        self.text_dialog("Сведения о шрифте", text)

    def differences(self):
        content = ""
        for heading, items in [
            ("Новые в B", self.added),
            ("Отсутствуют в B", self.source.coverage - self.other.coverage),
        ]:
            content += (
                f"{heading}  ({len(items)})\n"
                + "   ".join(f"{c} {label(c)}" for c in sorted(items))
                + "\n\n"
            )
        self.text_dialog("Разница в покрытии", content)

    def help(self):
        self.text_dialog("Glyph Workshop   /   1.0", HELP)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() and all(u.isLocalFile() for u in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = [Path(u.toLocalFile()) for u in event.mimeData().urls()]
        if not paths:
            return
        if len(paths) == 2 and all(p.suffix.lower() in (".ttf", ".otf") for p in paths):
            try:
                first, second = map(Typeface, paths)
                if self.discard():
                    self.use(first, other=second)
                    self.show_page(3)
            except Exception as e:
                report_error(self, e)
        else:
            self.open(paths[0])
        event.acceptProposedAction()

    def closeEvent(self, event):
        if self.discard():
            event.accept()
        else:
            event.ignore()


HELP = """Откройте TTF или OTF через Ctrl+O. Два файла можно сразу перетащить в окно для сравнения. Пример при первом запуске берётся из системных шрифтов.

Языки и тексты
Процент относится к заданному набору основных букв. Точки, цены, цифры и знаки интерфейса проверяйте импортом реальных строк через Ctrl+I. Снимите все языки для проверки только своих текстов. CSV и TSV читаются с заголовками, JSON по строковым значениям, TXT построчно. Используйте UTF-8.

Карта глифов
Введите любой символ в поиск или выберите ячейку. Двойной щелчок добавляет или убирает букву из задания. Запись комментария тоже выбирает её. Системные подстановки показаны красным. Подсветка строки помогает заметить выход за заданные размеры. Предпросмотр однострочный, до 2000 знаков, без имитации движка игры.

Задание для ИИ   ·   Ctrl+E
По умолчанию берутся отмеченные буквы или все отсутствующие. Скопируйте промпт или экспортируйте материалы для модели. Проверьте права на передачу оригинала и производных материалов. Отправка через сеть не выполняется.

Сборка
Загрузите полученный patch.json в разделе сборки. Проверьте предупреждения, сравните копию с оригиналом и сохраните её под новым именем. Старые файлы не перезаписываются. Соблюдайте условия лицензии шрифта.

Проект   ·   Ctrl+S
В .gwproj сохраняются пути к шрифтам, выбранные языки, тексты, пометки и настройки просмотра. Исходные шрифты и временные результаты сборки в него не входят. Ctrl+Shift+S создаёт копию, Ctrl+Shift+O открывает проект, Ctrl+1…5 переключает разделы."""


def application():
    app = QApplication.instance() or QApplication(sys.argv[:1])
    if app.platformName() == "offscreen" and sys.platform == "win32":
        from PySide6.QtGui import QFontDatabase

        for font in ["segoeui", "seguisb", "segoeuib", "consola"]:
            QFontDatabase.addApplicationFont(
                str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / (font + ".ttf"))
            )
    app.setApplicationName("Glyph Workshop")
    app.setStyle("Fusion")
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    app.setStyleSheet(STYLE)
    app.setWindowIcon(icon("logo"))
    return app


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--verify":
        import traceback

        try:
            from .verify import verify

            return verify(sys.argv[2])
        except Exception:
            with Path(sys.argv[2]).open("x", encoding="utf-8") as file:
                file.write(traceback.format_exc())
            return
    app = application()
    args = sys.argv[1:]
    win = Workshop(args[0] if args else None)
    screen = app.primaryScreen().availableGeometry()
    win.resize(min(1240, screen.width() - 48), min(828, screen.height() - 56))
    win.show()
    return app.exec()
