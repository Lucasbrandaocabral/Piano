"""Mecanismo de reprodução do Auto Piano Player.

A classe :class:`MidiPlayer` orquestra o fluxo
``Song -> KeyMapper -> KeyboardController`` dentro de uma thread dedicada,
de modo que a interface gráfica nunca trave.

O avanço temporal usa um **relógio virtual**::

    posicao_da_musica += (tempo_real_decorrido) * velocidade

Esse modelo permite alterar a velocidade ao vivo, pausar e retomar sem acumular
desvio (drift), e calcular o progresso de forma estável.
"""

from __future__ import annotations

import threading
import time
from enum import Enum
from typing import Callable, Optional

from src.core.key_mapper import KeyMapper
from src.core.keyboard_controller import KeyboardController
from src.core.midi_reader import NoteEvent, Song
from src.utils.logger import get_logger

logger = get_logger("player")

#: Resolução do laço de reprodução (segundos). ~2 ms dá precisão adequada.
_TICK = 0.002
#: Intervalo mínimo entre atualizações de progresso (segundos de relógio real).
_PROGRESS_INTERVAL = 0.05

ProgressCallback = Callable[[float, float], None]


class PlayerState(str, Enum):
    """Estados possíveis do reprodutor."""

    IDLE = "Pronto"
    PLAYING = "Tocando"
    PAUSED = "Pausado"
    STOPPED = "Parado"
    FINISHED = "Finalizado"


StateCallback = Callable[[PlayerState], None]


