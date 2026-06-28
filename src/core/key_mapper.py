"""Conversão de notas MIDI para teclas físicas do teclado.

A classe :class:`KeyMapper` recebe um dicionário ``{"C4": "q", ...}`` e resolve,
para cada número MIDI, qual tecla deve ser acionada. Quando uma nota está fora
do alcance do mapa, é feita uma transposição automática de oitava (opcional)
para a oitava disponível mais próxima daquela classe de altura (pitch class).
"""

from __future__ import annotations

import re
from typing import Dict, Optional

from src.utils.logger import get_logger

logger = get_logger("keymap")

#: Nomes das 12 classes de altura na notação científica.
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

#: Validação/parse de um nome de nota, ex.: "C#4", "A-1".
_NAME_RE = re.compile(r"^([A-G]#?)(-?\d+)$")


def number_to_name(note: int) -> str:
    """Converte um número MIDI em nome científico (ex.: ``60`` -> ``"C4"``)."""
    return f"{NOTE_NAMES[note % 12]}{note // 12 - 1}"


class KeyMapper:
    """Mapeia números de notas MIDI para teclas do teclado."""

    def __init__(self, keymap: Dict[str, str], transpose: bool = True) -> None:
        """Inicializa o mapeador.

        Args:
            keymap: Dicionário nome-da-nota -> tecla (ex.: ``{"C4": "q"}``).
            transpose: Se ``True``, transpõe notas fora do alcance para a
                oitava disponível mais próxima.
        """
        self._raw: Dict[str, str] = {}
        self._by_pitch: Dict[str, Dict[int, str]] = {}
        self._transpose = transpose
        self.update(keymap, transpose)

    def update(self, keymap: Dict[str, str], transpose: Optional[bool] = None) -> None:
        """Substitui o mapa de teclas e reconstrói os índices internos.

        Args:
            keymap: Novo dicionário nome-da-nota -> tecla.
            transpose: Novo valor para a transposição (mantém o atual se ``None``).
        """
        if transpose is not None:
            self._transpose = transpose
        self._raw = dict(keymap)
        self._by_pitch = {}
        for name, key in self._raw.items():
            match = _NAME_RE.match(name.strip())
            if not match:
                logger.warning("Entrada de keymap ignorada (nome inválido): %r", name)
                continue
            pitch_class, octave = match.group(1), int(match.group(2))
            self._by_pitch.setdefault(pitch_class, {})[octave] = key
        logger.info("Keymap carregado: %d teclas mapeadas.", len(self._raw))

    def get_key(self, note: int) -> Optional[str]:
        """Retorna a tecla para um número MIDI, ou ``None`` se não houver.

        Args:
            note: Número MIDI da nota (0-127).

        Returns:
            A tecla correspondente, possivelmente transposta de oitava, ou
            ``None`` quando a classe de altura não existe no mapa.
        """
        name = number_to_name(note)
        direct = self._raw.get(name)
        if direct is not None:
            return direct

        if not self._transpose:
            return None

        pitch_class = NOTE_NAMES[note % 12]
        octaves = self._by_pitch.get(pitch_class)
        if not octaves:
            return None

        target_octave = note // 12 - 1
        nearest = min(octaves, key=lambda octave: abs(octave - target_octave))
        return octaves[nearest]

    @property
    def transpose(self) -> bool:
        """Indica se a transposição automática está ativa."""
        return self._transpose

    @transpose.setter
    def transpose(self, value: bool) -> None:
        self._transpose = value

    @property
    def size(self) -> int:
        """Quantidade de teclas mapeadas."""
        return len(self._raw)
