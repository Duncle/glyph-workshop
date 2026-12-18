import json

import pytest
from PySide6.QtCore import QSettings

from workshop.actions import TaskDialog
from workshop.app import Workshop, application


@pytest.fixture(scope="session")
def app():
    obj = application()
    obj.setQuitOnLastWindowClosed(False)
    return obj


def test_desktop(app, face, tmp_path, patch, monkeypatch):
    config = QSettings(str(tmp_path / "settings.ini"), QSettings.IniFormat)
    w = Workshop(str(face.path), settings=config)
    w.resize(1024, 710)
    w.show()
    w.show_page(1, missing=True)
    view = w.page
    view.search.setText("Á")
    view.note.setPlainText("high accent")
    assert w.notes["Á"] == "high accent"
    t = TaskDialog(w)
    assert t.targets == {"Á"}
    job = t.assignment()
    assert not job.include_font
    assert not job.samples
    assert w.render.contact_sheet(job).startswith(b"\x89PNG")
    p = tmp_path / "test.txt"
    p.write_text("ÁB\nAB", encoding="utf8")
    w.import_samples(p)
    assert w.page.model.rowCount() == 2
    w.page.missing.setChecked(True)
    assert w.page.model.rowCount() == 1
    doc = tmp_path / "saved.gwproj"
    monkeypatch.setattr("workshop.app.save_path", lambda *a: doc)
    assert w.save_project()
    w.use(face)
    w.open(doc)
    assert w.notes == {"Á": "high accent"}
    assert w.samples == [("1", "ÁB"), ("2", "AB")]
    w.show_page(4)
    patch_file = tmp_path / "patch.json"
    patch_file.write_text(json.dumps(patch), encoding="utf8")
    w.page.patch.setText(str(patch_file))
    w.page.generate()
    assert w.page.save.isEnabled(), w.page.info.toPlainText()
    w.page.compare()
    assert w.added == {"Á"}
    for i in range(5):
        w.show_page(i)
        app.processEvents()
        assert not w.grab().isNull()
    w.hide()
    w.deleteLater()
