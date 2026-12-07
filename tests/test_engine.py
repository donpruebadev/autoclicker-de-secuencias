"""Tests del motor con backend falso y reloj virtual: sin tocar el mouse real."""

import unittest

from clicker.config import AppConfig
from clicker.engine import Engine


class FakeBackend:
    def __init__(self):
        self.actions = []

    def move_to(self, x, y):
        self.actions.append(("move", x, y))

    def click(self, button):
        self.actions.append(("click", button))

    def clicks(self):
        return [a for a in self.actions if a[0] == "click"]

    def moves(self):
        return [a for a in self.actions if a[0] == "move"]


class VirtualClock:
    """Reloj virtual: sleep avanza el tiempo sin dormir de verdad."""

    def __init__(self):
        self.t = 0.0
        self.sleeps = []

    def now(self):
        return self.t

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.t += seconds


class StopEvent:
    def __init__(self, flag=False):
        self.flag = flag

    def is_set(self):
        return self.flag

    def set(self):
        self.flag = True


class StopAfter(VirtualClock, StopEvent):
    """Se activa cuando el reloj virtual pasa cierto instante."""

    def __init__(self, limit_s):
        VirtualClock.__init__(self)
        StopEvent.__init__(self)
        self.limit = limit_s

    def is_set(self):
        return self.flag or self.t >= self.limit


def make_engine(clock):
    return Engine(backend=FakeBackend(), clock=clock.now, sleep=clock.sleep)


class TestModoIntervalo(unittest.TestCase):
    def test_repite_n_veces_en_el_punto(self):
        clock = VirtualClock()
        eng = make_engine(clock)
        res = eng.run_interval(AppConfig(x=10, y=20, interval_fixed_ms=100, repetitions=3),
                               StopEvent())
        self.assertEqual(len(eng.backend.clicks()), 3)
        self.assertEqual(eng.backend.moves(), [("move", 10, 20)] * 3)
        self.assertFalse(res.aborted)

    def test_primer_click_es_inmediato(self):
        clock = VirtualClock()
        eng = make_engine(clock)
        eng.run_interval(AppConfig(interval_fixed_ms=100, repetitions=1), StopEvent())
        self.assertEqual(len(eng.backend.clicks()), 1)
        self.assertEqual(clock.t, 0.0)

    def test_espera_el_intervalo_entre_clicks(self):
        clock = VirtualClock()
        eng = make_engine(clock)
        eng.run_interval(AppConfig(interval_fixed_ms=200, repetitions=4), StopEvent())
        self.assertAlmostEqual(clock.t, 0.6, places=6)

    def test_infinito_corre_hasta_stop(self):
        clock = StopAfter(0.35)
        eng = make_engine(clock)
        res = eng.run_interval(AppConfig(interval_fixed_ms=100, repetitions=0), clock)
        self.assertEqual(len(eng.backend.clicks()), 4)
        self.assertTrue(res.aborted)

    def test_stop_previo_no_clickea(self):
        clock = VirtualClock()
        eng = make_engine(clock)
        res = eng.run_interval(AppConfig(repetitions=5), StopEvent(flag=True))
        self.assertEqual(eng.backend.clicks(), [])
        self.assertTrue(res.aborted)

    def test_boton_configurable(self):
        clock = VirtualClock()
        eng = make_engine(clock)
        eng.run_interval(AppConfig(button="right", repetitions=2), StopEvent())
        self.assertEqual([a[1] for a in eng.backend.clicks()], ["right", "right"])

    def test_sin_mover_el_mouse_no_hace_move(self):
        clock = VirtualClock()
        eng = make_engine(clock)
        eng.run_interval(AppConfig(move_to_point=False, repetitions=2), StopEvent())
        self.assertEqual(eng.backend.moves(), [])
        self.assertEqual(len(eng.backend.clicks()), 2)

    def test_aleatorio_respeta_rango_de_tiempo(self):
        clock = VirtualClock()
        eng = make_engine(clock)
        cfg = AppConfig(interval_random=True, interval_min_ms=50, interval_max_ms=100,
                        repetitions=10)
        eng.run_interval(cfg, StopEvent())
        self.assertGreaterEqual(clock.t, 9 * 0.050 - 1e-9)
        self.assertLessEqual(clock.t, 9 * 0.100 + 1e-9)

    def test_no_deja_eventos_pendientes_si_aborta(self):
        clock = StopAfter(0.15)
        eng = make_engine(clock)
        eng.run_interval(AppConfig(interval_fixed_ms=100, repetitions=0), clock)
        self.assertLessEqual(len(eng.backend.clicks()), 2)


