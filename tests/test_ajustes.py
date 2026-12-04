import tempfile
import unittest
from pathlib import Path

from delta_x import Config
from delta_x.ajustes import AlmacenAjustes, aplicar_ajustes


class TestAlmacenAjustes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def test_sin_archivo_o_danado_devuelve_vacio(self):
        self.assertEqual(AlmacenAjustes(self.dir / "no.json").cargar(), {})
        malo = self.dir / "malo.json"
        malo.write_text("{no es json")
        self.assertEqual(AlmacenAjustes(malo).cargar(), {})
        lista = self.dir / "lista.json"
        lista.write_text("[1, 2]")
        self.assertEqual(AlmacenAjustes(lista).cargar(), {})

    def test_actualizar_fusiona_y_crea_carpetas(self):
        a = AlmacenAjustes(self.dir / "a" / "b" / "ajustes.json")
        a.actualizar(z_recoger=-780.0)
        a.actualizar(ip_robot="1.2.3.4", z_recoger=-790.0)
        self.assertEqual(a.cargar(), {"z_recoger": -790.0, "ip_robot": "1.2.3.4"})


class TestAplicarAjustes(unittest.TestCase):
    def test_aplica_alturas_ip_y_puerto(self):
        cfg, avisos = aplicar_ajustes(
            Config(),
            {"z_recoger": -780, "z_soltar": -775.5, "ip_robot": " 10.0.0.9 ", "puerto_tcp": 12346},
        )
        self.assertEqual((cfg.z_recoger, cfg.z_soltar), (-780.0, -775.5))
        self.assertEqual((cfg.ip_robot, cfg.puerto_tcp), ("10.0.0.9", 12346))
        self.assertEqual(avisos, [])

    def test_ignora_z_fuera_de_rango_o_de_tipo_incorrecto(self):
        base = Config()
        cfg, avisos = aplicar_ajustes(base, {"z_recoger": -900, "z_soltar": "bajo", "z_seguro": True, "z_trabajo": None})
        self.assertEqual(cfg.z_recoger, base.z_recoger)
        self.assertEqual(cfg.z_soltar, base.z_soltar)
        self.assertEqual(cfg.z_seguro, base.z_seguro)
        self.assertEqual(len(avisos), 4)

    def test_ignora_ip_y_puerto_invalidos(self):
        base = Config()
        cfg, _ = aplicar_ajustes(base, {"ip_robot": "", "puerto_tcp": 99999})
        self.assertEqual((cfg.ip_robot, cfg.puerto_tcp), (base.ip_robot, base.puerto_tcp))
        cfg, _ = aplicar_ajustes(base, {"ip_robot": 5, "puerto_tcp": True})
        self.assertEqual((cfg.ip_robot, cfg.puerto_tcp), (base.ip_robot, base.puerto_tcp))

    def test_sin_ajustes_no_cambia_nada(self):
        base = Config()
        cfg, avisos = aplicar_ajustes(base, {})
        self.assertEqual(cfg, base)
        self.assertEqual(avisos, [])


if __name__ == "__main__":
    unittest.main()
