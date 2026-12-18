"""Build a portable directory, test the actual GUI executable and zip that directory."""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from importlib import metadata
from pathlib import Path


def build():
    if sys.platform != "win32":
        raise RuntimeError("Run this script under Windows x64.")
    os.chdir(Path(__file__).parent)
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtWidgets import QApplication

    from workshop.art import LOGO, svg

    app = QApplication([])
    tmp = Path("build")
    tmp.mkdir(exist_ok=True)
    ico = tmp / "workshop.ico"
    if not svg(LOGO, 256).save(str(ico.absolute()), "ICO"):
        raise RuntimeError("Failed to make icon")
    app.quit()
    out = Path("dist/Glyph-Workshop")
    exe = out / "Glyph Workshop.exe"
    args = [
        "--windowed",
        "--onedir",
        "--name",
        "Glyph Workshop",
        "--icon",
        str(ico.absolute()),
        "--collect-submodules",
        "fontTools.ttLib.tables",
        "--hidden-import",
        "fontTools.subset",
        "--exclude-module",
        "tkinter",
        "--exclude-module",
        "pytest",
        "--exclude-module",
        "numpy",
        "--exclude-module",
        "matplotlib",
        "--exclude-module",
        "scipy",
        "--exclude-module",
        "PIL",
        "--exclude-module",
        "PySide6.QtNetwork",
        "--exclude-module",
        "PySide6.QtQml",
        "--specpath",
        str(tmp.absolute()),
        "--paths",
        str(Path.cwd()),
        "main.py",
    ]
    with tempfile.TemporaryDirectory(dir=tmp) as folder:
        subprocess.run(
            [sys.executable, "-m", "PyInstaller", "--distpath", str(Path(folder).absolute()), *args],
            check=True,
        )
        built = Path(folder) / "Glyph Workshop"
        notices = built / "licenses"
        shutil.copytree("third_party", notices)
        for dep in ["fonttools", "uharfbuzz", "pyinstaller", "shiboken6", "PySide6-Essentials"]:
            pkg = metadata.distribution(dep)
            for path in pkg.files:
                if (
                    path.name.upper().startswith(("LICENSE", "COPYING"))
                    and "commercial" not in path.name.lower()
                ):
                    shutil.copyfile(pkg.locate_file(path), notices / (dep + "-" + path.name))
        python = Path(sys.base_prefix) / "LICENSE.txt"
        if python.is_file():
            shutil.copyfile(python, notices / "Python.txt")
        shutil.copytree("skills", built / "skills")
        shutil.copyfile("README.md", built / "README.md")
        shutil.copyfile("docs/patch-format.md", built / "patch-format.md")
        if out.exists():
            if not exe.is_file() or out.is_symlink() or out.resolve().parent != Path("dist").resolve():
                raise RuntimeError("Unexpected output directory")
            shutil.rmtree(out)
        out.parent.mkdir(exist_ok=True)
        shutil.move(built, out)
    with tempfile.TemporaryDirectory(dir=tmp) as folder:
        proof = Path(folder).absolute() / "verified.txt"
        subprocess.run([str(exe.absolute()), "--verify", str(proof)], check=True, timeout=100)
        result = proof.read_text("utf-8").strip()
        if result != "ok":
            raise RuntimeError("Packaged verification failed. " + result)
    archive = out.parent / "Glyph-Workshop-Windows-x64.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for path in sorted(out.rglob("*")):
            if path.is_file():
                z.write(path, path.relative_to(out.parent))
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(".zip.sha256").write_text(f"{digest}  {archive.name}\n", "ascii")
    print("Verified", archive, digest, flush=True)


if __name__ == "__main__":
    build()