class TestModoSecuencia(unittest.TestCase):
    def secuencia(self):
        return [
            {"t": 0, "a": "move", "x": 1, "y": 2},
            {"t": 100, "a": "click", "x": 1, "y": 2, "button": "left"},
            {"t": 300, "a": "move", "x": 50, "y": 60},
            {"t": 400, "a": "click", "x": 50, "y": 60, "button": "right"},
        ]

    def test_reproduce_en_orden(self):
        clock = VirtualClock()
        eng = make_engine(clock)
        eng.run_sequence(AppConfig(mode="sequence", sequence=self.secuencia(), repetitions=1),
                         StopEvent())
        self.assertEqual(eng.backend.actions, [
            ("move", 1, 2), ("click", "left"), ("move", 50, 60), ("click", "right")])

    def test_respeta_el_timing_grabado(self):
        clock = VirtualClock()
        eng = make_engine(clock)
        eng.run_sequence(AppConfig(mode="sequence", sequence=self.secuencia(), repetitions=1),
                         StopEvent())
        self.assertAlmostEqual(clock.t, 0.4, places=6)

    def test_loops_repten_la_secuencia(self):
        clock = VirtualClock()
        eng = make_engine(clock)
        eng.run_sequence(AppConfig(mode="sequence", sequence=self.secuencia(), repetitions=2),
                         StopEvent())
        self.assertEqual(len(eng.backend.actions), 8)
        self.assertAlmostEqual(clock.t, 0.8, places=6)

    def test_velocidad_al_2x_reduce_a_la_mitad(self):
        clock = VirtualClock()
        eng = make_engine(clock)
        eng.run_sequence(AppConfig(mode="sequence", sequence=self.secuencia(),
                                   repetitions=1, speed=2.0), StopEvent())
        self.assertAlmostEqual(clock.t, 0.2, places=6)

    def test_velocidad_a_la_mitad_duplica_el_tiempo(self):
        clock = VirtualClock()
        eng = make_engine(clock)
        eng.run_sequence(AppConfig(mode="sequence", sequence=self.secuencia(),
                                   repetitions=1, speed=0.5), StopEvent())
        self.assertAlmostEqual(clock.t, 0.8, places=6)

    def test_secuencia_vacia_no_hace_nada(self):
        clock = VirtualClock()
        eng = make_engine(clock)
        res = eng.run_sequence(AppConfig(mode="sequence", sequence=[], repetitions=0),
                               StopEvent())
        self.assertEqual(eng.backend.actions, [])
        self.assertFalse(res.aborted)

    def test_aborta_a_mitad(self):
        clock = StopAfter(0.15)
        eng = make_engine(clock)
        res = eng.run_sequence(AppConfig(mode="sequence", sequence=self.secuencia(),
                                         repetitions=0), clock)
        self.assertTrue(res.aborted)
        self.assertLess(len(eng.backend.actions), 4)

    def test_eventos_fuera_de_orden_se_ordenan(self):
        clock = VirtualClock()
        eng = make_engine(clock)
        seq = [{"t": 200, "a": "click", "x": 2, "y": 2, "button": "left"},
               {"t": 0, "a": "move", "x": 1, "y": 1}]
        eng.run_sequence(AppConfig(mode="sequence", sequence=seq, repetitions=1), StopEvent())
        self.assertEqual(eng.backend.actions, [("move", 1, 1), ("click", "left")])


class TestRunDispatch(unittest.TestCase):
    def test_run_elige_el_modo(self):
        clock = VirtualClock()
        eng = make_engine(clock)
        eng.run(AppConfig(mode="interval", repetitions=1), StopEvent())
        self.assertEqual(len(eng.backend.clicks()), 1)


class TestProgreso(unittest.TestCase):
    """El progreso tiene que estar disponible mientras corre, no sólo al final."""

    def test_callback_por_cada_click_con_conteo(self):
        clock = VirtualClock()
        visto = []
        eng = Engine(backend=FakeBackend(), clock=clock.now, sleep=clock.sleep,
                     on_action=visto.append)
        eng.run_interval(AppConfig(repetitions=3, interval_fixed_ms=10), StopEvent())
        self.assertEqual([e["kind"] for e in visto], ["click", "click", "click"])
        self.assertEqual([e["clicks"] for e in visto], [1, 2, 3])

    def test_callback_en_secuencia_incluye_moves(self):
        clock = VirtualClock()
        visto = []
        eng = Engine(backend=FakeBackend(), clock=clock.now, sleep=clock.sleep,
                     on_action=visto.append)
        seq = [{"t": 0, "a": "move", "x": 1, "y": 1},
               {"t": 10, "a": "click", "x": 1, "y": 1, "button": "left"}]
        eng.run_sequence(AppConfig(mode="sequence", sequence=seq, repetitions=1), StopEvent())
        self.assertEqual([e["kind"] for e in visto], ["move", "click"])
        self.assertEqual([e["clicks"] for e in visto], [0, 1])


if __name__ == "__main__":
    unittest.main()
