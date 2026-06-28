"""Auto Piano Player — ponto de entrada da aplicação.

Atua como *composition root*: configura o logging, monta as dependências da
camada de domínio (leitura MIDI, mapeamento, teclado e player) e sobe a
interface gráfica. Toda a injeção de dependências acontece aqui.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Garante que a raiz do projeto esteja no sys.path, independentemente do
# diretório de onde o programa for executado.
_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import customtkinter as ctk  # noqa: E402

from src.core.key_mapper import KeyMapper  # noqa: E402
from src.core.keyboard_controller import KeyboardController  # noqa: E402
from src.core.player import MidiPlayer  # noqa: E402
from src.ui.main_window import MainWindow  # noqa: E402
from src.utils.config_manager import ConfigManager  # noqa: E402
from src.utils.logger import get_logger, setup_logging  # noqa: E402


def build_player(config: ConfigManager) -> MidiPlayer:
    """Monta o :class:`MidiPlayer` com suas dependências a partir da config."""
    mapper = KeyMapper(
        config.keymap, transpose=bool(config.get("transpose_out_of_range", True))
    )
    controller = KeyboardController(
        backend=str(config.get("keyboard_backend", "keyboard")),
        tap_duration=float(config.get("tap_duration", 0.0)),
    )
    return MidiPlayer(mapper, controller)


def main() -> None:
    """Inicializa e executa a aplicação."""
    setup_logging()
    logger = get_logger("main")
    logger.info("Iniciando Auto Piano Player.")

    config = ConfigManager()

    ctk.set_appearance_mode(str(config.get("appearance_mode", "Dark")).lower())
    ctk.set_default_color_theme(str(config.get("color_theme", "blue")))

    player = build_player(config)
    app = MainWindow(config, player)

    try:
        app.mainloop()
    finally:
        player.stop()
        config.save_settings()
        logger.info("Aplicação encerrada.")


if __name__ == "__main__":
    main()
