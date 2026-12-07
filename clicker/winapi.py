"""Backend Windows con ctypes: envío de clicks (SendInput) y lectura del mouse.

Sin dependencias externas: sólo user32 vía ctypes.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt

from .hotkeys import KEY_VKS, HotkeyError, combo_is_down, parse_combo

USER32 = ctypes.WinDLL("user32", use_last_error=True)

INPUT_MOUSE = 0
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_ABSOLUTE = 0x8000
MOUSEEVENTF_VIRTUALDESK = 0x4000

MOUSE_FLAGS = {
    "left": (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
    "right": (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP),
    "middle": (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP),
}

VK_BUTTONS = {"left": 0x01, "right": 0x02, "middle": 0x04}  # VK_LBUTTON/RBUTTON/MBUTTON

# tabla de teclas reutilizada del parser de combos
VK_HOTKEYS = {name: vks[0] for name, vks in KEY_VKS.items()}

SM_CXSCREEN, SM_CYSCREEN = 0, 1
SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN = 76, 77
SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN = 78, 79

_ULONG_PTR = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wt.LONG),
                ("dy", wt.LONG),
                ("mouseData", wt.DWORD),
                ("dwFlags", wt.DWORD),
                ("time", wt.DWORD),
                ("dwExtraInfo", _ULONG_PTR)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("u", _INPUTUNION)]


if ctypes.sizeof(INPUT) not in (28, 40):  # 32 / 64 bits
    raise ImportError(f"INPUT con tamaño inesperado: {ctypes.sizeof(INPUT)} bytes")


def enable_dpi_awareness() -> bool:
    """Sin esto Windows escala coordenadas y los clicks caen corridos."""
    try:
        ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)  # PROCESS_PER_MONITOR_DPI_AWARE
        return True
    except Exception:
        try:
            USER32.SetProcessDPIAware()
            return True
        except Exception:
            return False


def screen_size() -> tuple[int, int]:
    return (USER32.GetSystemMetrics(SM_CXSCREEN), USER32.GetSystemMetrics(SM_CYSCREEN))


def get_position() -> tuple[int, int]:
    point = wt.POINT()
    if not USER32.GetCursorPos(ctypes.byref(point)):
        raise OSError("GetCursorPos falló")
    return point.x, point.y


def _send(inputs: list[INPUT]) -> None:
    array = (INPUT * len(inputs))(*inputs)
    sent = USER32.SendInput(len(inputs), array, ctypes.sizeof(INPUT))
    if sent != len(inputs):
        err = ctypes.get_last_error()
        raise OSError(f"SendInput envió {sent}/{len(inputs)} eventos (error {err})")


def _absolute_xy(x: int, y: int) -> tuple[int, int]:
    """Convierte coordenadas de pantalla al espacio normalizado 0..65535 de SendInput."""
    width, height = screen_size()
    nx = int(round(x * 65535 / max(1, width - 1)))
    ny = int(round(y * 65535 / max(1, height - 1)))
    return nx, ny


def is_down(vk: int) -> bool:
    return bool(USER32.GetAsyncKeyState(vk) & 0x8000)


def hotkey_vk(name: str) -> int:
    """Código virtual de una tecla simple ('F6' -> 0x75)."""
    keys = parse_combo(str(name))
    if len(keys) != 1:
        raise HotkeyError(f"Se esperaba una sola tecla, recibí {name!r}.")
    return KEY_VKS[keys[0]][0]


def combo_down(spec: str) -> bool:
    """True si el combo (ej. 'SHIFT+SPACE') está presionado ahora mismo."""
    return combo_is_down(parse_combo(spec), is_down)


class Win32Backend:
    """Implementa el protocolo del motor: move_to(x, y) y click(button)."""

    def move_to(self, x: int, y: int) -> None:
        nx, ny = _absolute_xy(int(x), int(y))
        _send([INPUT(type=INPUT_MOUSE,
                     u=_INPUTUNION(mi=MOUSEINPUT(nx, ny, 0,
                                                 MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE,
                                                 0, 0)))])

    def click(self, button: str = "left") -> None:
        down, up = MOUSE_FLAGS[button]
        _send([INPUT(type=INPUT_MOUSE, u=_INPUTUNION(mi=MOUSEINPUT(0, 0, 0, down, 0, 0))),
               INPUT(type=INPUT_MOUSE, u=_INPUTUNION(mi=MOUSEINPUT(0, 0, 0, up, 0, 0)))])


def pressed_buttons() -> frozenset:
    """Botones del mouse presionados ahora mismo (para el grabador)."""
    return frozenset(name for name, vk in VK_BUTTONS.items() if is_down(vk))
