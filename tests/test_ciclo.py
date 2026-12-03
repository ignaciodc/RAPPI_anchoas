import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from delta_x import AlmacenPosicion, Config, DriverSimulado, ErrorFueraDeRango, RobotDeltaX
from delta_x.ciclo import ciclo_anchoas, puntos_del_ciclo


class TestCiclo(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        parche = patch("delta_x.robot.time.sleep")
        parche.start()
        self.addCleanup(parche.stop)

        self.driver = DriverSimulado(verboso=False)
        self.cfg = Config(z_recoger=-780.0, z_soltar=-775.0)
        almacen = AlmacenPosicion(Path(self._tmp.name) / "pos_ini.json", self.cfg.pos_ini_defecto)
        self.robot = RobotDeltaX(self.driver, self.cfg, almacen)

    def _sin_g90(self):
        return [c for c in self.driver.comandos if c != "G90"]

    def test_secuencia_de_una_anchoa(self):
        ciclo_anchoas(self.robot, recoger=(40, -20), soltar=(-60, 30), cantidad=1)
        self.assertEqual(
            self._sin_g90(),
            [
                "G1 X40.00 Y-20.00 Z-768.00 F50",
                "G1 X40.00 Y-20.00 Z-780.00 F50",
                "M05 D6", "M03 D7",                      # soplo off, vacío on
                "G1 X40.00 Y-20.00 Z-768.00 F50",
                "G1 X-60.00 Y30.00 Z-768.00 F50",
                "G1 X-60.00 Y30.00 Z-775.00 F50",
                "M05 D7", "M03 D6", "M05 D6",            # vacío off, soplo
                "G1 X-60.00 Y30.00 Z-768.00 F50",
            ],
        )

    def test_varias_anchoas_avanzan_paso_x(self):
        ciclo_anchoas(self.robot, recoger=(0, 0), soltar=(-60, 30), cantidad=3, paso_x=20)
        recogidas = [c for c in self._sin_g90() if c.endswith("Z-780.00 F50")]
        self.assertEqual(
            recogidas,
            ["G1 X0.00 Y0.00 Z-780.00 F50", "G1 X20.00 Y0.00 Z-780.00 F50", "G1 X40.00 Y0.00 Z-780.00 F50"],
        )
        self.assertEqual(self._sin_g90().count("M03 D7"), 3)

    def test_valida_todo_el_recorrido_antes_de_mover(self):
        # La 3.ª anchoa (X=0+2*60=120) queda fuera de rango: no debe moverse NADA
        with self.assertRaises(ErrorFueraDeRango):
            ciclo_anchoas(self.robot, recoger=(0, 0), soltar=(-60, 30), cantidad=3, paso_x=60)
        self.assertEqual(self.driver.comandos, [])

    def test_z_fuera_de_rango_no_mueve_nada(self):
        with self.assertRaises(ErrorFueraDeRango):
            ciclo_anchoas(self.robot, z_recoger=-900.0)
        self.assertEqual(self.driver.comandos, [])

    def test_usa_valores_de_config_por_defecto(self):
        cfg = replace(self.cfg, pos_recoger=(10.0, 5.0), pos_soltar=(-10.0, -5.0), cantidad=1)
        almacen = AlmacenPosicion(Path(self._tmp.name) / "otro.json", cfg.pos_ini_defecto)
        robot = RobotDeltaX(self.driver, cfg, almacen)
        ciclo_anchoas(robot)
        self.assertIn("G1 X10.00 Y5.00 Z-780.00 F50", self.driver.comandos)
        self.assertIn("G1 X-10.00 Y-5.00 Z-775.00 F50", self.driver.comandos)

    def test_puntos_del_ciclo(self):
        puntos = puntos_del_ciclo(self.robot, (0, 0), (-60, 30), 2, 20, -780.0, -775.0)
        self.assertEqual(len(puntos), 12)
        self.assertEqual(puntos[0], (0, 0, -768.0))
        self.assertEqual(puntos[6], (20, 0, -768.0))


if __name__ == "__main__":
    unittest.main()
