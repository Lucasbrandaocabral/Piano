"""Janela principal do Auto Piano Player (CustomTkinter).

Responsável apenas por desenhar a interface e despachar comandos para o
:class:`MidiPlayer`. As atualizações vindas da thread de reprodução chegam por
callbacks e são reagendadas no laço do Tkinter com ``after`` para garantir
segurança entre threads. Os atalhos globais (F6/F7/F8) são registrados aqui.
"""

from __future__ import annotations

from pathlib import Path
from tkinter import filedialog
from typing import Optional

import customtkinter as ctk

from src.core.arranger import Arranger, MODE_BALANCED, MODE_FULL, MODE_MELODY
from src.core.midi_reader import MidiReader, Song
from src.core.player import MidiPlayer, PlayerState
from src.ui.settings_window import SettingsWindow
from src.utils.config_manager import ConfigManager
from src.utils.logger import get_logger
from src.utils.paths import resource_path

logger = get_logger("ui")

try:
    import keyboard as _keyboard_lib
except Exception:  # pragma: no cover
    _keyboard_lib = None

# --------------------------------------------------------------------------- #
# Paleta de cores (inspirada em Spotify / Discord / VSCode)
# --------------------------------------------------------------------------- #
COLOR_BG = "#16181d"
COLOR_SIDEBAR = "#0f1115"
COLOR_CARD = "#21242c"
COLOR_CARD_BORDER = "#2b2f38"
COLOR_TEXT = "#ffffff"
COLOR_SUBTEXT = "#9aa0a6"
ACCENT = "#1DB954"
ACCENT_HOVER = "#1ed760"
DANGER = "#e03e3e"
DANGER_HOVER = "#ff5252"
NEUTRAL = "#2b2f38"
NEUTRAL_HOVER = "#3a3f4b"

#: Cor do badge de status para cada estado.
STATE_COLORS = {
    PlayerState.IDLE: "#5c6370",
    PlayerState.PLAYING: ACCENT,
    PlayerState.PAUSED: "#f2a900",
    PlayerState.STOPPED: DANGER,
    PlayerState.FINISHED: "#4c8bf5",
}

FONT_FAMILY = "Segoe UI"

#: Rótulos amigáveis -> modo interno do arranjador.
MODE_LABELS = {
    "Inteligente": MODE_BALANCED,
    "Só melodia": MODE_MELODY,
    "Completo": MODE_FULL,
}
LABEL_BY_MODE = {mode: label for label, mode in MODE_LABELS.items()}


