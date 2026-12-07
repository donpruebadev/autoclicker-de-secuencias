"""Tests del planificador: cálculo de pausas entre clicks y cantidad de iteraciones."""

import random
import unittest

from clicker.config import AppConfig
from clicker.planner import next_delay_ms, iterations


class TestDelayFijo(unittest.TestCase):
    def test_fijo_devuelve_siempre_lo_mismo(self):
        cfg = AppConfig(interval_fixed_ms=250)
        rng = random.Random(1)
        self.assertEqual([next_delay_ms(cfg, rng) for _ in range(5)], [250] * 5)

    def test_fijo_un_ms(self):
        self.assertEqual(next_delay_ms(AppConfig(interval_fixed_ms=1), random.Random(0)), 1)


class TestDelayAleatorio(unittest.TestCase):
    def test_aleatorio_dentro_del_rango(self):
        cfg = AppConfig(interval_random=True, interval_min_ms=50, interval_max_ms=80)
        rng = random.Random(42)
        vals = [next_delay_ms(cfg, rng) for _ in range(500)]
        self.assertTrue(all(50 <= v <= 80 for v in vals), msg=str(sorted(set(vals))))

    def test_aleatorio_usa_los_extremos(self):
        cfg = AppConfig(interval_random=True, interval_min_ms=10, interval_max_ms=12)
        rng = random.Random(7)
        self.assertEqual(set(next_delay_ms(cfg, rng) for _ in range(300)), {10, 11, 12})

    def test_aleatorio_es_deterministico_con_misma_semilla(self):
        cfg = AppConfig(interval_random=True, interval_min_ms=10, interval_max_ms=99)
        a = [next_delay_ms(cfg, random.Random(5)) for _ in range(10)]
        b = [next_delay_ms(cfg, random.Random(5)) for _ in range(10)]
        self.assertEqual(a, b)

    def test_min_igual_max_da_valor_unico(self):
        cfg = AppConfig(interval_random=True, interval_min_ms=70, interval_max_ms=70)
        rng = random.Random(3)
        self.assertEqual({next_delay_ms(cfg, rng) for _ in range(50)}, {70})


class TestIterations(unittest.TestCase):
    def test_cero_es_infinito_none(self):
        self.assertIsNone(iterations(AppConfig(repetitions=0)))

    def test_positivo_es_ese_numero(self):
        self.assertEqual(iterations(AppConfig(repetitions=4)), 4)

    def test_cero_en_modo_secuencia_tambien_infinito(self):
        self.assertIsNone(iterations(AppConfig(mode="sequence", repetitions=0)))


if __name__ == "__main__":
    unittest.main()