class MidiPlayer:
    """Reproduz uma :class:`Song` simulando o teclado, em segundo plano."""

    MIN_SPEED = 0.25
    MAX_SPEED = 4.0

    def __init__(self, mapper: KeyMapper, controller: KeyboardController) -> None:
        """Inicializa o player com suas dependências.

        Args:
            mapper: Conversor de notas MIDI em teclas.
            controller: Simulador de teclado.
        """
        self.mapper = mapper
        self.controller = controller

        self._song: Optional[Song] = None
        self._speed = 1.0
        self._loop = False
        self._state = PlayerState.IDLE

        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()  # set() == pausado

        # Callbacks de interface (thread-safe sob responsabilidade do chamador).
        self.on_progress: Optional[ProgressCallback] = None
        self.on_state: Optional[StateCallback] = None

    # ------------------------------------------------------------------ #
    # Propriedades públicas
    # ------------------------------------------------------------------ #
    @property
    def song(self) -> Optional[Song]:
        """Música atualmente carregada."""
        return self._song

    @property
    def state(self) -> PlayerState:
        """Estado atual do reprodutor."""
        return self._state

    @property
    def speed(self) -> float:
        """Multiplicador de velocidade atual."""
        return self._speed

    @speed.setter
    def speed(self, value: float) -> None:
        self._speed = max(self.MIN_SPEED, min(self.MAX_SPEED, float(value)))
        logger.debug("Velocidade ajustada para %.2fx", self._speed)

    @property
    def loop(self) -> bool:
        """Se a reprodução reinicia automaticamente ao terminar."""
        return self._loop

    @loop.setter
    def loop(self, value: bool) -> None:
        self._loop = bool(value)

    @property
    def is_active(self) -> bool:
        """``True`` se a thread de reprodução está em execução."""
        return self._thread is not None and self._thread.is_alive()

    @property
    def is_paused(self) -> bool:
        """``True`` se a reprodução está pausada."""
        return self._pause_event.is_set()

    # ------------------------------------------------------------------ #
    # Controle de reprodução
    # ------------------------------------------------------------------ #
    def set_song(self, song: Song) -> None:
        """Define a música a ser reproduzida, parando qualquer execução atual."""
        self.stop()
        self._song = song
        self._set_state(PlayerState.IDLE)

    def play(self) -> None:
        """Inicia ou retoma a reprodução."""
        if self._song is None:
            logger.warning("play() ignorado: nenhuma música carregada.")
            return

        if self.is_active:
            if self.is_paused:
                self.resume()
            return

        self._stop_event.clear()
        self._pause_event.clear()
        self._thread = threading.Thread(
            target=self._run, name="MidiPlayerThread", daemon=True
        )
        self._set_state(PlayerState.PLAYING)
        self._thread.start()
        logger.info("Reprodução iniciada: %s", self._song.name)

    def pause(self) -> None:
        """Pausa a reprodução e libera as teclas pressionadas."""
        if self.is_active and not self.is_paused:
            self._pause_event.set()
            self.controller.release_all()
            self._set_state(PlayerState.PAUSED)
            logger.info("Reprodução pausada.")

    def resume(self) -> None:
        """Retoma uma reprodução pausada."""
        if self.is_active and self.is_paused:
            self._pause_event.clear()
            self._set_state(PlayerState.PLAYING)
            logger.info("Reprodução retomada.")

    def toggle_pause(self) -> None:
        """Alterna entre pausar e retomar."""
        if not self.is_active:
            self.play()
        elif self.is_paused:
            self.resume()
        else:
            self.pause()

    def stop(self) -> None:
        """Interrompe a reprodução e libera todas as teclas."""
        if self.is_active:
            self._stop_event.set()
            self._pause_event.clear()
            thread = self._thread
            if thread is not None and thread is not threading.current_thread():
                thread.join(timeout=2.0)
            self.controller.release_all()
            self._set_state(PlayerState.STOPPED)
            logger.info("Reprodução parada.")
        self._thread = None

    # ------------------------------------------------------------------ #
    # Execução interna (roda na thread)
    # ------------------------------------------------------------------ #
    def _run(self) -> None:
        """Laço principal da thread: toca a música, repetindo se em loop."""
        try:
            while not self._stop_event.is_set():
                self._play_pass()
                if self._stop_event.is_set() or not self._loop:
                    break
        except Exception:  # pragma: no cover - robustez em runtime.
            logger.exception("Erro inesperado durante a reprodução.")
        finally:
            self.controller.release_all()
            if not self._stop_event.is_set():
                song = self._song
                if song is not None and self.on_progress is not None:
                    self.on_progress(song.duration, song.duration)
                self._set_state(PlayerState.FINISHED)
                logger.info("Reprodução finalizada.")

    def _play_pass(self) -> None:
        """Reproduz a música uma única vez (uma passada)."""
        assert self._song is not None
        events = self._song.events
        total = self._song.duration
        index = 0
        song_pos = 0.0
        last_clock = time.perf_counter()
        last_report = 0.0

        while index < len(events):
            if self._stop_event.is_set():
                return

            now = time.perf_counter()

            if self._pause_event.is_set():
                # Pausado: não avança o relógio virtual; mantém o tempo base.
                time.sleep(0.02)
                last_clock = time.perf_counter()
                continue

            delta = now - last_clock
            last_clock = now
            song_pos += delta * self._speed

            # Dispara todos os eventos cujo tempo já foi alcançado.
            while index < len(events) and events[index].time <= song_pos:
                self._dispatch(events[index])
                index += 1

            if now - last_report >= _PROGRESS_INTERVAL:
                self._report_progress(min(song_pos, total), total)
                last_report = now

            time.sleep(_TICK)

        self._report_progress(min(song_pos, total), total)

    def _dispatch(self, event: NoteEvent) -> None:
        """Aciona o teclado para um único evento de nota."""
        key = self.mapper.get_key(event.note)
        if key is None:
            logger.debug("Nota %d sem tecla mapeada (ignorada).", event.note)
            return
        if event.kind == "on":
            self.controller.press(key)
            logger.debug("note-on %d -> '%s' @ %.3fs", event.note, key, event.time)
        else:
            self.controller.release(key)

    def _report_progress(self, current: float, total: float) -> None:
        """Encaminha o progresso ao callback, se definido."""
        if self.on_progress is not None:
            self.on_progress(current, total)

    def _set_state(self, state: PlayerState) -> None:
        """Atualiza o estado e notifica o callback."""
        self._state = state
        if self.on_state is not None:
            self.on_state(state)
