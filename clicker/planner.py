"""Cálculo de pausas y de cantidad de iteraciones. Sin efectos sobre el sistema."""

from __future__ import annotations

import random

from .config import AppConfig


def next_delay_ms(cfg: AppConfig, rng: random.Random | None = None) -> int:
    """Pausa en milisegundos antes del próximo click (o del próximo ciclo)."""
    if cfg.interval_random:
        generator = rng if rng is not None else random
        return int(generator.randint(int(cfg.interval_min_ms), int(cfg.interval_max_ms)))
    return int(cfg.interval_fixed_ms)


def iterations(cfg: AppConfig) -> int | None:
    """Cantidad de ciclos a ejecutar. None = infinito hasta que se detenga."""
    reps = int(cfg.repetitions)
    return None if reps == 0 else reps
