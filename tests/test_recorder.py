"""Tests del grabador: muestras de mouse -> eventos de secuencia."""

import unittest

from clicker.recorder import Recorder


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def advance(self, ms):
        self.t += ms / 1000.0


class TestRecorder(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.rec = Recorder(clock=self.clock)

    def test_posicion_repetida_no_genera_eventos(self):
        self.rec.start()
        for _ in range(5):
            self.rec.feed(100, 100, frozenset())
            self.clock.advance(10)
        self.assertEqual(self.rec.stop(), [{"t": 0, "a": "move", "x": 100, "y": 100}])

    def test_cambio_de_posicion_genera_move(self):
        self.rec.start()
        self.rec.feed(10, 10, frozenset())
        self.clock.advance(50)
        self.rec.feed(20, 30, frozenset())
        events = self.rec.stop()
        self.assertEqual([e["a"] for e in events], ["move", "move"])
        self.assertEqual((events[1]["x"], events[1]["y"]), (20, 30))
        self.assertAlmostEqual(events[1]["t"], 50)

    def test_press_genera_click_con_posicion_y_boton(self):
        self.rec.start()
        self.rec.feed(5, 6, frozenset())
        self.clock.advance(20)
        self.rec.feed(5, 6, frozenset({"left"}))
        events = self.rec.stop()
        click = [e for e in events if e["a"] == "click"]
        self.assertEqual(len(click), 1)
        self.assertEqual(click[0]["button"], "left")
        self.assertEqual((click[0]["x"], click[0]["y"]), (5, 6))
        self.assertAlmostEqual(click[0]["t"], 20)

    def test_press_mantenido_no_duplica_click(self):
        self.rec.start()
        for _ in range(5):
            self.rec.feed(5, 6, frozenset({"left"}))
            self.clock.advance(10)
        self.assertEqual(len([e for e in self.rec.stop() if e["a"] == "click"]), 1)

    def test_soltar_no_genera_evento(self):
        self.rec.start()
        self.rec.feed(5, 6, frozenset({"left"}))
        self.clock.advance(10)
        self.rec.feed(5, 6, frozenset())
        self.assertEqual([e["a"] for e in self.rec.stop()], ["move", "click"])

    def test_botones_distintos_generan_clicks_distintos(self):
        self.rec.start()
        self.rec.feed(1, 1, frozenset({"left"}))
        self.clock.advance(10)
        self.rec.feed(1, 1, frozenset({"left", "right"}))
        self.rec.feed(1, 1, frozenset({"right"}))
        clicks = [e["button"] for e in self.rec.stop() if e["a"] == "click"]
        self.assertEqual(clicks, ["left", "right"])

    def test_boton_desconocido_se_ignora(self):
        self.rec.start()
        self.rec.feed(1, 1, frozenset({"x1"}))
        self.assertEqual(self.rec.stop(), [{"t": 0, "a": "move", "x": 1, "y": 1}])

    def test_filtro_de_movimientos_espaciados(self):
        rec = Recorder(clock=self.clock, move_min_gap_ms=30)
        rec.start()
        rec.feed(0, 0, frozenset())
        self.clock.advance(5)
        rec.feed(1, 0, frozenset())    # demasiado seguido -> descartado
        self.clock.advance(5)
        rec.feed(2, 0, frozenset())    # descartado
        self.clock.advance(40)
        rec.feed(3, 0, frozenset())    # pasa el filtro
        moves = [e["x"] for e in rec.stop() if e["a"] == "move"]
        self.assertEqual(moves, [0, 3])

    def test_click_se_registra_aunque_el_move_este_filtrado(self):
        rec = Recorder(clock=self.clock, move_min_gap_ms=500)
        rec.start()
        rec.feed(0, 0, frozenset())
        self.clock.advance(10)
        rec.feed(9, 9, frozenset({"left"}))
        events = rec.stop()
        click = [e for e in events if e["a"] == "click"][0]
        self.assertEqual((click["x"], click["y"]), (9, 9))

    def test_tiempos_relativos_al_inicio(self):
        self.rec.start()
        self.clock.advance(1000)
        self.rec.feed(1, 1, frozenset())
        self.clock.advance(500)
        self.rec.feed(2, 2, frozenset())
        events = self.rec.stop()
        self.assertAlmostEqual(events[0]["t"], 1000)
        self.assertAlmostEqual(events[1]["t"], 1500)

    def test_feed_sin_start_es_error(self):
        with self.assertRaises(RuntimeError):
            self.rec.feed(1, 1, frozenset())

    def test_duracion(self):
        self.rec.start()
        self.clock.advance(250)
        self.rec.feed(1, 1, frozenset())
        self.rec.stop()
        self.assertAlmostEqual(self.rec.duration_ms, 250)


if __name__ == "__main__":
    unittest.main()
