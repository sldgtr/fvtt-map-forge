# Third-party software

The application source is provided under GNU AGPL version 3 or later; see LICENSE.
No commercial Foundry VTT software, copyrighted adventure maps, or game assets
are redistributed. The synthetic maps in resources were generated for this app.

| Dependency | Version | License / source |
| --- | --- | --- |
| Python | 3.12 | PSF License; https://www.python.org/downloads/source/ |
| PySide6 / Qt for Python | 6.11.2 | LGPL-3.0 / GPL-3.0 or commercial; https://code.qt.io/pyside/pyside-setup.git/ |
| Qt | bundled by PySide6 | LGPL-3.0 / GPL-3.0 or commercial; https://download.qt.io/official_releases/qt/ |
| PyMuPDF / MuPDF | 1.28.2 / bundled | AGPL-3.0 or commercial; https://github.com/pymupdf/PyMuPDF and https://mupdf.com/ |
| OpenCV | 5.0.0.93 Python distribution | Apache-2.0; https://github.com/opencv/opencv-python |
| Pillow | 12.3.0 | MIT-CMU; https://github.com/python-pillow/Pillow |
| NumPy | 2.5.3 | BSD-3-Clause; https://github.com/numpy/numpy |
| PyInstaller | 6.22.2 | GPL-2.0-or-later with bootloader distribution exception; https://pyinstaller.org/ |

## Binary redistribution checklist

This release contains source only. The V3 assembly script collects available
wheel notices in `licenses/` and project source in `FVTTMapForgeV3-source.zip`.
These files alone do not establish compliance. Before distributing binaries:

- Audit the actual Qt libraries and plugins, including transitive dependencies.
  The spec filters unused Qt Virtual Keyboard files. Verify the frozen archive.
  For LGPLv3 PySide6/Qt components, include notices and license texts, make
  matching library source and changes available, and document and test how
  users can replace or relink the libraries. Allow debugging of modifications.
  See [Qt licensing guidance](https://www.qt.io/development/open-source-lgpl-obligations).
- Under the [GNU AGPLv3](https://www.gnu.org/licenses/agpl-3.0.html), provide
  corresponding source for the covered work including the exact PyMuPDF and
  MuPDF sources, modifications and build scripts. Preserve notices and observe
  section 13 for modified versions used over a network. Upstream links above
  identify projects and do not replace a distribution-specific source offer.
