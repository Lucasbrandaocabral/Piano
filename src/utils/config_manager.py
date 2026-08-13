"""Gerenciamento de configuração e persistência em disco.

Responsável por carregar e salvar ``settings.json`` e ``keymap.json``,
sempre mesclando com valores padrão para tolerar arquivos incompletos ou
ausentes. Os caminhos são resolvidos de forma absoluta via :mod:`pathlib`,
independentemente do diretório de trabalho atual.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from src.utils.logger import get_logger
from src.utils.paths import resource_path, user_data_path

logger = get_logger("config")


class ConfigManager:
    """Lê e escreve as preferências do usuário e o mapa de teclas."""

    # Rodando pelo código-fonte, ROOT é a raiz do projeto; empacotado como
    # .exe, é a pasta gravável ao lado do executável (ver src/utils/paths.py).
    ROOT: Path = user_data_path()
    CONFIG_DIR: Path = ROOT / "config"
    SETTINGS_FILE: Path = CONFIG_DIR / "settings.json"

    DEFAULT_SETTINGS: Dict[str, Any] = {
        "appearance_mode": "Dark",
        "color_theme": "blue",
        "last_directory": "",
        "speed": 1.0,
        "loop": False,
        "smart_mode": "balanced",
        "transpose_out_of_range": True,
        "keyboard_backend": "keyboard",
        "tap_duration": 0.0,
        "keymap_file": "config/keymap.json",
        "hotkeys": {"play": "f6", "pause": "f7", "stop": "f8"},
    }

    DEFAULT_KEYMAP: Dict[str, str] = {
        "C4": "q", "C#4": "2", "D4": "w", "D#4": "3", "E4": "e",
        "F4": "r", "F#4": "5", "G4": "t", "G#4": "6", "A4": "y",
        "A#4": "7", "B4": "u", "C5": "i", "C#5": "9", "D5": "o",
        "D#5": "0", "E5": "p",
    }

    def __init__(self) -> None:
        self.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        self._settings: Dict[str, Any] = self._load_settings()
        self._keymap: Dict[str, str] = self._load_keymap()

    # ------------------------------------------------------------------ #
    # Configurações (settings.json)
    # ------------------------------------------------------------------ #
    def _load_settings(self) -> Dict[str, Any]:
        """Carrega as configurações mesclando com os padrões."""
        data: Dict[str, Any] = {}
        if self.SETTINGS_FILE.exists():
            try:
                data = json.loads(self.SETTINGS_FILE.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError) as exc:
                logger.warning("Falha ao ler settings.json (%s); usando padrões.", exc)

        merged = {**self.DEFAULT_SETTINGS, **data}
        # Mescla também o dicionário aninhado de atalhos.
        merged["hotkeys"] = {**self.DEFAULT_SETTINGS["hotkeys"], **data.get("hotkeys", {})}

        if not self.SETTINGS_FILE.exists():
            self._write_json(self.SETTINGS_FILE, merged)
            logger.info("settings.json criado com valores padrão.")
        return merged

    def save_settings(self) -> None:
        """Persiste o estado atual das configurações em disco."""
        self._write_json(self.SETTINGS_FILE, self._settings)
        logger.debug("Configurações salvas em %s", self.SETTINGS_FILE)

    def get(self, key: str, default: Any = None) -> Any:
        """Retorna o valor de uma configuração."""
        return self._settings.get(key, default)

    def set(self, key: str, value: Any, autosave: bool = True) -> None:
        """Define uma configuração e (opcionalmente) salva imediatamente."""
        self._settings[key] = value
        if autosave:
            self.save_settings()

    @property
    def settings(self) -> Dict[str, Any]:
        """Acesso somente-leitura ao dicionário completo de configurações."""
        return self._settings

    # ------------------------------------------------------------------ #
    # Mapa de teclas (keymap.json)
    # ------------------------------------------------------------------ #
    @property
    def keymap_path(self) -> Path:
        """Caminho absoluto do arquivo de keymap configurado."""
        raw = str(self.get("keymap_file", "config/keymap.json"))
        path = Path(raw)
        return path if path.is_absolute() else self.ROOT / path

    def _load_keymap(self) -> Dict[str, str]:
        """Carrega o mapa de teclas do arquivo configurado."""
        path = self.keymap_path
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError) as exc:
                logger.warning("Falha ao ler keymap (%s); usando padrão.", exc)

        keymap = self._bundled_keymap()
        path.parent.mkdir(parents=True, exist_ok=True)
        self._write_json(path, keymap)
        logger.info("keymap.json criado com layout padrão em %s", path)
        return keymap

    @staticmethod
    def _bundled_keymap() -> Dict[str, str]:
        """Layout padrão que acompanha o programa (embutido no .exe)."""
        bundled = resource_path("config", "keymap.json")
        try:
            data = json.loads(bundled.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data:
                return {str(k): str(v) for k, v in data.items()}
        except (json.JSONDecodeError, OSError, ValueError) as exc:
            logger.warning("Keymap embutido indisponível (%s).", exc)
        return dict(ConfigManager.DEFAULT_KEYMAP)

    def reload_keymap(self) -> Dict[str, str]:
        """Recarrega o keymap do disco (após edição externa ou troca de arquivo)."""
        self._keymap = self._load_keymap()
        return self._keymap

    @property
    def keymap(self) -> Dict[str, str]:
        """Mapa de teclas atualmente carregado."""
        return self._keymap

    # ------------------------------------------------------------------ #
    # Auxiliares
    # ------------------------------------------------------------------ #
    @staticmethod
    def _write_json(path: Path, data: Dict[str, Any]) -> None:
        """Escreve um dicionário como JSON formatado em UTF-8."""
        try:
            path.write_text(
                json.dumps(data, indent=4, ensure_ascii=False), encoding="utf-8"
            )
        except OSError as exc:
            logger.error("Não foi possível escrever %s: %s", path, exc)