class MainWindow(ctk.CTk):
    """Janela principal da aplicação."""

    def __init__(self, config: ConfigManager, player: MidiPlayer) -> None:
        super().__init__()
        self._config = config
        self._player = player
        self._reader = MidiReader()
        self._arranger = Arranger()
        self._raw_song: Optional[Song] = None
        self._song: Optional[Song] = None
        self._hotkey_handles: list = []

        # Conecta os callbacks do player a despachos thread-safe.
        self._player.on_progress = self._bridge_progress
        self._player.on_state = self._bridge_state

        self._init_window()
        self._init_fonts()
        self._build_layout()
        self._apply_hotkeys()

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._update_state(self._player.state)

    # ------------------------------------------------------------------ #
    # Configuração da janela
    # ------------------------------------------------------------------ #
    def _init_window(self) -> None:
        """Define título, tamanho e grade base da janela."""
        self.title("Auto Piano Player")
        self.geometry("980x660")
        self.minsize(860, 600)
        self.configure(fg_color=COLOR_BG)
        self._apply_icon()

        self.grid_columnconfigure(0, weight=0)  # Sidebar
        self.grid_columnconfigure(1, weight=1)  # Conteúdo
        self.grid_rowconfigure(0, weight=1)

    def _apply_icon(self) -> None:
        """Aplica o ícone da janela/barra de tarefas, se disponível."""
        icon = resource_path("assets", "icons", "app.ico")
        if not icon.exists():
            return
        def _set() -> None:
            try:
                # .ico só é aceito pelo Tk no Windows; nos demais é ignorado.
                self.iconbitmap(str(icon))
            except Exception as exc:  # pragma: no cover - depende da plataforma.
                logger.debug("Não foi possível aplicar o ícone da janela: %s", exc)

        _set()
        # O CustomTkinter reaplica o próprio ícone logo após criar a janela;
        # reagendar garante que o nosso é o que fica.
        self.after(300, _set)

    def _init_fonts(self) -> None:
        """Pré-instancia as fontes usadas na interface."""
        self.font_title = ctk.CTkFont(FONT_FAMILY, 22, "bold")
        self.font_logo = ctk.CTkFont(FONT_FAMILY, 18, "bold")
        self.font_section = ctk.CTkFont(FONT_FAMILY, 13, "bold")
        self.font_body = ctk.CTkFont(FONT_FAMILY, 14)
        self.font_small = ctk.CTkFont(FONT_FAMILY, 12)
        self.font_value = ctk.CTkFont(FONT_FAMILY, 20, "bold")
        self.font_controls = ctk.CTkFont(FONT_FAMILY, 16, "bold")

    # ------------------------------------------------------------------ #
    # Construção do layout
    # ------------------------------------------------------------------ #
    def _build_layout(self) -> None:
        """Monta a barra lateral e a área de conteúdo."""
        self._build_sidebar()
        self._build_content()

    def _build_sidebar(self) -> None:
        """Barra lateral com identidade visual e acesso às configurações."""
        sidebar = ctk.CTkFrame(self, width=220, corner_radius=0, fg_color=COLOR_SIDEBAR)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)
        sidebar.grid_rowconfigure(3, weight=1)

        ctk.CTkLabel(sidebar, text="🎹", font=ctk.CTkFont(size=40)).grid(
            row=0, column=0, padx=24, pady=(28, 0), sticky="w"
        )
        ctk.CTkLabel(
            sidebar, text="Auto Piano", font=self.font_logo, text_color=COLOR_TEXT
        ).grid(row=1, column=0, padx=24, pady=(8, 0), sticky="w")
        ctk.CTkLabel(
            sidebar, text="Player", font=self.font_small, text_color=ACCENT
        ).grid(row=2, column=0, padx=24, pady=(0, 20), sticky="w")

        ctk.CTkButton(
            sidebar,
            text="⚙   Configurações",
            font=self.font_body,
            height=42,
            corner_radius=10,
            anchor="w",
            fg_color=NEUTRAL,
            hover_color=NEUTRAL_HOVER,
            command=self._open_settings,
        ).grid(row=4, column=0, padx=18, pady=(0, 12), sticky="ew")

        ctk.CTkLabel(
            sidebar,
            text="v1.0.0  •  F6 Play  F7 Pause  F8 Stop",
            font=ctk.CTkFont(FONT_FAMILY, 10),
            text_color=COLOR_SUBTEXT,
        ).grid(row=5, column=0, padx=18, pady=(0, 18), sticky="w")

    def _build_content(self) -> None:
        """Área principal com os cards de música, info, progresso e controles."""
        content = ctk.CTkScrollableFrame(self, corner_radius=0, fg_color=COLOR_BG)
        content.grid(row=0, column=1, sticky="nsew", padx=24, pady=20)
        content.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            content, text="Reprodutor", font=self.font_title, text_color=COLOR_TEXT
        ).grid(row=0, column=0, sticky="w", pady=(0, 16))

        self._build_music_card(content, row=1)
        self._build_info_card(content, row=2)
        self._build_progress_card(content, row=3)
        self._build_controls_card(content, row=4)

    def _card(self, parent: ctk.CTkBaseClass, row: int) -> ctk.CTkFrame:
        """Cria um card padrão (frame arredondado com borda sutil)."""
        card = ctk.CTkFrame(
            parent,
            corner_radius=16,
            fg_color=COLOR_CARD,
            border_width=1,
            border_color=COLOR_CARD_BORDER,
        )
        card.grid(row=row, column=0, sticky="ew", pady=(0, 16))
        card.grid_columnconfigure(0, weight=1)
        return card

    def _section_label(self, parent: ctk.CTkBaseClass, text: str, row: int) -> None:
        """Rótulo de seção em caixa alta dentro de um card."""
        ctk.CTkLabel(
            parent,
            text=text.upper(),
            font=self.font_section,
            text_color=COLOR_SUBTEXT,
        ).grid(row=row, column=0, sticky="w", padx=20, pady=(16, 0))

    # -- Card: Música --------------------------------------------------- #
    def _build_music_card(self, parent: ctk.CTkBaseClass, row: int) -> None:
        card = self._card(parent, row)
        self._section_label(card, "Música", 0)

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.grid(row=1, column=0, sticky="ew", padx=20, pady=(6, 10))
        inner.grid_columnconfigure(0, weight=1)

        self.file_label = ctk.CTkLabel(
            inner,
            text="Nenhum arquivo selecionado",
            font=self.font_body,
            text_color=COLOR_TEXT,
            anchor="w",
        )
        self.file_label.grid(row=0, column=0, sticky="ew", padx=(0, 12))

        ctk.CTkButton(
            inner,
            text="📂  Escolher arquivo",
            font=self.font_body,
            height=42,
            width=180,
            corner_radius=12,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            text_color="#04130a",
            command=self._choose_file,
        ).grid(row=0, column=1, sticky="e")

        # Seletor de arranjo inteligente.
        arrange_row = ctk.CTkFrame(card, fg_color="transparent")
        arrange_row.grid(row=2, column=0, sticky="ew", padx=20, pady=(0, 16))

        ctk.CTkLabel(
            arrange_row, text="🧠  Arranjo", font=self.font_small,
            text_color=COLOR_SUBTEXT,
        ).grid(row=0, column=0, padx=(0, 12))

        current_label = LABEL_BY_MODE.get(
            self._config.get("smart_mode", MODE_BALANCED), "Inteligente"
        )
        self.mode_selector = ctk.CTkSegmentedButton(
            arrange_row,
            values=list(MODE_LABELS.keys()),
            command=self._on_mode_change,
            font=self.font_small,
            selected_color=ACCENT,
            selected_hover_color=ACCENT_HOVER,
            unselected_color=NEUTRAL,
            unselected_hover_color=NEUTRAL_HOVER,
        )
        self.mode_selector.set(current_label)
        self.mode_selector.grid(row=0, column=1, sticky="w")

    # -- Card: Informações --------------------------------------------- #
    def _build_info_card(self, parent: ctk.CTkBaseClass, row: int) -> None:
        card = self._card(parent, row)
        self._section_label(card, "Informações", 0)

        grid = ctk.CTkFrame(card, fg_color="transparent")
        grid.grid(row=1, column=0, sticky="ew", padx=20, pady=(10, 18))
        for col in range(4):
            grid.grid_columnconfigure(col, weight=1, uniform="info")

        self.info_name = self._info_cell(grid, "Nome", "—", 0)
        self.info_notes = self._info_cell(grid, "Notas", "—", 1)
        self.info_duration = self._info_cell(grid, "Tempo total", "—", 2)
        self.info_bpm = self._info_cell(grid, "BPM", "—", 3)

    def _info_cell(
        self, parent: ctk.CTkBaseClass, title: str, value: str, col: int
    ) -> ctk.CTkLabel:
        """Cria uma célula 'rótulo + valor' do card de informações."""
        cell = ctk.CTkFrame(parent, fg_color="transparent")
        cell.grid(row=0, column=col, sticky="ew", padx=(0 if col == 0 else 8, 0))
        ctk.CTkLabel(
            cell, text=title, font=self.font_small, text_color=COLOR_SUBTEXT, anchor="w"
        ).grid(row=0, column=0, sticky="w")
        value_label = ctk.CTkLabel(
            cell, text=value, font=self.font_value, text_color=COLOR_TEXT, anchor="w"
        )
        value_label.grid(row=1, column=0, sticky="w", pady=(2, 0))
        return value_label

    # -- Card: Progresso ----------------------------------------------- #
    def _build_progress_card(self, parent: ctk.CTkBaseClass, row: int) -> None:
        card = self._card(parent, row)

        bar_row = ctk.CTkFrame(card, fg_color="transparent")
        bar_row.grid(row=0, column=0, sticky="ew", padx=20, pady=20)
        bar_row.grid_columnconfigure(1, weight=1)

        self.time_current = ctk.CTkLabel(
            bar_row, text="00:00", font=self.font_small, text_color=COLOR_SUBTEXT
        )
        self.time_current.grid(row=0, column=0, padx=(0, 12))

        self.progress_bar = ctk.CTkProgressBar(
            bar_row,
            height=10,
            corner_radius=6,
            progress_color=ACCENT,
            fg_color=NEUTRAL,
        )
        self.progress_bar.set(0.0)
        self.progress_bar.grid(row=0, column=1, sticky="ew")

        self.time_total = ctk.CTkLabel(
            bar_row, text="00:00", font=self.font_small, text_color=COLOR_SUBTEXT
        )
        self.time_total.grid(row=0, column=2, padx=(12, 0))

    # -- Card: Controles ----------------------------------------------- #
    def _build_controls_card(self, parent: ctk.CTkBaseClass, row: int) -> None:
        card = self._card(parent, row)
        card.grid_columnconfigure(0, weight=1)

        # Linha de botões + status.
        top = ctk.CTkFrame(card, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=20, pady=(20, 8))
        top.grid_columnconfigure(3, weight=1)

        self.btn_play = ctk.CTkButton(
            top, text="▶  Play", font=self.font_controls, width=120, height=46,
            corner_radius=14, fg_color=ACCENT, hover_color=ACCENT_HOVER,
            text_color="#04130a", command=self._on_play,
        )
        self.btn_play.grid(row=0, column=0, padx=(0, 10))

        self.btn_pause = ctk.CTkButton(
            top, text="⏸  Pause", font=self.font_controls, width=120, height=46,
            corner_radius=14, fg_color=NEUTRAL, hover_color=NEUTRAL_HOVER,
            command=self._on_pause,
        )
        self.btn_pause.grid(row=0, column=1, padx=(0, 10))

        self.btn_stop = ctk.CTkButton(
            top, text="■  Stop", font=self.font_controls, width=120, height=46,
            corner_radius=14, fg_color=DANGER, hover_color=DANGER_HOVER,
            command=self._on_stop,
        )
        self.btn_stop.grid(row=0, column=2, padx=(0, 10))

        self.status_badge = ctk.CTkLabel(
            top, text="Pronto", font=self.font_section, height=34, width=120,
            corner_radius=10, fg_color=STATE_COLORS[PlayerState.IDLE],
            text_color="#ffffff",
        )
        self.status_badge.grid(row=0, column=3, sticky="e")

        # Linha de velocidade + loop.
        bottom = ctk.CTkFrame(card, fg_color="transparent")
        bottom.grid(row=1, column=0, sticky="ew", padx=20, pady=(8, 20))
        bottom.grid_columnconfigure(1, weight=1)

        speed_value = float(self._config.get("speed", 1.0))
        ctk.CTkLabel(
            bottom, text="Velocidade", font=self.font_small, text_color=COLOR_SUBTEXT
        ).grid(row=0, column=0, sticky="w")

        self.speed_label = ctk.CTkLabel(
            bottom, text=f"{int(speed_value * 100)}%", font=self.font_section,
            text_color=ACCENT, width=60,
        )
        self.speed_label.grid(row=0, column=2, sticky="e")

        self.speed_slider = ctk.CTkSlider(
            bottom, from_=50, to=200, number_of_steps=6,
            button_color=ACCENT, button_hover_color=ACCENT_HOVER,
            progress_color=ACCENT, command=self._on_speed_change,
        )
        self.speed_slider.set(speed_value * 100)
        self.speed_slider.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(8, 12))

        ctk.CTkLabel(
            bottom, text="50%   75%   100%   125%   150%   175%   200%",
            font=ctk.CTkFont(FONT_FAMILY, 10), text_color=COLOR_SUBTEXT,
        ).grid(row=2, column=0, columnspan=3, sticky="ew")

        self.loop_switch = ctk.CTkSwitch(
            bottom, text="Repetir (Loop)", font=self.font_body,
            progress_color=ACCENT, command=self._on_loop_toggle,
        )
        if self._config.get("loop", False):
            self.loop_switch.select()
            self._player.loop = True
        self.loop_switch.grid(row=3, column=0, columnspan=3, sticky="w", pady=(14, 0))

        self._player.speed = speed_value

    # ------------------------------------------------------------------ #
    # Ações da interface
    # ------------------------------------------------------------------ #
    def _choose_file(self) -> None:
        """Abre o seletor de arquivos e carrega o MIDI escolhido."""
        initial = self._config.get("last_directory") or str(Path.home())
        path = filedialog.askopenfilename(
            title="Selecionar arquivo MIDI",
            initialdir=initial,
            filetypes=[("Arquivos MIDI", "*.mid *.midi"), ("Todos os arquivos", "*.*")],
        )
        if not path:
            return
        self._load_song(Path(path))

    def _load_song(self, path: Path) -> None:
        """Lê o arquivo MIDI original e aplica o arranjo selecionado."""
        try:
            raw = self._reader.read(path)
        except (FileNotFoundError, ValueError) as exc:
            logger.error("Erro ao carregar MIDI: %s", exc)
            self.file_label.configure(text=f"Erro: {exc}", text_color=DANGER)
            return

        self._raw_song = raw
        self._config.set("last_directory", str(path.parent))
        self.file_label.configure(text=path.name, text_color=COLOR_TEXT)
        self._refresh_arrangement()

    def _refresh_arrangement(self) -> None:
        """Arranja a música carregada conforme o modo atual e atualiza a UI."""
        if self._raw_song is None:
            return
        mode = self._config.get("smart_mode", MODE_BALANCED)
        song = self._arranger.arrange(self._raw_song, mode)
        self._song = song
        self._player.set_song(song)

        notes_text = str(song.note_count)
        if mode != MODE_FULL and song.note_count != self._raw_song.note_count:
            notes_text = f"{song.note_count}  ({self._raw_song.note_count})"

        self.info_name.configure(text=self._ellipsize(song.name, 18))
        self.info_notes.configure(text=notes_text)
        self.info_duration.configure(text=self._format_time(song.duration))
        self.info_bpm.configure(text=f"{song.bpm:g}")
        self.time_total.configure(text=self._format_time(song.duration))
        self.time_current.configure(text="00:00")
        self.progress_bar.set(0.0)

    def _on_mode_change(self, label: str) -> None:
        """Troca o modo de arranjo, persiste a escolha e re-arranja a música."""
        mode = MODE_LABELS.get(label, MODE_BALANCED)
        self._config.set("smart_mode", mode)
        self._refresh_arrangement()

    def _on_play(self) -> None:
        if self._song is None:
            self._choose_file()
            return
        self._player.play()

    def _on_pause(self) -> None:
        self._player.toggle_pause()

    def _on_stop(self) -> None:
        self._player.stop()
        self.progress_bar.set(0.0)
        self.time_current.configure(text="00:00")

    def _on_speed_change(self, value: float) -> None:
        """Aplica a velocidade selecionada ao player (ao vivo) e salva."""
        snapped = round(value / 25) * 25
        speed = snapped / 100.0
        self._player.speed = speed
        self.speed_label.configure(text=f"{int(snapped)}%")
        self._config.set("speed", speed)

    def _on_loop_toggle(self) -> None:
        enabled = bool(self.loop_switch.get())
        self._player.loop = enabled
        self._config.set("loop", enabled)

    def _open_settings(self) -> None:
        """Abre a janela de configurações."""
        SettingsWindow(self, self._config, self._player, on_apply=self._on_settings_applied)

    def _on_settings_applied(self) -> None:
        """Callback chamado após salvar as configurações."""
        self._apply_hotkeys()
        self.loop_switch.select() if self._player.loop else self.loop_switch.deselect()

    # ------------------------------------------------------------------ #
    # Callbacks do player (thread -> UI)
    # ------------------------------------------------------------------ #
    def _bridge_progress(self, current: float, total: float) -> None:
        """Reagenda a atualização de progresso no laço do Tkinter."""
        self.after(0, self._update_progress, current, total)

    def _bridge_state(self, state: PlayerState) -> None:
        self.after(0, self._update_state, state)

    def _update_progress(self, current: float, total: float) -> None:
        fraction = 0.0 if total <= 0 else max(0.0, min(1.0, current / total))
        self.progress_bar.set(fraction)
        self.time_current.configure(text=self._format_time(current))

    def _update_state(self, state: PlayerState) -> None:
        """Atualiza o badge de status e o texto do botão de pausa."""
        self.status_badge.configure(
            text=state.value, fg_color=STATE_COLORS.get(state, NEUTRAL)
        )
        if state == PlayerState.PAUSED:
            self.btn_pause.configure(text="▶  Retomar")
        else:
            self.btn_pause.configure(text="⏸  Pause")
        if state in (PlayerState.STOPPED, PlayerState.FINISHED):
            self.progress_bar.set(0.0 if state == PlayerState.STOPPED else 1.0)

    # ------------------------------------------------------------------ #
    # Atalhos globais
    # ------------------------------------------------------------------ #
    def _apply_hotkeys(self) -> None:
        """(Re)registra os atalhos globais a partir das configurações."""
        if _keyboard_lib is None:
            logger.warning("Atalhos globais indisponíveis (lib 'keyboard' ausente).")
            return

        self._clear_hotkeys()
        hotkeys = self._config.get("hotkeys", {})
        bindings = {
            hotkeys.get("play", "f6"): self._on_play,
            hotkeys.get("pause", "f7"): self._on_pause,
            hotkeys.get("stop", "f8"): self._on_stop,
        }
        for combo, action in bindings.items():
            try:
                handle = _keyboard_lib.add_hotkey(
                    combo, lambda act=action: self.after(0, act)
                )
                self._hotkey_handles.append(handle)
            except Exception as exc:  # pragma: no cover
                logger.error("Falha ao registrar atalho %r: %s", combo, exc)

    def _clear_hotkeys(self) -> None:
        """Remove os atalhos previamente registrados."""
        if _keyboard_lib is None:
            return
        for handle in self._hotkey_handles:
            try:
                _keyboard_lib.remove_hotkey(handle)
            except Exception:  # pragma: no cover
                pass
        self._hotkey_handles.clear()

    # ------------------------------------------------------------------ #
    # Utilidades e encerramento
    # ------------------------------------------------------------------ #
    @staticmethod
    def _format_time(seconds: float) -> str:
        """Formata segundos como ``MM:SS``."""
        seconds = max(0, int(seconds))
        return f"{seconds // 60:02d}:{seconds % 60:02d}"

    @staticmethod
    def _ellipsize(text: str, limit: int) -> str:
        """Trunca um texto longo com reticências."""
        return text if len(text) <= limit else text[: limit - 1] + "…"

    def _on_close(self) -> None:
        """Encerra a aplicação com segurança."""
        logger.info("Encerrando aplicação.")
        self._clear_hotkeys()
        self._player.stop()
        self.destroy()
