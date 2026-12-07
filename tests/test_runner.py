"""Tests de la capa de hilos: worker del motor, grabador y atajos."""

import threading
import time
import unittest

from clicker.config import AppConfig, ConfigError
from clicker.runner import ClickWorker, HotkeyRouter, HotkeyThread, RecorderWorker


class FakeBackend:
    def __init__(self):
        self.lock = threading.Lock()
        self.actions = []

    def move_to(self, x, y):
        with self.lock:
            self.actions.append(("move", x, y))

    def click(self, button):
        with self.lock:
            self.actions.append(("click", button))

    def clicks(self):
        with self.lock:
            return [a for a in self.actions if a[0] == "click"]


class TestClickWorker(unittest.TestCase):
    def setUp(self):
        self.backend = FakeBackend()
        self.worker = ClickWorker(self.backend)

    def tearDown(self):
        self.worker.stop()

    def test_ejecuta_reps_y_termina(self):
        self.worker.start(AppConfig(repetitions=5, interval_fixed_ms=1))
        result = self.worker.wait(3.0)
        self.assertEqual(len(self.backend.clicks()), 5)
        self.assertEqual(result.clicks, 5)
        self.assertFalse(self.worker.running)

    def test_stop_corta_la_corrida(self):
        self.worker.start(AppConfig(repetitions=0, interval_fixed_ms=5))
        time.sleep(0.05)
        self.assertTrue(self.worker.running)
        result = self.worker.stop()
        self.assertTrue(result.aborted)
        count = len(self.backend.clicks())
        time.sleep(0.05)
        self.assertEqual(len(self.backend.clicks()), count, "siguió clickeando tras stop")

    def test_progreso_en_vivo_mientras_corre(self):
        """La UI necesita el conteo parcial: el resultado final llega recién al terminar."""
        self.worker.start(AppConfig(repetitions=0, interval_fixed_ms=5))
        time.sleep(0.25)
        parcial = self.worker.progress
        self.assertTrue(self.worker.running)
        self.worker.stop()
        self.assertGreater(parcial.clicks, 2)
        self.assertGreaterEqual(self.worker.result.clicks, parcial.clicks)

    def test_config_invalida_levanta_error(self):
        with self.assertRaises(ConfigError):
            self.worker.start(AppConfig(interval_fixed_ms=0))

    def test_no_permite_dos_corridas(self):
        self.worker.start(AppConfig(repetitions=0, interval_fixed_ms=20))
        with self.assertRaises(RuntimeError):
            self.worker.start(AppConfig(repetitions=1))
        self.worker.stop()

    def test_modo_secuencia(self):
        seq = [{"t": 0, "a": "click", "x": 1, "y": 1, "button": "left"},
               {"t": 10, "a": "click", "x": 1, "y": 1, "button": "left"}]
        self.worker.start(AppConfig(mode="sequence", sequence=seq, repetitions=2))
        result = self.worker.wait(3.0)
        self.assertEqual(result.clicks, 4)
        self.assertEqual(result.aborted, False)


