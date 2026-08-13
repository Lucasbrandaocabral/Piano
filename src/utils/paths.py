"""Resolução de caminhos compatível com execução normal e empacotada (.exe).

Quando o programa roda a partir do código-fonte, tudo vive na raiz do projeto.
Quando roda a partir de um executável gerado pelo PyInstaller, existem *dois*
diretórios distintos:

* **Recursos** (``resource_path``) — somente leitura. No modo *onefile* o
  PyInstaller extrai os arquivos embutidos numa pasta temporária apontada por
  ``sys._MEIPASS``, que é apagada ao fechar o programa.
* **Dados do usuário** (``user_data_path``) — leitura e escrita. Fica ao lado do
  próprio ``.exe`` (comportamento portátil), ou em ``%LOCALAPPDATA%`` caso essa
  pasta não seja gravável (ex.: instalado em ``C:\\Program Files``).

Todo módulo que precise ler um recurso embutido ou gravar algo em disco deve
passar por aqui, em vez de calcular caminhos a partir de ``__file__``.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

APP_NAME = "AutoPianoPlayer"

#: ``True`` quando o programa está rodando a partir de um executável empacotado.
IS_FROZEN: bool = bool(getattr(sys, "frozen", False))


def _source_root() -> Path:
    """Raiz do projeto quando executado a partir do código-fonte."""
    # Este arquivo está em src/utils/paths.py -> dois níveis acima é a raiz.
    return Path(__file__).resolve().parents[2]


def _resource_root() -> Path:
    """Diretório de onde os recursos embutidos devem ser lidos."""
    if IS_FROZEN:
        # onefile: pasta temporária de extração; onedir: pasta do executável.
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass)
        return Path(sys.executable).resolve().parent
    return _source_root()


def _is_writable(directory: Path) -> bool:
    """Testa de fato se é possível criar arquivos em ``directory``."""
    try:
        directory.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=directory, prefix=".w-", suffix=".tmp"):
            pass
        return True
    except OSError:
        return False


def _fallback_data_root() -> Path:
    """Pasta de dados do usuário no sistema, quando a do ``.exe`` não serve."""
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
        if base:
            return Path(base) / APP_NAME
    elif sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_NAME
    xdg = os.environ.get("XDG_DATA_HOME")
    if xdg:
        return Path(xdg) / APP_NAME
    return Path.home() / f".{APP_NAME.lower()}"


def _user_data_root() -> Path:
    """Diretório gravável onde ficam ``config/``, ``logs/`` e afins."""
    if not IS_FROZEN:
        return _source_root()

    portable = Path(sys.executable).resolve().parent
    if _is_writable(portable):
        return portable

    fallback = _fallback_data_root()
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


RESOURCE_ROOT: Path = _resource_root()
USER_DATA_ROOT: Path = _user_data_root()


def resource_path(*parts: str) -> Path:
    """Caminho de um recurso embutido (somente leitura).

    Args:
        *parts: Trecho do caminho relativo à raiz de recursos.

    Returns:
        Caminho absoluto, existindo ou não.
    """
    return RESOURCE_ROOT.joinpath(*parts)


def user_data_path(*parts: str) -> Path:
    """Caminho de um arquivo gravável do usuário.

    Args:
        *parts: Trecho do caminho relativo à raiz de dados.

    Returns:
        Caminho absoluto, existindo ou não.
    """
    return USER_DATA_ROOT.joinpath(*parts)
