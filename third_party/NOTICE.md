# Bundled components

The Windows distribution uses shared Qt libraries. Keep the executable, _internal and notices together. Qt, PySide and Shiboken are supplied under LGPL version 3. Users may replace the shared libraries with compatible versions, modify them, and reverse engineer the application for debugging such changes. This application does not modify Qt. The corresponding upstream sources are available in [Qt 6.10.3](https://download.qt.io/archive/qt/6.10/6.10.3/submodules/) and [PySide 6.10.3](https://github.com/qtproject/pyside-pyside-setup/tree/v6.10.3). See also the license texts included here.

Additional components include Python, FontTools, uharfbuzz, HarfBuzz and the PyInstaller bootloader. The Windows build copies available license files from the installed distributions. The application opens fonts locally. No font files from the developer's computer are included.
