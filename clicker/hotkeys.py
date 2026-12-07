"""Atajos de teclado: parseo de combos tipo SHIFT+SPACE y evaluación de estado.

Módulo puro (no toca Windows): la consulta real del estado se inyecta como
`is_down(vk) -> bool`, así se puede testear sin teclado.
"""

from __future__ import annotations


class HotkeyError(ValueError):
    """Atajo inválido. El mensaje está pensado para mostrarse en la UI."""


# modificadores -> teclas físicas (izquierda y derecha)
MODIFIERS = {
    "SHIFT": ((0xA0, 0xA1),),
    "CTRL": ((0xA2, 0xA3),),
    "ALT": ((0xA4, 0xA5),),
    "WIN": ((0x5B, 0x5C),),
}

MODIFIER_ALIASES = {
    "SHIFT": "SHIFT",
    "CTRL": "CTRL",
    "CONTROL": "CTRL",
    "ALT": "ALT",
    "WIN": "WIN",
    "WINDOWS": "WIN",
    "SUPER": "WIN",
    "META": "WIN",
}

# teclas no modificadoras
PLAIN_KEYS = {
    "F1": 0x70, "F2": 0x71, "F3": 0x72, "F4": 0x73, "F5": 0x74, "F6": 0x75,
    "F7": 0x76, "F8": 0x77, "F9": 0x78, "F10": 0x79, "F11": 0x7A, "F12": 0x7B,
    "ESC": 0x1B, "PAUSE": 0x13, "SCROLLLOCK": 0x91, "INSERT": 0x24, "DELETE": 0x2E,
    "DEL": 0x2E, "HOME": 0x24, "END": 0x23, "PAGEUP": 0x21, "PAGEDOWN": 0x22,
    "SPACE": 0x20, "ENTER": 0x0D, "RETURN": 0x0D, "TAB": 0x09, "BACKSPACE": 0x08,
    "UP": 0x26, "DOWN": 0x28, "LEFT": 0x25, "RIGHT": 0x27,
}

KEY_ALIASES = {"RETURN": "ENTER", "DEL": "DELETE", "PAGE_UP": "PAGEUP",
               "PAGE_DOWN": "PAGEDOWN", "ESCAPE": "ESC", "SPACEBAR": "SPACE"}

# tabla completa: tecla -> códigos virtuales que la satisfacen
KEY_VKS: dict[str, tuple[int, ...]] = {
    **{name: vks[0] for name, vks in MODIFIERS.items()},
    **{name: (vk,) for name, vk in PLAIN_KEYS.items()},
}


def _canonical_key(token: str) -> str:
    key = token.strip().upper().replace(" ", "")
    key = MODIFIER_ALIASES.get(key, key)
    key = KEY_ALIASES.get(key, key)
    if key not in KEY_VKS:
        opciones = ", ".join(sorted(KEY_VKS))
        raise HotkeyError(f"Tecla desconocida: {token.strip()!r}. Opciones: {opciones}")
    return key


def parse_combo(spec: str) -> tuple[str, ...]:
    """'shift + space' -> ('SHIFT', 'SPACE'). Valida teclas y sentido del combo."""
    raw = str(spec).strip()
    if not raw:
        raise HotkeyError("El atajo está vacío.")
    parts = [p for p in raw.split("+")]
    if any(not p.strip() for p in parts):
        raise HotkeyError(f"Atajo mal formado: {spec!r}.")
    keys = [_canonical_key(p) for p in parts]
    if len(set(keys)) != len(keys):
        raise HotkeyError(f"Atajo con teclas repetidas: {spec!r}.")
    if all(k in MODIFIERS for k in keys):
        raise HotkeyError(f"Falta la tecla principal en {spec!r} (ej. SHIFT+SPACE).")
    return tuple(keys)


def parse_hotkeys(value: str) -> tuple[tuple[str, ...], ...]:
    """'SHIFT+SPACE,F7' -> (('SHIFT','SPACE'), ('F7',))."""
    raw = str(value).strip()
    if not raw:
        raise HotkeyError("El atajo está vacío.")
    items = [item for item in raw.split(",") if item.strip()]
    if not items:
        raise HotkeyError("El atajo está vacío.")
    return tuple(parse_combo(item) for item in items)


def normalize(spec: str) -> str:
    """Forma canónica para comparar: 'shift + space' -> 'SHIFT+SPACE'."""
    return "+".join(parse_combo(spec))


def combo_is_down(combo: tuple[str, ...], is_down) -> bool:
    """True si todas las teclas del combo están presionadas ahora mismo."""
    for key in combo:
        vks = KEY_VKS[key]
        if not any(is_down(vk) for vk in vks):
            return False
    return True
