# -*- mode: python ; coding: utf-8 -*-
"""Receita do PyInstaller para gerar o executável do Auto Piano Player.

Uso normal (Windows):

    pip install -r requirements-build.txt
    pyinstaller AutoPianoPlayer.spec --noconfirm

Variáveis de ambiente aceitas:

* ``AUTOPIANO_ONEDIR=1``    — gera uma pasta com o .exe + DLLs em vez de um
                              arquivo único (abre mais rápido, distribui pior).
* ``AUTOPIANO_UAC_ADMIN=0`` — não pede elevação ao abrir. Por padrão o .exe
                              solicita administrador, porque sem isso o Windows
                              ignora as teclas simuladas em vários jogos.
"""

import os
import sys

from PyInstaller.utils.hooks import collect_data_files

APP_NAME = "AutoPianoPlayer"
ROOT = os.path.abspath(os.getcwd())
ICON = os.path.join(ROOT, "assets", "icons", "app.ico")


def _flag(name: str, default: str) -> bool:
    return os.environ.get(name, default).strip().lower() in {"1", "true", "yes", "on"}


ONEFILE = not _flag("AUTOPIANO_ONEDIR", "0")
UAC_ADMIN = _flag("AUTOPIANO_UAC_ADMIN", "1")

# Recursos embutidos. O keymap padrão precisa viajar junto: na primeira
# execução o programa copia esse arquivo para o lado do .exe, onde o usuário
# pode editá-lo. Os temas do CustomTkinter são JSONs carregados em runtime.
datas = [
    (os.path.join(ROOT, "config", "keymap.json"), "config"),
    (ICON, os.path.join("assets", "icons")),
]
datas += collect_data_files("customtkinter")

# Módulos resolvidos dinamicamente, que a análise estática não enxerga.
hiddenimports = [
    "mido.backends.rtmidi",
    "keyboard",
    "pydirectinput",
]

# Nada aqui é usado pelo app; fora do pacote o executável fica bem menor.
excludes = [
    "matplotlib",
    "numpy",
    "pandas",
    "scipy",
    "pytest",
    "setuptools",
    "pip",
    "IPython",
    "notebook",
    "tkinter.test",
    "test",
    "unittest",
]

version_info = None
if sys.platform == "win32":
    try:
        from PyInstaller.utils.win32.versioninfo import (
            FixedFileInfo,
            StringFileInfo,
            StringStruct,
            StringTable,
            VarFileInfo,
            VarStruct,
            VSVersionInfo,
        )

        version_info = VSVersionInfo(
            ffi=FixedFileInfo(
                filevers=(1, 0, 0, 0),
                prodvers=(1, 0, 0, 0),
                mask=0x3F,
                flags=0x0,
                OS=0x40004,
                fileType=0x1,
                subtype=0x0,
            ),
            kids=[
                StringFileInfo(
                    [
                        StringTable(
                            "040904B0",
                            [
                                StringStruct("FileDescription", "Auto Piano Player"),
                                StringStruct("FileVersion", "1.0.0.0"),
                                StringStruct("InternalName", APP_NAME),
                                StringStruct("OriginalFilename", f"{APP_NAME}.exe"),
                                StringStruct("ProductName", "Auto Piano Player"),
                                StringStruct("ProductVersion", "1.0.0.0"),
                            ],
                        )
                    ]
                ),
                VarFileInfo([VarStruct("Translation", [0x0409, 1200])]),
            ],
        )
    except Exception:  # pragma: no cover - metadados são opcionais.
        version_info = None


a = Analysis(
    ["main.py"],
    pathex=[ROOT],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe_kwargs = dict(
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,  # aplicação de janela: sem terminal preto atrás
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=ICON if os.path.exists(ICON) else None,
    version=version_info,
    uac_admin=UAC_ADMIN,
)

if ONEFILE:
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        runtime_tmpdir=None,
        **exe_kwargs,
    )
else:
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, **exe_kwargs)
    coll = COLLECT(
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=False,
        name=APP_NAME,
    )
