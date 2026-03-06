# PyInstaller spec file
# Usage:
#   pip install pyinstaller
#   pyinstaller build_app.spec
#
# Output:
#   dist/DocumentDesensitizer/   (folder with executable)
#
# Notes:
#   - spaCy models must be downloaded before building (run setup_models.py first)
#   - On macOS the output is dist/DocumentDesensitizer.app
#   - On Windows the output is dist/DocumentDesensitizer/DocumentDesensitizer.exe

import sys
import os
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None
project_root = Path(SPECPATH)

# Collect spaCy model data (if installed)
spacy_data = []
for model in ("zh_core_web_lg", "zh_core_web_md", "zh_core_web_sm",
              "en_core_web_lg", "en_core_web_md", "en_core_web_sm"):
    try:
        spacy_data += collect_data_files(model)
    except Exception:
        pass

a = Analysis(
    [str(project_root / "main.py")],
    pathex=[str(project_root)],
    binaries=[],
    datas=[
        (str(project_root / "data"), "data"),
        (str(project_root / "ui" / "icons"), "ui/icons"),
        *spacy_data,
    ],
    hiddenimports=[
        "spacy",
        "spacy.lang.zh",
        "spacy.lang.en",
        "PyQt6",
        "PyQt6.QtWidgets",
        "PyQt6.QtCore",
        "PyQt6.QtGui",
        "fitz",
        "docx",
        "openpyxl",
        "pptx",
        *collect_submodules("spacy"),
        *collect_submodules("thinc"),
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "pandas", "scipy"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="DocumentDesensitizer",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,         # No terminal window
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,             # Add an .icns / .ico path here if you have one
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="DocumentDesensitizer",
)

# macOS: bundle as .app
app = BUNDLE(
    coll,
    name="DocumentDesensitizer.app",
    icon=None,
    bundle_identifier="com.desensitizer.app",
    info_plist={
        "NSPrincipalClass": "NSApplication",
        "NSHighResolutionCapable": True,
        "CFBundleShortVersionString": "1.0.0",
    },
)
