"""Arranjador inteligente: simplifica uma :class:`Song` para soar bem no piano.

Arranjos completos têm dezenas de notas simultâneas e ficam caóticos quando
tocados por um único piano de jogo. Este módulo transforma a música em uma
textura limpa e tocável, operando sobre as estruturas em memória (sem mexer no
arquivo original):

* **Centralização de oitava** — desloca a música em blocos de 12 semitons para
  caber na faixa do teclado, evitando que notas "saltem" de oitava.
* **Redução de polifonia** — a cada acorde mantém a melodia (nota mais aguda)
  e, opcionalmente, o baixo (nota mais grave), descartando o recheio.

Modos:
    ``balanced`` — melodia + baixo (padrão; soa cheio e limpo).
    ``melody``   — apenas a melodia (uma linha só).
    ``full``     — sem redução (toca tudo; pode soar caótico).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

from src.core.midi_reader import NoteEvent, Song
from src.utils.logger import get_logger

logger = get_logger("arranger")

#: Limites da faixa tocável do keymap padrão (C2..C7).
PLAYABLE_LOW = 36
PLAYABLE_HIGH = 96
#: Notas iniciadas dentro desta janela (s) contam como o mesmo acorde.
GROUP_WINDOW = 0.05
#: Só vira "baixo" o que estiver abaixo desta nota (C4 = 60).
BASS_MAX_NOTE = 60
#: Durações de legato (s).
MIN_DUR = 0.06
TAIL_DUR = 0.4

MODE_BALANCED = "balanced"
MODE_MELODY = "melody"
MODE_FULL = "full"
VALID_MODES = (MODE_BALANCED, MODE_MELODY, MODE_FULL)


@dataclass
class _Interval:
    """Nota com início e fim absolutos (segundos)."""

    start: float
    end: float
    note: int


class Arranger:
    """Transforma uma :class:`Song` densa em uma versão tocável."""

    def arrange(self, song: Song, mode: str = MODE_BALANCED) -> Song:
        """Retorna uma nova :class:`Song` simplificada conforme o modo.

        Args:
            song: Música original (já sem bateria, vinda do :class:`MidiReader`).
            mode: ``"balanced"``, ``"melody"`` ou ``"full"``.

        Returns:
            A música arranjada (ou a própria, no modo ``full``).
        """
        if mode == MODE_FULL or not song.events:
            return song

        intervals = self._pair_intervals(song.events)
        if not intervals:
            return song

        shift = self._best_octave_shift([iv.note for iv in intervals])
        if shift:
            for iv in intervals:
                iv.note = max(0, min(127, iv.note + shift))

        groups = self._group_onsets(intervals)
        voices: List[List[NoteEvent]] = [self._voice_events(groups, "top", 100)]
        if mode == MODE_BALANCED:
            voices.append(self._voice_events(groups, "bottom", 78))

        events = self._merge(voices)
        note_count = sum(1 for event in events if event.kind == "on")
        logger.info(
            "Arranjo '%s' (%s): %d -> %d notas | shift de oitava %+d",
            song.name, mode, song.note_count, note_count, shift,
        )
        return Song(
            name=song.name,
            path=song.path,
            events=events,
            note_count=note_count,
            duration=song.duration,
            bpm=song.bpm,
        )

    # ------------------------------------------------------------------ #
    # Etapas internas
    # ------------------------------------------------------------------ #
    @staticmethod
    def _pair_intervals(events: List[NoteEvent]) -> List[_Interval]:
        """Casa eventos on/off em intervalos (start, end, nota)."""
        active: dict[int, List[float]] = {}
        intervals: List[_Interval] = []
        for event in events:
            if event.kind == "on":
                active.setdefault(event.note, []).append(event.time)
            else:
                stack = active.get(event.note)
                if stack:
                    start = stack.pop(0)
                    intervals.append(_Interval(start, event.time, event.note))
        intervals.sort(key=lambda interval: interval.start)
        return intervals

    @staticmethod
    def _best_octave_shift(notes: List[int]) -> int:
        """Escolhe o deslocamento (em oitavas) que melhor encaixa na faixa."""
        if not notes:
            return 0

        def out_of_range(shift: int) -> int:
            return sum(
                1 for n in notes if not (PLAYABLE_LOW <= n + shift <= PLAYABLE_HIGH)
            )

        best_shift, best_count = 0, out_of_range(0)
        for shift in (-24, -12, 12, 24):
            count = out_of_range(shift)
            if count < best_count:
                best_count, best_shift = count, shift
        return best_shift

    @staticmethod
    def _group_onsets(intervals: List[_Interval]) -> List[Tuple[float, List[int]]]:
        """Agrupa notas com início próximo em acordes -> [(tempo, [notas])]."""
        groups: List[Tuple[float, List[int]]] = []
        for interval in intervals:
            if groups and interval.start - groups[-1][0] <= GROUP_WINDOW:
                groups[-1][1].append(interval.note)
            else:
                groups.append((interval.start, [interval.note]))
        return groups

    @staticmethod
    def _voice_events(
        groups: List[Tuple[float, List[int]]], pick: str, velocity: int
    ) -> List[NoteEvent]:
        """Constrói uma voz monofônica (melodia ou baixo) com legato."""
        sequence: List[Tuple[float, int]] = []
        for time, chord in groups:
            if pick == "top":
                note = max(chord)
            else:
                note = min(chord)
                # Sem baixo se o acorde tem só uma nota (ou o grave É a melodia),
                # ou se o grave já está na região aguda — evita duplicar a melodia.
                if note >= BASS_MAX_NOTE or note == max(chord):
                    continue
            if sequence and sequence[-1][1] == note and time - sequence[-1][0] < MIN_DUR:
                continue  # não re-dispara a mesma nota instantaneamente
            sequence.append((time, note))

        events: List[NoteEvent] = []
        for i, (start, note) in enumerate(sequence):
            end = sequence[i + 1][0] if i + 1 < len(sequence) else start + TAIL_DUR
            end = max(end, start + MIN_DUR)
            events.append(NoteEvent("on", note, velocity, start))
            events.append(NoteEvent("off", note, 0, end))
        return events

    @staticmethod
    def _merge(voices: List[List[NoteEvent]]) -> List[NoteEvent]:
        """Une as vozes e ordena (note-off antes de note-on no mesmo instante)."""
        events: List[NoteEvent] = []
        for voice in voices:
            events.extend(voice)
        events.sort(key=lambda event: (event.time, 0 if event.kind == "off" else 1))
        return events