class TestHotkeyRouter(unittest.TestCase):
    def test_dispara_al_presionar(self):
        router = HotkeyRouter("F6", "F7")
        self.assertEqual(router.poll({"F6"}), ["toggle"])
        self.assertEqual(router.poll({"F6"}), [])       # mantenida: no repite
        self.assertEqual(router.poll(set()), [])
        self.assertEqual(router.poll({"F6"}), ["toggle"])  # nueva pulsación

    def test_abort_tiene_prioridad(self):
        router = HotkeyRouter("F6", "F7")
        self.assertEqual(router.poll({"F6", "F7"}), ["abort"])

    def test_teclas_insensibles_al_case(self):
        router = HotkeyRouter("f6", "f7")
        self.assertEqual(router.poll({"f6"}), ["toggle"])

    def test_teclas_configurables(self):
        router = HotkeyRouter("F9", "ESC")
        self.assertEqual(router.poll({"F9"}), ["toggle"])
        self.assertEqual(router.poll({"ESC"}), ["abort"])
        self.assertEqual(router.poll({"F6"}), [])

    def test_abort_con_combo_shift_espacio(self):
        router = HotkeyRouter("F6", "SHIFT+SPACE")
        self.assertEqual(router.poll({"SHIFT+SPACE"}), ["abort"])

    def test_combo_mantenido_no_repite(self):
        router = HotkeyRouter("F6", "SHIFT+SPACE")
        self.assertEqual(router.poll({"SHIFT+SPACE"}), ["abort"])
        self.assertEqual(router.poll({"SHIFT+SPACE"}), [])
        self.assertEqual(router.poll(set()), [])
        self.assertEqual(router.poll({"SHIFT+SPACE"}), ["abort"])

    def test_abort_acepta_alternativas(self):
        router = HotkeyRouter("F6", "SHIFT+SPACE,F7")
        self.assertEqual(router.poll({"SHIFT+SPACE"}), ["abort"])
        self.assertEqual(router.poll(set()), [])
        self.assertEqual(router.poll({"F7"}), ["abort"])

    def test_espacio_solo_no_aborta(self):
        router = HotkeyRouter("F6", "SHIFT+SPACE")
        self.assertEqual(router.poll({"SPACE"}), [])

    def test_normaliza_minusculas_y_espacios(self):
        router = HotkeyRouter("F6", "shift + space")
        self.assertEqual(router.poll({" shift + space "}), ["abort"])


class TestHotkeyThread(unittest.TestCase):
    def test_entrega_acciones_al_callback(self):
        pressed = set()
        got = []
        router = HotkeyRouter("F6", "F7")
        thread = HotkeyThread(router, lambda: set(pressed), got.append, poll_s=0.01)
        thread.start()
        try:
            pressed.add("F6")
            time.sleep(0.08)
            pressed.clear()
            time.sleep(0.05)
            pressed.add("F7")
            time.sleep(0.08)
        finally:
            thread.stop()
        self.assertEqual(got, ["toggle", "abort"])

    def test_errores_del_sampler_no_matan_el_hilo(self):
        got = []
        calls = {"n": 0}

        def pressed_fn():
            calls["n"] += 1
            if calls["n"] == 1:
                raise OSError("fallo simulado")
            return {"F6"} if calls["n"] == 3 else set()

        thread = HotkeyThread(HotkeyRouter("F6", "F7"), pressed_fn, got.append, poll_s=0.01)
        thread.start()
        time.sleep(0.12)
        thread.stop()
        self.assertIn("toggle", got)


class TestRecorderWorker(unittest.TestCase):
    def test_graba_muestras_reales(self):
        samples = [(10, 10, frozenset()), (10, 10, frozenset()), (30, 40, frozenset()),
                   (30, 40, frozenset({"left"}))]
        state = {"i": 0}
        lock = threading.Lock()

        def sampler():
            with lock:
                i = min(state["i"], len(samples) - 1)
                state["i"] += 1
                return samples[i]

        worker = RecorderWorker(sampler, sample_interval_s=0.005, move_min_gap_ms=0)
        worker.start()
        time.sleep(0.08)
        events = worker.stop()
        actions = [e["a"] for e in events]
        self.assertIn("move", actions)
        self.assertIn("click", actions)
        click = [e for e in events if e["a"] == "click"][-1]
        self.assertEqual(click["button"], "left")
        self.assertEqual((click["x"], click["y"]), (30, 40))

    def test_no_permite_dos_grabaciones(self):
        worker = RecorderWorker(lambda: (0, 0, frozenset()), sample_interval_s=0.005)
        worker.start()
        with self.assertRaises(RuntimeError):
            worker.start()
        worker.stop()

    def test_stop_deja_de_grabar(self):
        worker = RecorderWorker(lambda: (1, 1, frozenset()), sample_interval_s=0.005)
        worker.start()
        time.sleep(0.03)
        events = worker.stop()
        self.assertFalse(worker.running)
        self.assertGreaterEqual(len(events), 1)


if __name__ == "__main__":
    unittest.main()
