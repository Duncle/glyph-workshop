import json
import zipfile

import pytest

from glyph_core.builder import build
from glyph_core.languages import LANGS, required
from glyph_core.source import Typeface, parse_text, write_new
from glyph_core.task import Assignment


def test_repertoires():
    assert set("ĞğİıŞşÜüÖöÇç") <= set(LANGS["tr"].alphabet)
    assert "i\u0307" not in LANGS["tr"].alphabet
    assert set("ñÑ¡¿Éíü") <= set(LANGS["es"].alphabet)
    assert required([], [("id", "A\n\tÉ")]) == set("AÉ")


def test_csv_columns(tmp_path):
    p = tmp_path / "strings.csv"
    p.write_text('key;tr;es\nui.key;"Bölüm; iki";"¡Hola, niño!"\n', encoding="utf-8-sig")
    assert parse_text(p) == ["key", "tr", "es"]
    assert parse_text(p, [2]) == [("es / ui.key", "¡Hola, niño!")]
    p.write_text("a;b\n1;2;3\n", encoding="utf8")
    with pytest.raises(ValueError):
        parse_text(p, [1])


def test_nested_json(tmp_path):
    p = tmp_path / "messages.json"
    p.write_text(json.dumps({"ui": {"btn": ["a", "Б", False, None, 42]}}))
    assert parse_text(p) == [("ui.btn[0]", "a"), ("ui.btn[1]", "Б")]


def test_font_roundtrip(face, patch):
    result, warnings = build(face, "Demo Extended", patch)
    assert not warnings
    assert result.family == "Demo Extended"
    assert result.license == face.license
    assert face.coverage | {"Á"} == result.coverage
    assert result.detail("A") == face.detail("A")
    assert result.detail("Á")["bounds"] == (50, 0, 550, 860)
    assert result.detail("B")["bounds"] == (80, 0, 580, 700)
    assert result.detail("B")["advance"] == 660
    assert face.path.read_bytes() == face.data
    assert result.shape("Á")[0][0].codepoint
    assert result.svg("Á").startswith("<svg")
    assert not face.shape("Á")[0][0].codepoint


def test_subset_preserves_changes(face, patch):
    result, _ = build(face, "Demo Mini", patch, set(" "))
    assert result.coverage == set(" ÁB")
    assert result.detail("Á")["bounds"][-1] == 860
    assert face.detail("B")["advance"] == 600


@pytest.mark.parametrize(
    "kind",
    ["wrong hash", "duplicate", "unclosed", "missing base", "bad op", "bad coordinate", "bad advance"],
)
def test_patch_failures(face, patch, kind):
    entry = patch["glyphs"][0]
    if kind == "wrong hash":
        patch["source_sha256"] = "0" * 64
    elif kind == "duplicate":
        patch["glyphs"].append(entry)
    elif kind == "unclosed":
        entry["parts"] = [{"path": "M0 0 L200 0 L100 20"}]
    elif kind == "missing base":
        entry["parts"] = [{"from": "Z"}]
    elif kind == "bad op":
        entry["op"] = "replace"
    elif kind == "bad coordinate":
        entry["parts"] = [{"path": "M0 0 L999999 0 L100 20 Z"}]
    else:
        entry["advance"] = -1
    with pytest.raises(ValueError):
        build(face, "New", patch)
    assert face.path.read_bytes() == face.data


def test_existing_files_are_never_overwritten(face):
    with pytest.raises(ValueError):
        write_new(face.path, b"bad", [face.path])
    with pytest.raises(ValueError):
        write_new(face.path, b"bad")
    assert Typeface(face.path).digest == face.digest


def test_task_bundle(face, tmp_path):
    job = Assignment(face, ["es"], set("AÁ"), [("a", "¡Hola!")], "Fix", {"A": "wider"})
    path = tmp_path / "job.zip"
    job.export(path, b"PNG")
    with zipfile.ZipFile(path) as z:
        assert set(z.namelist()) >= {
            "prompt.md",
            "font-analysis.json",
            "missing-glyphs.json",
            "samples.txt",
            "references/U+0041.svg",
        }
        assert not any(n.endswith(("ttf", "otf")) for n in z.namelist())
        assert face.digest in z.read("prompt.md").decode()
        assert "wider" in z.read("prompt.md").decode()
        assert [x["op"] for x in json.loads(z.read("missing-glyphs.json"))] == ["replace", "add"]
        assert str(face.path) not in z.read("font-analysis.json").decode()
    job.include_font = True
    job.export(tmp_path / "export", b"PNG", True)
    assert (tmp_path / "export" / ("source" + face.ext)).read_bytes() == face.data
    with pytest.raises(FileExistsError):
        job.export(tmp_path / "export", b"PNG", True)
