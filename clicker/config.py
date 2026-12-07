"""Configuración del autoclicker: validación, parseo y persistencia JSON."""

from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass, field

from .hotkeys import HotkeyError, parse_hotkeys

MODES = ("interval", "sequence")
BUTTONS = ("left", "right", "middle")
EVENT_KINDS = ("move", "click")

# SHIFT+SPACE como atajo principal de abortar; F7 queda como respaldo.
DEFAULT_HOTKEY_TOGGLE = "F6"
DEFAULT_HOTKEY_ABORT = "SHIFT+SPACE,F7"
LEGACY_HOTKEY_ABORT = "F7"  # valor de configs viejas, se migra solo

_POINT_RE = re.compile(r"^\s*(-?\d+)\s*,\s*(-?\d+)\s*$")

DEFAULT_FILE = "autoclicker.json"


class ConfigError(ValueError):
    """Configuración inválida. El mensaje está pensado para mostrarse en la UI."""


@dataclass
class AppConfig:
    """Todo el estado configurable de la app, serializable a JSON."""

    mode: str = "interval"                  # interval | sequence
    x: int = 0
    y: int = 0
    button: str = "left"                    # left | right | middle
    move_to_point: bool = True
    interval_fixed_ms: int = 100
    interval_random: bool = False
    interval_min_ms: int = 80
    interval_max_ms: int = 180
    repetitions: int = 0                    # 0 = infinito
    sequence: list = field(default_factory=list)
    speed: float = 1.0
    hotkey_toggle: str = DEFAULT_HOTKEY_TOGGLE
    hotkey_abort: str = DEFAULT_HOTKEY_ABORT

    # ---- validación -------------------------------------------------
    def validate(self) -> None:
        if self.mode not in MODES:
            raise ConfigError(f"Modo desconocido: {self.mode!r}. Usá {' o '.join(MODES)}.")
        if self.button not in BUTTONS:
            raise ConfigError(f"Botón desconocido: {self.button!r}. Usá left, right o middle.")

        _positive_int(self.interval_fixed_ms, "El intervalo fijo", 1)
        if self.interval_random:
            _positive_int(self.interval_min_ms, "El mínimo aleatorio", 1)
            _positive_int(self.interval_max_ms, "El máximo aleatorio", 1)
            if self.interval_min_ms > self.interval_max_ms:
                raise ConfigError("El mínimo aleatorio no puede ser mayor que el máximo.")
        if int(self.repetitions) < 0:
            raise ConfigError("Las repeticiones no pueden ser negativas (0 = infinito).")
        if float(self.speed) <= 0:
            raise ConfigError("La velocidad debe ser mayor que cero.")
        try:
            toggle_specs = parse_hotkeys(self.hotkey_toggle)
            abort_specs = parse_hotkeys(self.hotkey_abort)
        except HotkeyError as exc:
            raise ConfigError(f"Atajo inválido: {exc}") from None
        if set(toggle_specs) & set(abort_specs):
            raise ConfigError("El atajo de arrancar/parar y el de abortar no pueden coincidir.")
        self._validate_sequence()

    def _validate_sequence(self) -> None:
        if not isinstance(self.sequence, (list, tuple)):
            raise ConfigError("La secuencia debe ser una lista de eventos.")
        for i, ev in enumerate(self.sequence):
            if not isinstance(ev, dict):
                raise ConfigError(f"Evento {i + 1}: formato inválido.")
            kind = ev.get("a")
            if kind not in EVENT_KINDS:
                raise ConfigError(f"Evento {i + 1}: acción desconocida {kind!r}.")
            try:
                float(ev.get("t", 0))
                int(ev.get("x", 0))
                int(ev.get("y", 0))
            except (TypeError, ValueError):
                raise ConfigError(f"Evento {i + 1}: tiempo o coordenadas inválidas.") from None
            if float(ev.get("t", 0)) < 0:
                raise ConfigError(f"Evento {i + 1}: el tiempo no puede ser negativo.")
            if kind == "click" and ev.get("button") not in BUTTONS:
                raise ConfigError(f"Evento {i + 1}: botón inválido {ev.get('button')!r}.")

    # ---- punto ------------------------------------------------------
    @staticmethod
    def parse_point(text: str) -> tuple[int, int]:
        """Convierte '120, 340' en (120, 340)."""
        m = _POINT_RE.match(str(text))
        if not m:
            raise ConfigError("Escribí el punto como X,Y (por ejemplo 120,340).")
        return int(m.group(1)), int(m.group(2))

    def set_point(self, text: str) -> None:
        self.x, self.y = self.parse_point(text)

    # ---- serialización ---------------------------------------------
    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "AppConfig":
        cfg = cls()
        if not isinstance(data, dict):
            return cfg
        valid = {f.name for f in cls.__dataclass_fields__.values()}
        for key, value in data.items():
            if key in valid:
                setattr(cfg, key, value)
        if isinstance(cfg.sequence, tuple):
            cfg.sequence = list(cfg.sequence)
        return cfg

    def save(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(self.to_dict(), fh, indent=2, ensure_ascii=False)

    @classmethod
    def load(cls, path: str) -> "AppConfig":
        """Carga tolerante: si el archivo falta o está roto, devuelve los defaults."""
        try:
            with open(path, "r", encoding="utf-8") as fh:
                cfg = cls.from_dict(json.load(fh))
        except (OSError, ValueError):
            return cls()
        # migración: configs viejas abortaban sólo con F7
        if str(cfg.hotkey_abort).strip().upper() == LEGACY_HOTKEY_ABORT:
            cfg.hotkey_abort = DEFAULT_HOTKEY_ABORT
        return cfg


def _positive_int(value, label: str, minimum: int) -> None:
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ConfigError(f"{label} debe ser un número entero.") from None
    if number < minimum:
        raise ConfigError(f"{label} debe ser {minimum} o más (recibí {number}).")


def default_config_path() -> str:
    """El JSON vive al lado del código, así la app es portable en una carpeta."""
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        DEFAULT_FILE)
