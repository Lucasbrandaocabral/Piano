"""Simplificador de MIDI para piano de jogo.

Arranjos completos (banda/orquestra) têm dezenas de notas simultâneas e soam como
"papa" quando reproduzidos em um único piano. Esta ferramenta reduz a música a
uma textura limpa e tocável:

* ``melody`` — apenas a linha melódica (nota mais aguda a cada instante).
* ``piano``  — melodia + baixo (nota mais grave), duas vozes.

A bateria (canal 10 / channel 9) é sempre descartada, pois suas notas não têm
relação com alturas musicais e viram ruído no piano.

Uso:
    python tools/simplify_midi.py "songs/Minha Musica.mid" --mode piano
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

import mido

#: Codificação temporal de saída: 480 ticks/batida a 120 BPM => 960 ticks/segundo.
_TPB = 480
_TEMPO = mido.bpm2tempo(120)
_TICKS_PER_SEC = _TPB * 1_000_000 / _TEMPO

#: Notas iniciadas dentro desta janela (s) são tratadas como um mesmo acorde.
_GROUP_WINDOW = 0.05
#: Só vira "baixo" o que estiver abaixo desta nota (C4 = 60).
_BASS_MAX_NOTE = 60
#: Duração mínima e da última nota de cada voz.
_MIN_DUR = 0.06
_TAIL_DUR = 0.4

DRUM_CHANNEL = 9


@dataclass
class _Note:
    start: float
    end: float
    note: int


def _extract_notes(midi: mido.MidiFile) -> List[_Note]:
    """Extrai todas as notas (exceto bateria) com tempos absolutos em segundos."""
    notes: List[_Note] = []
    active: dict[Tuple[int, int], float] = {}
    abs_t = 0.0
    for msg in midi:
        abs_t += msg.time
        channel = getattr(msg, "channel", None)
        if channel == DRUM_CHANNEL:
            continue
        if msg.type == "note_on" and msg.velocity > 0:
            active[(channel, msg.note)] = abs_t
        elif msg.type == "note_off" or (msg.type == "note_on" and msg.velocity == 0):
            start = active.pop((channel, msg.note), None)
            if start is not None:
                notes.append(_Note(start, abs_t, msg.note))
    notes.sort(key=lambda n: n.start)
    return notes


def _group_onsets(notes: List[_Note]) -> List[Tuple[float, List[int]]]:
    """Agrupa notas com início próximo (acordes) -> [(tempo, [notas])]."""
    groups: List[Tuple[float, List[int]]] = []
    for n in notes:
        if groups and n.start - groups[-1][0] <= _GROUP_WINDOW:
            groups[-1][1].append(n.note)
        else:
            groups.append((n.start, [n.note]))
    return groups


def _build_voice(
    groups: List[Tuple[float, List[int]]], pick: str
) -> List[Tuple[float, int]]:
    """Constrói uma voz monofônica escolhendo a nota mais aguda/grave de cada acorde."""
    voice: List[Tuple[float, int]] = []
    for time, chord in groups:
        note = max(chord) if pick == "top" else min(chord)
        if pick == "bottom" and note >= _BASS_MAX_NOTE:
            continue
        if voice and voice[-1][1] == note and time - voice[-1][0] < _MIN_DUR:
            continue  # evita re-disparar a mesma nota instantaneamente
        voice.append((time, note))
    return voice


def _voice_to_events(
    voice: List[Tuple[float, int]], velocity: int
) -> List[Tuple[int, str, int, int]]:
    """Converte uma voz em eventos (tick_absoluto, tipo, nota, velocity), com legato."""
    events: List[Tuple[int, str, int, int]] = []
    for i, (start, note) in enumerate(voice):
        end = voice[i + 1][0] if i + 1 < len(voice) else start + _TAIL_DUR
        end = max(end, start + _MIN_DUR)
        events.append((round(start * _TICKS_PER_SEC), "on", note, velocity))
        events.append((round(end * _TICKS_PER_SEC), "off", note, 0))
    return events


def simplify(path: Path, mode: str) -> Path:
    """Simplifica um arquivo MIDI e salva a versão reduzida ao lado do original.

    Args:
        path: Caminho do MIDI de entrada.
        mode: ``"melody"`` (só melodia) ou ``"piano"`` (melodia + baixo).

    Returns:
        Caminho do arquivo gerado.
    """
    midi = mido.MidiFile(str(path))
    notes = _extract_notes(midi)
    groups = _group_onsets(notes)

    events = _voice_to_events(_build_voice(groups, "top"), velocity=100)
    if mode == "piano":
        events += _voice_to_events(_build_voice(groups, "bottom"), velocity=78)

    # note_off antes de note_on no mesmo tick evita cortar uma nota recém-iniciada.
    events.sort(key=lambda e: (e[0], 0 if e[1] == "off" else 1))

    out = mido.MidiFile(ticks_per_beat=_TPB)
    track = mido.MidiTrack()
    out.tracks.append(track)
    track.append(mido.MetaMessage("set_tempo", tempo=_TEMPO, time=0))
    track.append(mido.MetaMessage("track_name", name=f"{path.stem} ({mode})", time=0))
    track.append(mido.Message("program_change", program=0, time=0))  # Piano

    prev_tick = 0
    for tick, kind, note, vel in events:
        delta = max(0, tick - prev_tick)
        prev_tick = tick
        track.append(
            mido.Message(
                "note_on" if kind == "on" else "note_off",
                note=note, velocity=vel, time=delta,
            )
        )

    out_path = path.with_name(f"{path.stem}_{mode}.mid")
    out.save(str(out_path))
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Simplifica um MIDI para piano de jogo.")
    parser.add_argument("input", type=Path, help="Arquivo .mid de entrada")
    parser.add_argument(
        "--mode", choices=["melody", "piano"], default="piano",
        help="melody = só melodia; piano = melodia + baixo (padrão)",
    )
    args = parser.parse_args()
    out = simplify(args.input, args.mode)
    print(f"Gerado: {out}")


if __name__ == "__main__":
    main()
