"""Motor de ejecución: hace clicks por intervalo o reproduce una secuencia.

No conoce Windows: recibe un backend con move_to(x, y) y click(button), un reloj
y una función de sleep. Eso permite testearlo sin tocar el mouse.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Callable, Protocol

from .config import AppConfig
from .planner import iterations, next_delay_ms

STEP_S = 0.010  # granularidad de cancelación (segundos)


class Backend(Protocol):
    def move_to(self, x: int, y: int) -> None: ...
    def click(self, button: str) -> None: ...


@dataclass
class RunResult:
    clicks: int = 0
    actions: int = 0
    aborted: bool = False
    error: str = ""


class Engine:
    def __init__(self, backend: Backend, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep, rng: random.Random | None = None,
                 on_action: Callable[[dict], None] | None = None):
        self.backend = backend
        self._clock = clock
        self._sleep = sleep
        self._rng = rng if rng is not None else random.Random()
        self._on_action = on_action

    def _notify(self, kind: str, result: RunResult) -> None:
        """Informa el progreso parcial (la UI lo muestra en vivo)."""
        if self._on_action is None:
            return
        try:
            self._on_action({"kind": kind, "clicks": result.clicks, "actions": result.actions})
        except Exception:
            pass

    # ---- helpers ----------------------------------------------------
    def _wait_until(self, deadline: float, stop) -> bool:
        """Duerme hasta deadline en pasos cortos para poder abortar. False si abortó."""
        while True:
            if stop.is_set():
                return False
            remaining = deadline - self._clock()
            if remaining <= 0:
                return True
            self._sleep(min(remaining, STEP_S))

    # ---- modos ------------------------------------------------------
    def run_interval(self, cfg: AppConfig, stop) -> RunResult:
        result = RunResult()
        limit = iterations(cfg)
        if limit == 0:
            return result
        while True:
            if stop.is_set():
                result.aborted = True
                return result
            if limit is not None and result.clicks >= limit:
                return result

            try:
                if cfg.move_to_point:
                    self.backend.move_to(int(cfg.x), int(cfg.y))
                self.backend.click(cfg.button)
            except Exception as exc:  # el backend puede fallar; la UI informa
                result.error = str(exc)
                return result
            result.clicks += 1
            result.actions += 1
            self._notify("click", result)

            if limit is not None and result.clicks >= limit:
                return result

            delay = next_delay_ms(cfg, self._rng) / 1000.0
            if not self._wait_until(self._clock() + delay, stop):
                result.aborted = True
                return result

    def run_sequence(self, cfg: AppConfig, stop) -> RunResult:
        result = RunResult()
        events = sorted((dict(e) for e in cfg.sequence), key=lambda e: float(e.get("t", 0)))
        if not events:
            return result
        limit = iterations(cfg)
        speed = float(cfg.speed)
        if limit == 0:
            return result

        loops = 0
        while not stop.is_set():
            if limit is not None and loops >= limit:
                return result
            base = self._clock()
            for ev in events:
                if stop.is_set():
                    result.aborted = True
                    return result
                target = base + (float(ev.get("t", 0)) / 1000.0) / speed
                if not self._wait_until(target, stop):
                    result.aborted = True
                    return result
                try:
                    if ev.get("a") == "move":
                        self.backend.move_to(int(ev.get("x", 0)), int(ev.get("y", 0)))
                    else:
                        self.backend.click(ev.get("button", "left"))
                except Exception as exc:
                    result.error = str(exc)
                    return result
                result.actions += 1
                if ev.get("a") == "click":
                    result.clicks += 1
                self._notify(str(ev.get("a")), result)
            loops += 1
        result.aborted = True
        return result

    def run(self, cfg: AppConfig, stop) -> RunResult:
        if cfg.mode == "sequence":
            return self.run_sequence(cfg, stop)
        return self.run_interval(cfg, stop)
