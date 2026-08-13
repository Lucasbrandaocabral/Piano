"""Gera o ícone do executável (``assets/icons/app.ico``) usando só a stdlib.

O desenho é um mini-teclado de piano sobre um fundo escuro arredondado, na
mesma paleta da interface. O arquivo resultante é versionado no repositório —
rode este script apenas se quiser mudar a arte:

    python tools/make_icon.py
"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "assets" / "icons" / "app.ico"

SIZES = (16, 24, 32, 48, 64, 128, 256)

BACKGROUND = (24, 24, 28)
WHITE_KEY = (245, 246, 250)
BLACK_KEY = (18, 18, 22)
ACCENT = (58, 122, 254)

RGBA = Tuple[int, int, int, int]


def _blank(size: int) -> List[List[RGBA]]:
    """Cria uma matriz de pixels totalmente transparente."""
    return [[(0, 0, 0, 0) for _ in range(size)] for _ in range(size)]


def _fill_rect(
    px: List[List[RGBA]], x0: float, y0: float, x1: float, y1: float, color: RGBA
) -> None:
    """Pinta um retângulo (coordenadas em pixels, extremos arredondados)."""
    size = len(px)
    for y in range(max(0, round(y0)), min(size, round(y1))):
        for x in range(max(0, round(x0)), min(size, round(x1))):
            px[y][x] = color


def _fill_rounded(
    px: List[List[RGBA]], radius: float, color: RGBA, inset: float = 0.0
) -> None:
    """Pinta um quadrado de cantos arredondados ocupando toda a imagem."""
    size = len(px)
    lo, hi = inset, size - inset
    for y in range(size):
        for x in range(size):
            cx = min(max(x + 0.5, lo + radius), hi - radius)
            cy = min(max(y + 0.5, lo + radius), hi - radius)
            if (x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2 <= radius**2:
                px[y][x] = color


def _draw(size: int) -> List[List[RGBA]]:
    """Desenha o ícone completo numa resolução específica."""
    px = _blank(size)
    _fill_rounded(px, radius=size * 0.22, color=(*BACKGROUND, 255))

    # Área do teclado, centralizada e com respiro nas bordas.
    pad_x = size * 0.16
    top = size * 0.30
    bottom = size * 0.74
    width = size - 2 * pad_x
    white_count = 7
    key_w = width / white_count

    for i in range(white_count):
        x0 = pad_x + i * key_w
        _fill_rect(px, x0, top, x0 + key_w - max(1.0, size * 0.012), bottom,
                   (*WHITE_KEY, 255))

    # Teclas pretas nas posições clássicas (entre C-D, D-E, F-G, G-A, A-B).
    black_w = key_w * 0.58
    black_h = (bottom - top) * 0.62
    for i in (1, 2, 4, 5, 6):
        cx = pad_x + i * key_w
        _fill_rect(px, cx - black_w / 2, top, cx + black_w / 2, top + black_h,
                   (*BLACK_KEY, 255))

    # Faixa de destaque embaixo, lembrando a barra de progresso do app.
    bar_top = bottom + size * 0.07
    _fill_rect(px, pad_x, bar_top, size - pad_x, bar_top + max(1.0, size * 0.06),
               (*ACCENT, 255))
    return px


def _png(px: List[List[RGBA]]) -> bytes:
    """Codifica a matriz de pixels como PNG RGBA sem perdas."""
    size = len(px)
    raw = bytearray()
    for row in px:
        raw.append(0)  # filtro "None" para cada linha
        for r, g, b, a in row:
            raw += bytes((r, g, b, a))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )


def build_ico(path: Path = OUTPUT) -> Path:
    """Gera o arquivo ``.ico`` com todas as resoluções."""
    images = [_png(_draw(size)) for size in SIZES]

    header = struct.pack("<HHH", 0, 1, len(images))
    offset = len(header) + 16 * len(images)
    entries = bytearray()
    for size, data in zip(SIZES, images):
        entries += struct.pack(
            "<BBBBHHII",
            0 if size >= 256 else size,  # 0 significa 256
            0 if size >= 256 else size,
            0,  # paleta
            0,  # reservado
            1,  # planos
            32,  # bits por pixel
            len(data),
            offset,
        )
        offset += len(data)

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes(header) + bytes(entries) + b"".join(images))
    return path


if __name__ == "__main__":
    print(f"Ícone gerado em {build_ico()}")
