"""Isola toda a simulação de teclado da aplicação.

Esta é a única classe que efetivamente "aperta teclas" no sistema operacional.
Suporta dois backends intercambiáveis atrás da mesma interface:

* ``keyboard``        — rápido e simples (padrão).
* ``pydirectinput``   — usa SendInput/DirectInput, mais confiável em alguns
                        jogos que ignoram eventos sintéticos comuns.

Mantém o conjunto de teclas atualmente pressionadas para poder liberá-las em
massa (``release_all``) ao pausar ou parar, evitando teclas "presas".
"""

from __future__ import annotations

import time
from typing import Optional, Set

from src.utils.logger import get_logger

logger = get_logger("keyboard")

try:  # Backend padrão.
    import keyboard as _keyboard_lib
except Exception as exc:  # pragma: no cover - depende do ambiente.
    _keyboard_lib = None
    logger.warning("Biblioteca 'keyboard' indisponível: %s", exc)


class KeyboardController:
    """Aciona teclas do teclado de forma isolada e segura."""

    def __init__(self, backend: str = "keyboard", tap_duration: float = 0.0) -> None:
        """Inicializa o controlador.

        Args:
            backend: ``"keyboard"`` ou ``"pydirectinput"``.
            tap_duration: Tempo (s) que uma tecla fica pressionada em ``tap``.
        """
        self._tap_duration = max(0.0, tap_duration)
        self._pressed: Set[str] = set()
        self._backend_name = backend
        self._lib = self._init_backend(backend)

    # ------------------------------------------------------------------ #
    # Inicialização do backend
    # ------------------------------------------------------------------ #
    def _init_backend(self, backend: str) -> Optional[object]:
        """Carrega o backend solicitado, com fallback para ``keyboard``."""
        if backend == "pydirectinput":
            try:
                import pydirectinput

                pydirectinput.PAUSE = 0.0  # Remove a pausa global padrão.
                pydirectinput.FAILSAFE = False
                logger.info("Backend de teclado: pydirectinput")
                return pydirectinput
            except Exception as exc:  # pragma: no cover
                logger.warning(
                    "pydirectinput indisponível (%s); usando 'keyboard'.", exc
                )

        if _keyboard_lib is not None:
            logger.info("Backend de teclado: keyboard")
        return _keyboard_lib

    @property
    def available(self) -> bool:
        """Indica se há um backend de teclado funcional."""
        return self._lib is not None

    @property
    def backend_name(self) -> str:
        """Nome do backend efetivamente em uso."""
        return self._backend_name

    # ------------------------------------------------------------------ #
    # Operações primitivas
    # ------------------------------------------------------------------ #
    def press(self, key: str) -> None:
        """Pressiona (e mantém) uma tecla."""
        if not key or self._lib is None:
            return
        try:
            if hasattr(self._lib, "keyDown"):  # pydirectinput
                self._lib.keyDown(key)
            else:  # keyboard
                self._lib.press(key)
            self._pressed.add(key)
        except Exception as exc:  # pragma: no cover
            logger.error("Falha ao pressionar %r: %s", key, exc)

    def release(self, key: str) -> None:
        """Libera uma tecla previamente pressionada."""
        if not key or self._lib is None:
            return
        try:
            if hasattr(self._lib, "keyUp"):  # pydirectinput
                self._lib.keyUp(key)
            else:  # keyboard
                self._lib.release(key)
        except Exception as exc:  # pragma: no cover
            logger.error("Falha ao liberar %r: %s", key, exc)
        finally:
            self._pressed.discard(key)

    def tap(self, key: str) -> None:
        """Pressiona e libera uma tecla rapidamente."""
        self.press(key)
        if self._tap_duration:
            time.sleep(self._tap_duration)
        self.release(key)

    def play_note(self, key: str, duration: float) -> None:
        """Pressiona uma tecla por ``duration`` segundos e a libera (bloqueante)."""
        self.press(key)
        if duration > 0:
            time.sleep(duration)
        self.release(key)

    def release_all(self) -> None:
        """Libera todas as teclas atualmente pressionadas."""
        for key in list(self._pressed):
            self.release(key)

    @property
    def tap_duration(self) -> float:
        """Duração do toque em ``tap``."""
        return self._tap_duration

    @tap_duration.setter
    def tap_duration(self, value: float) -> None:
        self._tap_duration = max(0.0, value)
