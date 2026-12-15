# Self-contained Windows executable. Qt is the only GUI runtime.
from pathlib import Path
import os
import sys

root = Path(SPECPATH)
# Do not let unrelated tools on the developer PATH satisfy native dependencies.
# Qt 6.11 uses Windows' system ICU; a Poppler/Conda ICU with the same filename has
# different exports and makes a frozen QtCore fail to load (WinError 127).
if sys.platform == 'win32':
    windows = Path(os.environ['SystemRoot'])
    os.environ['PATH'] = os.pathsep.join([str(Path(sys.executable).parent), str(Path(sys.base_prefix)),
                                        str(windows / 'System32'), str(windows)])
a = Analysis(
    [str(root / 'launch.py')],
    pathex=[str(root)],
    binaries=[],
    datas=[(str(root / 'resources'), 'resources')],
    hiddenimports=['app.selftest'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['PySide6.QtWebEngineCore', 'PySide6.QtWebEngineWidgets', 'PySide6.QtQml',
              'PySide6.QtQuick', 'tkinter', 'matplotlib', 'pytest', 'bs4'],
    noarchive=False,
)
# Qt's input-context plugin can pull in the keyboard even without a Python import.
a.binaries = [item for item in a.binaries if 'virtualkeyboard' not in item[0].lower()]
a.datas = [item for item in a.datas if 'virtualkeyboard' not in item[0].lower()]
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas,
    name=os.environ.get('MAPFORGE_EXE_NAME', 'FVTTMapForge'),
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)
