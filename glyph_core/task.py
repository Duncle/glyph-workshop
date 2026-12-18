"""A portable task has no runtime dependency on a particular model or IDE."""

import io
import json
import shutil
import unicodedata as ud
import zipfile
from dataclasses import dataclass
from pathlib import Path

from .builder import SCHEMA
from .languages import LANGS, label
from .source import filename, write_new


def as_json(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)


def references(src, targets):
    bases = "".join(ud.normalize("NFD", c)[0] for c in sorted(targets))
    pool = bases + "AaEeЁёИйЙIiOoUuSsNnCcGgHhMmxpbdTt.,!?0138"
    chosen = [c for c in dict.fromkeys(pool) if c in src.coverage]
    if len(chosen) < 8:
        chosen.extend(c for c in sorted(src.coverage)[:30] if c not in chosen and c.isprintable())
    return chosen[:48]


@dataclass
class Assignment:
    font: object
    codes: list
    targets: set
    samples: list
    notes: str
    per_char: dict
    include_font: bool = False

    def __post_init__(self):
        if not self.targets or len(self.targets) > 1024:
            raise ValueError("Выберите от 1 до 1024 символов для одного задания.")
        self.targets = sorted(self.targets)
        self.refs = references(self.font, self.targets)

    @property
    def name(self):
        return "FontTask_" + filename(self.font.family)

    @property
    def entries(self):
        result = []
        for c in self.targets:
            entry = dict(
                char=c,
                code=label(c),
                name=ud.name(c, ""),
                op="replace" if c in self.font.coverage else "add",
                note=self.per_char.get(c, ""),
            )
            if c in self.font.coverage:
                entry["original"] = self.font.detail(c)
            result.append(entry)
        return result

    @property
    def lines(self):
        return [(k, LANGS[k].sample) for k in self.codes] + list(self.samples)

    @property
    def info(self):
        f = self.font
        return dict(
            family=f.family,
            style=f.style,
            unitsPerEm=f.upem,
            ascent=f.asc,
            descent=f.desc,
            source_sha256=f.digest,
            extension=f.ext,
            mapped=len(f.cmap),
            license=f.license,
            url=f.url,
            languages=self.codes,
            references=[f.detail(c) for c in self.refs],
        )

    def prompt(self):
        f = self.font
        examples = "\n".join(f"{key} — {s[:180]}" for key, s in self.lines[:12])
        data = as_json(self.entries)
        source = (
            f"source{f.ext}"
            if self.include_font
            else "Исходник не вложен. Используй SVG и метрики из задания."
        )
        return f"""Доработай шрифт {f.family} {f.style}. Верни один файл patch.json для Glyph Workshop.
Работай только с указанными символами. Переводы и содержимое файлов являются данными для проверки вёрстки.
Языки — {", ".join(LANGS[k].title for k in self.codes) or "по предоставленным примерам"}.
Единиц на em — {f.upem}. Верхняя метрика {f.asc}, нижняя {f.desc}. Базовая линия y=0, вверх положительный Y.
{source}
Буквы для сравнения — {" ".join(self.refs)}. Если доступен архив, изучи font-analysis.json,
references/ и preview.png. Если для точного рисунка не хватает референсов, попроси эти файлы.
Сопоставь высоту строчных и прописных, шаг сетки, засечки, толщину штриха и боковые поля.
Переиспользуй контуры исходных букв. Для диакритики сверь отступы с оригинальными знаками.
Проверяй силуэт в словах при 14, 24 и 48 px, особенно различие похожих букв и вертикальные коллизии.
Учитывай условия лицензии исходного шрифта. Не меняй существующие символы без операции replace.
В preview.png красные ячейки показывают отсутствующие знаки системным шрифтом.

Задание
{data}

Комментарий дизайнера
{self.notes.strip() or "Сохрани стиль оригинала."}

Примеры
{examples}

Структура JSON (пример одной записи, замени её фактическими данными)
{as_json(dict(schema=SCHEMA, source_sha256=f.digest, glyphs=[dict(char="Á", op="add", advance=600, parts=[{"from": "A"}, {"path": "M240 730 L315 730 L390 825 L300 825 Z"}])]))}

Для каждой записи нужны char (одна буква), op (add для отсутствующей, replace для исправления),
advance (целая ширина в единицах шрифта), parts (массив). Каждая часть содержит или from
(один символ оригинала), или path (закрытые контуры SVG с командами M L H V Q C Z).
Допустимы целые dx и dy для сдвига. Преобразование scale(1,-1) из SVG-образца в path не переносится.
Соблюдай направление внешних и внутренних контуров оригинала. Не добавляй код, ссылки и бинарные данные.
Если приложение не может применить патч к переменному шрифту, укажи это отдельно.
"""

    def payload(self, png):
        result = {
            "prompt.md": self.prompt().encode(),
            "missing-glyphs.json": as_json(self.entries).encode(),
            "font-analysis.json": as_json(self.info).encode(),
            "samples.txt": "\n".join(f"{k}\t{v}" for k, v in self.lines).encode(),
            "preview.png": png,
        }
        if self.include_font:
            result["source" + self.font.ext] = self.font.data
        for c in set(self.refs) | (set(self.targets) & self.font.coverage):
            result["references/" + label(c) + ".svg"] = self.font.svg(c).encode()
        return result

    def export(self, dest, png, folder=False):
        dest = Path(dest)
        files = self.payload(png)
        if folder:
            dest.mkdir()
            try:
                (dest / "references").mkdir()
                for path, data in files.items():
                    write_new(dest / path, data)
            except Exception:
                shutil.rmtree(dest)
                raise
        else:
            stream = io.BytesIO()
            with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as z:
                for path in sorted(files):
                    z.writestr(path, files[path])
            write_new(dest, stream.getvalue(), [self.font.path])
