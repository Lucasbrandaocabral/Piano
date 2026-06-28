"""Leitura e análise de arquivos MIDI usando :mod:`mido`.

Transforma um arquivo ``.mid`` em estruturas de dados puras e imutáveis
(:class:`Song` e :class:`NoteEvent`), sem qualquer dependência de UI ou de
simulação de teclado. O tempo de cada evento já vem em **segundos absolutos**
a partir do início da música, com as mudanças de andamento (tempo) aplicadas.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List, Union

import mido

from src.utils.logger import get_logger

logger = get_logger("midi")

PathLike = Union[str, Path]


@dataclass(frozen=True, slots=True)
class NoteEvent:
    """Evento individual de uma nota MIDI.

    Attributes:
        kind: ``"on"`` (início) ou ``"off"`` (fim) da nota.
        note: Número MIDI da nota (0-127).
        velocity: Intensidade (0-127); ``0`` para eventos de desligamento.
        time: Instante absoluto em segundos desde o início da música.
    """

    kind: str
    note: int
    velocity: int
    time: float


@dataclass(frozen=True, slots=True)
class Song:
    """Representação completa de uma música carregada.

    Attributes:
        name: Nome amigável (nome da faixa ou do arquivo).
        path: Caminho absoluto do arquivo original.
        events: Lista de :class:`NoteEvent` ordenada por tempo.
        note_count: Quantidade de notas tocadas (eventos ``note-on``).
        duration: Duração total em segundos.
        bpm: Andamento inicial em batidas por minuto.
    """

    name: str
    path: Path
    events: List[NoteEvent]
    note_count: int
    duration: float
    bpm: float


class MidiReader:
    """Lê arquivos MIDI e produz objetos :class:`Song`."""

    def read(self, path: PathLike) -> Song:
        """Carrega e analisa um arquivo ``.mid``.

        Args:
            path: Caminho do arquivo MIDI.

        Returns:
            A música analisada como :class:`Song`.

        Raises:
            FileNotFoundError: Se o caminho não existir.
            ValueError: Se o arquivo não puder ser interpretado como MIDI.
        """
        file_path = Path(path).expanduser().resolve()
        if not file_path.exists():
            raise FileNotFoundError(f"Arquivo MIDI não encontrado: {file_path}")

        try:
            midi = mido.MidiFile(str(file_path))
        except (OSError, EOFError, ValueError, IOError) as exc:
            raise ValueError(f"Arquivo MIDI inválido: {file_path} ({exc})") from exc

        events: List[NoteEvent] = []
        abs_time = 0.0
        note_count = 0
        bpm = 120.0
        tempo_found = False
        track_name: str | None = None

        # Iterar diretamente sobre o MidiFile mescla todas as faixas e converte
        # o "delta time" de cada mensagem para segundos, já respeitando os
        # eventos set_tempo. A iteração NÃO dorme em tempo real.
        for message in midi:
            abs_time += message.time

            if message.type == "set_tempo" and not tempo_found:
                bpm = round(mido.tempo2bpm(message.tempo), 2)
                tempo_found = True
            elif message.type == "track_name" and track_name is None:
                name = message.name.strip()
                track_name = name or None
            elif message.type in ("note_on", "note_off") and message.channel == 9:
                # Canal 10 (índice 9) é percussão: notas não-melódicas que viram
                # ruído no piano. Descartadas já na leitura.
                continue
            elif message.type == "note_on" and message.velocity > 0:
                events.append(NoteEvent("on", message.note, message.velocity, abs_time))
                note_count += 1
            elif message.type == "note_off" or (
                message.type == "note_on" and message.velocity == 0
            ):
                events.append(NoteEvent("off", message.note, 0, abs_time))

        events.sort(key=lambda event: event.time)
        duration = events[-1].time if events else float(midi.length)
        name = track_name or file_path.stem

        song = Song(
            name=name,
            path=file_path,
            events=events,
            note_count=note_count,
            duration=duration,
            bpm=bpm,
        )
        logger.info(
            "Música carregada: '%s' | %d notas | %.1fs | %.1f BPM",
            song.name, song.note_count, song.duration, song.bpm,
        )
        return song
