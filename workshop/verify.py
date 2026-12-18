"""Offline smoke check for the packaged Windows binary."""

import os
import tempfile
from pathlib import Path

from PySide6.QtCore import QSettings

from glyph_core.builder import SCHEMA, build
from glyph_core.source import Typeface, write_new
from glyph_core.task import Assignment

from .app import Workshop, application, system_example


def verify(proof):
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = application()
    with tempfile.TemporaryDirectory() as root:
        settings = QSettings(str(Path(root) / "verify.ini"), QSettings.IniFormat)
        w = Workshop(settings=settings)
        f = Typeface(system_example())
        w.use(f)
        w.show()
        patch = dict(
            schema=SCHEMA,
            source_sha256=f.digest,
            glyphs=[dict(char="\ue001", op="add", advance=f.detail("A")["advance"], parts=[{"from": "A"}])],
        )
        other, _ = build(f, "Workshop Test", patch, keep=set("Aa ."))
        if "\ue001" not in other.coverage:
            raise RuntimeError("Missing new character")
        w.set_second(other, temporary=True)
        for i in range(5):
            w.show_page(i)
            app.processEvents()
            if w.grab().isNull():
                raise RuntimeError("Empty window")
        task = Assignment(f, ["en"], {"\ue001"}, [], "", {})
        task.export(Path(root) / "test.zip", w.render.contact_sheet(task))
        w.hide()
    write_new(proof, b"ok")
