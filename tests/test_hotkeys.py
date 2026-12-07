"""Tests del parser y evaluador de atajos (combos tipo SHIFT+SPACE)."""

import unittest

from clicker.hotkeys import (combo_is_down, normalize, parse_combo, parse_hotkeys,
                             HotkeyError)

VKS = {
    "LSHIFT": 0xA0, "RSHIFT": 0xA1, "LCTRL": 0xA2, "RCTRL": 0xA3,
    "LALT": 0xA4, "RALT": 0xA5, "SPACE": 0x20, "F6": 0x75, "F7": 0x76,
}


def down_presser(*keys):
    """Devuelve un is_down que simula que sólo esas teclas están presionadas."""
    pressed = {VKS[k] for k in keys}
    return lambda vk: vk in pressed


class TestNormalize(unittest.TestCase):
    def test_normaliza_mayusculas_y_espacios(self):
        self.assertEqual(normalize(" shift + space "), "SHIFT+SPACE")

    def test_tecla_simple(self):
        self.assertEqual(normalize("f6"), "F6")

    def test_alias_de_ctrl(self):
        self.assertEqual(normalize("control + space"), "CTRL+SPACE")


class TestParseCombo(unittest.TestCase):
    def test_combo_de_dos(self):
        self.assertEqual(parse_combo("SHIFT+SPACE"), ("SHIFT", "SPACE"))

    def test_tecla_sola(self):
        self.assertEqual(parse_combo("F7"), ("F7",))

    def test_rechaza_vacio(self):
        with self.assertRaises(HotkeyError):
            parse_combo("")

    def test_rechaza_tecla_desconocida(self):
        with self.assertRaises(HotkeyError):
            parse_combo("F13")

    def test_rechaza_combo_repetido(self):
        with self.assertRaises(HotkeyError):
            parse_combo("SHIFT+SHIFT")

    def test_rechaza_combo_sin_tecla_principal(self):
        with self.assertRaises(HotkeyError):
            parse_combo("SHIFT")
            parse_combo("CTRL+ALT")


class TestParseHotkeys(unittest.TestCase):
    def test_lista_de_alternativas(self):
        self.assertEqual(parse_hotkeys("SHIFT+SPACE,F7"),
                         (("SHIFT", "SPACE"), ("F7",)))

    def test_una_sola(self):
        self.assertEqual(parse_hotkeys("F6"), (("F6",),))

    def test_rechaza_lista_vacia(self):
        with self.assertRaises(HotkeyError):
            parse_hotkeys(" , ")


class TestComboIsDown(unittest.TestCase):
    def test_shift_mas_espacio_detecta_el_combo(self):
        self.assertTrue(combo_is_down(("SHIFT", "SPACE"), down_presser("LSHIFT", "SPACE")))

    def test_shift_derecho_tambien_cuenta(self):
        self.assertTrue(combo_is_down(("SHIFT", "SPACE"), down_presser("RSHIFT", "SPACE")))

    def test_espacio_solo_no_es_el_combo(self):
        self.assertFalse(combo_is_down(("SHIFT", "SPACE"), down_presser("SPACE")))

    def test_shift_solo_no_es_el_combo(self):
        self.assertFalse(combo_is_down(("SHIFT", "SPACE"), down_presser("LSHIFT")))

    def test_tecla_simple(self):
        self.assertTrue(combo_is_down(("F7",), down_presser("F7")))
        self.assertFalse(combo_is_down(("F7",), down_presser("F6")))

    def test_ctrl_izquierdo_o_derecho(self):
        for k in ("LCTRL", "RCTRL"):
            self.assertTrue(combo_is_down(("CTRL", "SPACE"), down_presser(k, "SPACE")))

    def test_tres_teclas(self):
        combo = ("CTRL", "SHIFT", "SPACE")
        self.assertTrue(combo_is_down(combo, down_presser("LCTRL", "RSHIFT", "SPACE")))
        self.assertFalse(combo_is_down(combo, down_presser("LCTRL", "SPACE")))


if __name__ == "__main__":
    unittest.main()
