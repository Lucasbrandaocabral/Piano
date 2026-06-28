"""Janela modal de configurações do Auto Piano Player.

Permite ajustar tema, backend de teclado, transposição automática, atalhos
globais e o arquivo de keymap. As mudanças são persistidas via
:class:`ConfigManager` e aplicadas imediatamente ao :class:`MidiPlayer`.
"""

from __future__ import annotations

from pathlib import Path
from tkinter import filedialog
from typing import Callable, Optional

import customtkinter as ctk

from src.core.keyboard_controller import KeyboardController
from src.utils.config_manager import ConfigManager
from src.utils.logger import get_logger

logger = get_logger("settings")

# Paleta local (evita importação circular com main_window).
COLOR_BG = "#16181d"
COLOR_CARD = "#21242c"
COLOR_SUBTEXT = "#9aa0a6"
ACCENT = "#1DB954"
ACCENT_HOVER = "#1ed760"
NEUTRAL = "#2b2f38"
NEUTRAL_HOVER = "#3a3f4b"
FONT_FAMILY = "Segoe UI"


class SettingsWindow(ctk.CTkToplevel):
    """Diálogo de preferências da aplicação."""

    def __init__(
        self,
        parent: ctk.CTk,
        config: ConfigManager,
        player: "object",
        on_apply: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent)
        self._config = config
        self._player = player
        self._on_apply = on_apply

        self._font_title = ctk.CTkFont(FONT_FAMILY, 18, "bold")
        self._font_label = ctk.CTkFont(FONT_FAMILY, 13)
        self._font_section = ctk.CTkFont(FONT_FAMILY, 12, "bold")

        self._init_window(parent)
        self._build_form()

    def _init_window(self, parent: ctk.CTk) -> None:
        """Configura a janela como modal e centralizada sobre a principal."""
        self.title("Configurações")
        self.geometry("520x560")
        self.resizable(False, False)
        self.configure(fg_color=COLOR_BG)
        self.transient(parent)
        self.grid_columnconfigure(0, weight=1)

        # Centraliza sobre a janela-mãe.
        self.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width() - 520) // 2
        y = parent.winfo_y() + (parent.winfo_height() - 560) // 2
        self.geometry(f"+{max(0, x)}+{max(0, y)}")

        self.after(120, self._grab)

    def _grab(self) -> None:
        """Torna a janela modal (após estar visível)."""
        try:
            self.grab_set()
            self.lift()
            self.focus_force()
        except Exception:  # pragma: no cover
            pass

    # ------------------------------------------------------------------ #
    # Formulário
    # ------------------------------------------------------------------ #
    def _build_form(self) -> None:
        """Constrói todos os campos de configuração."""
        ctk.CTkLabel(
            self, text="Configurações", font=self._font_title
        ).grid(row=0, column=0, sticky="w", padx=24, pady=(22, 16))

        card = ctk.CTkScrollableFrame(self, fg_color=COLOR_CARD, corner_radius=16)
        card.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 16))
        card.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        row = 0

        # Tema.
        self._label(card, "Aparência", row)
        self.appearance_menu = ctk.CTkOptionMenu(
            card, values=["Dark", "Light", "System"],
            fg_color=NEUTRAL, button_color=NEUTRAL, button_hover_color=NEUTRAL_HOVER,
        )
        self.appearance_menu.set(self._config.get("appearance_mode", "Dark"))
        self.appearance_menu.grid(row=row, column=1, sticky="e", padx=16, pady=12)
        row += 1

        # Backend de teclado.
        self._label(card, "Backend de teclado", row)
        self.backend_menu = ctk.CTkOptionMenu(
            card, values=["keyboard", "pydirectinput"],
            fg_color=NEUTRAL, button_color=NEUTRAL, button_hover_color=NEUTRAL_HOVER,
        )
        self.backend_menu.set(self._config.get("keyboard_backend", "keyboard"))
        self.backend_menu.grid(row=row, column=1, sticky="e", padx=16, pady=12)
        row += 1

        # Transposição automática.
        self._label(card, "Transpor notas fora do alcance", row)
        self.transpose_switch = ctk.CTkSwitch(card, text="", progress_color=ACCENT)
        if self._config.get("transpose_out_of_range", True):
            self.transpose_switch.select()
        self.transpose_switch.grid(row=row, column=1, sticky="e", padx=16, pady=12)
        row += 1

        # Atalhos.
        ctk.CTkLabel(
            card, text="ATALHOS GLOBAIS", font=self._font_section,
            text_color=COLOR_SUBTEXT,
        ).grid(row=row, column=0, columnspan=2, sticky="w", padx=16, pady=(14, 2))
        row += 1

        hotkeys = self._config.get("hotkeys", {})
        self.hotkey_play = self._hotkey_entry(card, "Play", hotkeys.get("play", "f6"), row)
        row += 1
        self.hotkey_pause = self._hotkey_entry(card, "Pause", hotkeys.get("pause", "f7"), row)
        row += 1
        self.hotkey_stop = self._hotkey_entry(card, "Stop", hotkeys.get("stop", "f8"), row)
        row += 1

        # Arquivo de keymap.
        ctk.CTkLabel(
            card, text="MAPA DE TECLAS", font=self._font_section,
            text_color=COLOR_SUBTEXT,
        ).grid(row=row, column=0, columnspan=2, sticky="w", padx=16, pady=(14, 2))
        row += 1

        self.keymap_entry = ctk.CTkEntry(card, font=self._font_label)
        self.keymap_entry.insert(0, self._config.get("keymap_file", "config/keymap.json"))
        self.keymap_entry.grid(row=row, column=0, sticky="ew", padx=(16, 8), pady=12)
        ctk.CTkButton(
            card, text="Procurar", width=90, fg_color=NEUTRAL, hover_color=NEUTRAL_HOVER,
            command=self._browse_keymap,
        ).grid(row=row, column=1, sticky="e", padx=(0, 16), pady=12)

        # Botões de ação.
        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.grid(row=2, column=0, sticky="e", padx=20, pady=(0, 18))
        ctk.CTkButton(
            actions, text="Cancelar", width=110, height=40, corner_radius=12,
            fg_color=NEUTRAL, hover_color=NEUTRAL_HOVER, command=self._on_cancel,
        ).grid(row=0, column=0, padx=(0, 10))
        ctk.CTkButton(
            actions, text="Salvar", width=130, height=40, corner_radius=12,
            fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color="#04130a",
            command=self._on_save,
        ).grid(row=0, column=1)

    # ------------------------------------------------------------------ #
    # Auxiliares de construção
    # ------------------------------------------------------------------ #
    def _label(self, parent: ctk.CTkBaseClass, text: str, row: int) -> None:
        ctk.CTkLabel(parent, text=text, font=self._font_label).grid(
            row=row, column=0, sticky="w", padx=16, pady=12
        )

    def _hotkey_entry(
        self, parent: ctk.CTkBaseClass, text: str, value: str, row: int
    ) -> ctk.CTkEntry:
        self._label(parent, text, row)
        entry = ctk.CTkEntry(parent, width=120, font=self._font_label)
        entry.insert(0, value)
        entry.grid(row=row, column=1, sticky="e", padx=16, pady=12)
        return entry

    def _browse_keymap(self) -> None:
        path = filedialog.askopenfilename(
            title="Selecionar keymap",
            filetypes=[("JSON", "*.json"), ("Todos os arquivos", "*.*")],
        )
        if path:
            self.keymap_entry.delete(0, "end")
            self.keymap_entry.insert(0, path)

    # ------------------------------------------------------------------ #
    # Ações
    # ------------------------------------------------------------------ #
    def _on_save(self) -> None:
        """Persiste e aplica as configurações."""
        appearance = self.appearance_menu.get()
        backend = self.backend_menu.get()
        transpose = bool(self.transpose_switch.get())

        ctk.set_appearance_mode(appearance.lower())

        self._config.set("appearance_mode", appearance, autosave=False)
        self._config.set("keyboard_backend", backend, autosave=False)
        self._config.set("transpose_out_of_range", transpose, autosave=False)
        self._config.set(
            "hotkeys",
            {
                "play": self.hotkey_play.get().strip() or "f6",
                "pause": self.hotkey_pause.get().strip() or "f7",
                "stop": self.hotkey_stop.get().strip() or "f8",
            },
            autosave=False,
        )
        self._config.set("keymap_file", self.keymap_entry.get().strip(), autosave=False)
        self._config.save_settings()

        # Aplica em tempo real ao player.
        self._player.mapper.update(self._config.reload_keymap(), transpose)
        self._player.controller = KeyboardController(
            backend=backend, tap_duration=float(self._config.get("tap_duration", 0.0))
        )

        logger.info("Configurações salvas e aplicadas.")
        if self._on_apply is not None:
            self._on_apply()
        self._close()

    def _on_cancel(self) -> None:
        self._close()

    def _close(self) -> None:
        try:
            self.grab_release()
        except Exception:  # pragma: no cover
            pass
        self.destroy()
