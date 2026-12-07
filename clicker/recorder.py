"""Grabador de secuencias: convierte muestras de mouse en eventos con timing."""

from __future__ import annotations

import time

CLICK_BUTTONS = ("left", "right", "middle")


class Recorder:
    """Recibe muestras (x, y, botones_presionados) y arma la lista de eventos.

    Eventos: {"t": ms desde el inicio, "a": "move"|"click", "x", "y"[, "button"]}.
    """

    def __init__(self, clock=time.monotonic, move_min_gap_ms: int = 0):
        self._clock = clock
        self._move_min_gap_ms = int(move_min_gap_ms)
        self._active = False
        self._t0 = 0.0
        self._t_end = 0.0
        self.events: list[dict] = []
        self._last_move_pos: tuple[int, int] | None = None
        self._last_move_t = 0.0
        self._buttons: frozenset = frozenset()

    # ---- estado -----------------------------------------------------
    @property
    def active(self) -> bool:
        return self._active

    @property
    def duration_ms(self) -> float:
        return max(0.0, self._t_end - self._t0)

    def start(self) -> None:
        self._active = True
        self._t0 = self._clock() * 1000.0
        self._t_end = self._t0
        self.events = []
        self._last_move_pos = None
        # el primer move siempre se registra, aunque el filtro de espaciado esté alto
        self._last_move_t = self._t0 - max(1, self._move_min_gap_ms)
        self._buttons = frozenset()

    def feed(self, x: int, y: int, buttons) -> None:
        if not self._active:
            raise RuntimeError("El grabador no está activo.")
        now = self._clock() * 1000.0
        self._t_end = now
        pos = (int(x), int(y))
        rel = round(now - self._t0, 2)

        if pos != self._last_move_pos:
            if now - self._last_move_t >= self._move_min_gap_ms:
                self.events.append({"t": rel, "a": "move", "x": pos[0], "y": pos[1]})
                self._last_move_pos = pos
                self._last_move_t = now

        pressed = frozenset(b for b in buttons if b in CLICK_BUTTONS)
        for button in sorted(pressed - self._buttons):
            self.events.append({"t": rel, "a": "click", "x": pos[0], "y": pos[1],
                                "button": button})
        self._buttons = pressed

    def stop(self) -> list[dict]:
        if self._active:
            self._t_end = self._clock() * 1000.0
        self._active = False
        return list(self.events)
