"""Tests de configuración: validación, parseo de punto y roundtrip JSON."""

import json
import os
import tempfile
import unittest

from clicker.config import AppConfig, ConfigError


class TestDefaults(unittest.TestCase):
    def test_defaults_validos(self):
        cfg = AppConfig()
        cfg.validate()  # no debe levantar
        self.assertEqual(cfg.mode, "interval")
        self.assertEqual(cfg.button, "left")
        self.assertEqual(cfg.repetitions, 0)  # 0 = infinito
        self.assertEqual(cfg.hotkey_toggle, "F6")
        self.assertEqual(cfg.hotkey_abort, "SHIFT+SPACE,F7")
        self.assertEqual(cfg.speed, 1.0)


class TestIntervalValidation(unittest.TestCase):
    def test_intervalo_fijo_positivo_ok(self):
        AppConfig(interval_fixed_ms=1).validate()

    def test_intervalo_fijo_cero_es_error(self):
        with self.assertRaises(ConfigError):
            AppConfig(interval_fixed_ms=0).validate()

    def test_intervalo_negativo_es_error(self):
        with self.assertRaises(ConfigError):
            AppConfig(interval_fixed_ms=-5).validate()

    def test_aleatorio_min_mayor_que_max_es_error(self):
        with self.assertRaises(ConfigError):
            AppConfig(interval_random=True, interval_min_ms=500, interval_max_ms=100).validate()

    def test_aleatorio_min_igual_max_ok(self):
        AppConfig(interval_random=True, interval_min_ms=100, interval_max_ms=100).validate()

    def test_aleatorio_min_cero_es_error(self):
        with self.assertRaises(ConfigError):
            AppConfig(interval_random=True, interval_min_ms=0, interval_max_ms=100).validate()


class TestRepetitions(unittest.TestCase):
    def test_cero_es_infinito(self):
        AppConfig(repetitions=0).validate()

    def test_positivo_ok(self):
        AppConfig(repetitions=7).validate()

    def test_negativo_es_error(self):
        with self.assertRaises(ConfigError):
            AppConfig(repetitions=-1).validate()


class TestModeAndButton(unittest.TestCase):
    def test_modo_invalido_es_error(self):
        with self.assertRaises(ConfigError):
            AppConfig(mode="telepatia").validate()

    def test_boton_invalido_es_error(self):
        with self.assertRaises(ConfigError):
            AppConfig(button="both").validate()

    def test_botones_validos(self):
        for b in ("left", "right", "middle"):
            AppConfig(button=b).validate()


class TestSpeed(unittest.TestCase):
    def test_velocidad_cero_es_error(self):
        with self.assertRaises(ConfigError):
            AppConfig(speed=0).validate()

    def test_velocidad_negativa_es_error(self):
        with self.assertRaises(ConfigError):
            AppConfig(speed=-2).validate()


class TestParsePoint(unittest.TestCase):
    def test_parsea_con_espacios(self):
        self.assertEqual(AppConfig.parse_point("120, 340"), (120, 340))

    def test_parsea_negativos(self):
        self.assertEqual(AppConfig.parse_point("-10,-20"), (-10, -20))

    def test_texto_invalido_es_error(self):
        for bad in ("", "abc", "10", "10;20", "1,2,3"):
            with self.assertRaises(ConfigError):
                AppConfig.parse_point(bad)

    def test_set_point_actualiza_campos(self):
        cfg = AppConfig()
        cfg.set_point("300,400")
        self.assertEqual((cfg.x, cfg.y), (300, 400))


class TestHotkeysConfig(unittest.TestCase):
    def test_abort_por_defecto_es_shift_espacio(self):
        cfg = AppConfig()
        self.assertIn("SHIFT+SPACE", cfg.hotkey_abort.upper())

    def test_combo_valido(self):
        AppConfig(hotkey_abort="SHIFT+SPACE").validate()

    def test_combo_con_alternativa_valido(self):
        AppConfig(hotkey_abort="SHIFT+SPACE,F7").validate()

    def test_tecla_desconocida_es_error(self):
        with self.assertRaises(ConfigError):
            AppConfig(hotkey_abort="NOPEGA").validate()

    def test_toggle_y_abort_iguales_es_error(self):
        with self.assertRaises(ConfigError):
            AppConfig(hotkey_toggle="F6", hotkey_abort="F6").validate()

    def test_migra_el_abort_viejo_al_nuevo_combo(self):
        """Un JSON viejo con hotkey_abort='F7' tiene que pasar a SHIFT+SPACE."""
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "viejo.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"x": 3, "hotkey_abort": "F7"}, fh)
            cfg = AppConfig.load(path)
            self.assertIn("SHIFT+SPACE", cfg.hotkey_abort.upper())
            self.assertEqual(cfg.x, 3)

    def test_no_pisa_un_abort_personalizado(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "custom.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"hotkey_abort": "CTRL+Q"}, fh)
            self.assertEqual(AppConfig.load(path).hotkey_abort, "CTRL+Q")


class TestSerializacion(unittest.TestCase):
    def test_roundtrip_dict(self):
        cfg = AppConfig(x=11, y=22, mode="sequence", repetitions=5, speed=1.5,
                        interval_random=True, interval_min_ms=50, interval_max_ms=90,
                        sequence=[{"t": 0, "a": "move", "x": 1, "y": 2}])
        back = AppConfig.from_dict(cfg.to_dict())
        self.assertEqual(back.to_dict(), cfg.to_dict())

    def test_from_dict_ignora_claves_desconocidas(self):
        cfg = AppConfig.from_dict({"x": 5, "clave_vieja": True})
        self.assertEqual(cfg.x, 5)

    def test_from_dict_vacio_usa_defaults(self):
        self.assertEqual(AppConfig.from_dict({}).to_dict(), AppConfig().to_dict())

    def test_save_y_load(self):
        cfg = AppConfig(x=9, y=8, repetitions=3)
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "cfg.json")
            cfg.save(path)
            with open(path, "r", encoding="utf-8") as fh:
                self.assertEqual(json.load(fh)["x"], 9)
            self.assertEqual(AppConfig.load(path).to_dict(), cfg.to_dict())

    def test_load_archivo_inexistente_devuelve_defaults(self):
        cfg = AppConfig.load(os.path.join(tempfile.gettempdir(), "no_existe_1234.json"))
        self.assertEqual(cfg.to_dict(), AppConfig().to_dict())

    def test_load_json_corrupto_devuelve_defaults(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "roto.json")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("{no es json")
            self.assertEqual(AppConfig.load(path).to_dict(), AppConfig().to_dict())


if __name__ == "__main__":
    unittest.main()
