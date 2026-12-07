"""Test de humo de la UI: construye la ventana real y ejercita el flujo."""

import os
import tempfile
import time
import tkinter as tk
import unittest

from clicker.config import ConfigError
from clicker.ui import AutoClickerApp


class FakeBackend:
    def __init__(self):
        self.actions = []

    def move_to(self, x, y):
        self.actions.append(("move", x, y))

    def click(self, button):
        self.actions.append(("click", button))

    def clicks(self):
        return [a for a in self.actions if a[0] == "click"]


class TestUiSmoke(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:  # sin escritorio disponible
            self.skipTest(f"sin entorno gráfico: {exc}")
        self.root.withdraw()
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg_path = os.path.join(self.tmp.name, "cfg.json")
        self.backend = FakeBackend()
        self.app = AutoClickerApp(self.root, backend=self.backend,
                                  config_path=self.cfg_path, autostart_hotkeys=False)

    def tearDown(self):
        try:
            self.app.on_close()
        except tk.TclError:
            pass
        try:
            self.tmp.cleanup()
        except Exception:
            pass

    def pump(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.root.update()
            time.sleep(0.01)

    def test_arranca_detenido(self):
        self.assertEqual(self.app.var_status.get(), "Detenido")
        self.assertEqual(self.app.var_counter.get(), "Clicks: 0")
        self.assertIn("Secuencia", self.app.var_seq.get())

    def test_config_desde_widgets(self):
        self.app.var_x.set("15")
        self.app.var_y.set("25")
        self.app.var_button.set("right")
        self.app.var_reps.set("7")
        cfg = self.app._collect_config()
        self.assertEqual((cfg.x, cfg.y, cfg.button, cfg.repetitions), (15, 25, "right", 7))

    def test_config_invalida_se_reporta(self):
        self.app.var_x.set("nada")
        with self.assertRaises(ConfigError):
            self.app._collect_config()

    def test_iniciar_y_terminar_2_clicks(self):
        self.app.var_reps.set("2")
        self.app.var_fixed.set("1")
        self.app.var_x.set("11")
        self.app.var_y.set("22")
        self.app.start()
        self.pump(2.0)
        self.assertEqual(len(self.backend.clicks()), 2)
        self.assertEqual(self.app.var_counter.get(), "Clicks: 2")
        self.assertIn("Terminado", self.app.var_status.get())

    def test_detener_corta_infinito(self):
        self.app.var_reps.set("0")
        self.app.var_fixed.set("5")
        self.app.start()
        self.pump(0.2)
        self.app.stop()
        self.assertIn("Detenido", self.app.var_status.get())
        self.assertFalse(self.app.worker.running)

    def test_modo_secuencia_sin_grabacion_avisa(self):
        self.app.var_mode.set("sequence")
        self.app.cfg.sequence = []
        self.app.start()
        self.assertIn("secuencia", self.app.var_status.get().lower())

    def test_apply_point_actualiza_campos(self):
        self.app._apply_point((321, 654))
        self.assertEqual(self.app.var_x.get(), "321")
        self.assertEqual(self.app.var_y.get(), "654")
        self.assertIn("Punto marcado", self.app.var_status.get())

    def test_contador_en_vivo_mientras_corre(self):
        """Regresión: la UI mostraba 'Clicks: 0' todo el tiempo que corría."""
        self.app.var_reps.set("0")
        self.app.var_fixed.set("5")
        self.app.start()
        self.pump(0.4)
        self.assertTrue(self.app.worker.running)
        self.assertNotEqual(self.app.var_counter.get(), "Clicks: 0")
        self.app.stop()
        self.assertIn("Detenido", self.app.var_status.get())

    def test_on_close_guarda_config(self):
        self.app.var_x.set("77")
        self.app.on_close()
        with open(self.cfg_path, "r", encoding="utf-8") as fh:
            content = fh.read()
        self.assertIn('"x": 77', content)


if __name__ == "__main__":
    unittest.main()
