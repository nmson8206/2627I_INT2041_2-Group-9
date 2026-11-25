# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path
from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH).resolve()

mp_datas, mp_binaries, mp_hiddenimports = collect_all(
    "mediapipe"
)

datas = [
    (str(ROOT / "assets"), "assets"),
    (str(ROOT / "models"), "models"),
    (str(ROOT / "ui" / "icons"), "ui/icons"),
    (str(ROOT / "ui" / "style.qss"), "ui"),
]

hiddenimports = [
    "sklearn.ensemble",
    "sklearn.linear_model",
    "sklearn.preprocessing",
    "sklearn.pipeline",
    "sklearn.svm",
    "sklearn.tree",
]

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=mp_binaries,
    datas=datas + mp_datas,
    hiddenimports=hiddenimports + mp_hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="PostureAI",
    debug=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(ROOT / "assets" / "app.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="PostureAI",
)