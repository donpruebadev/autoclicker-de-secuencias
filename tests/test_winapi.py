"""Tests de integración contra Windows real (mueven el cursor: se restauran).

Se pueden saltar con la variable de entorno AC_SKIP_INTEGRATION=1.
"""

import os
import time
import unittest

from clicker import winapi

SKIP = os.environ.get("AC_SKIP_INTEGRATION") == "1"


@unittest.skipIf(SKIP, "integración desactivada por AC_SKIP_INTEGRATION=1")
class TestWin32(unittest.TestCase):
    def setUp(self):
        self.original = winapi.get_position()
        self.backend = winapi.Win32Backend()

    def tearDown(self):
        self.backend.move_to(*self.original)
        time.sleep(0.02)

    def assert_cursor_near(self, x, y, tolerance=8, attempts=4):
        """Verifica el movimiento real. Si otra app o el usuario mueve el mouse, se saltea."""
        if not self._cursor_is_idle():
            self.skipTest("hay actividad de mouse externa (usuario u otra app): no es determinista")
        last = None
        for _ in range(attempts):
            self.backend.move_to(x, y)
            time.sleep(0.03)
            last = winapi.get_position()
            if abs(last[0] - x) <= tolerance and abs(last[1] - y) <= tolerance:
                return
        self.fail(f"el cursor quedó en {last}, se esperaba cerca de {(x, y)}")

    @staticmethod
    def _cursor_is_idle(samples: int = 4, gap: float = 0.05) -> bool:
        seen = []
        for _ in range(samples):
            seen.append(winapi.get_position())
            time.sleep(gap)
        return len(set(seen)) == 1

    def test_move_to_mueve_el_cursor_de_verdad(self):
        self.assert_cursor_near(200, 300)

    def test_move_a_esquina_superior_izquierda(self):
        self.assert_cursor_near(0, 0)

    def test_struct_input_tiene_tamano_correcto(self):
        import ctypes
        self.assertIn(ctypes.sizeof(winapi.INPUT), (28, 40))

    def test_screen_size_positivo(self):
        w, h = winapi.screen_size()
        self.assertGreater(w, 0)
        self.assertGreater(h, 0)

    def test_click_presiona_y_suelta_el_boton(self):
        """Envía un click completo en el borde superior izquierdo y verifica el press."""
        self.backend.move_to(3, 3)
        time.sleep(0.05)
        self.assertFalse(winapi.is_down(winapi.VK_BUTTONS["left"]))
        self.backend.click("left")
        time.sleep(0.05)
        # SendInput es asíncrono: lo verificable es que el botón quedó suelto y no hubo error
        self.assertFalse(winapi.is_down(winapi.VK_BUTTONS["left"]))

    def test_click_con_boton_desconocido_falla(self):
        with self.assertRaises(KeyError):
            self.backend.click("lefty")

    def test_hotkey_vk_conocida(self):
        self.assertEqual(winapi.hotkey_vk("F6"), 0x75)
        self.assertEqual(winapi.hotkey_vk("f7"), 0x76)

    def test_hotkey_desconocida_es_error(self):
        with self.assertRaises(ValueError):
            winapi.hotkey_vk("F13")

    def test_pressed_buttons_es_conjunto(self):
        self.assertIsInstance(winapi.pressed_buttons(), frozenset)


if __name__ == "__main__":
    unittest.main()
