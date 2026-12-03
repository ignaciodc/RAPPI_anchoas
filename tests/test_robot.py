import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from delta_x import (
    AlmacenPosicion,
    Config,
    DriverSimulado,
    ErrorFueraDeRango,
    ErrorParadaActiva,
    RobotDeltaX,
)


class TestRobotDeltaX(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        # Las esperas reales (5 s de agarre...) se sustituyen por un mock
        parche = patch("delta_x.robot.time.sleep")
        self.dormir = parche.start()
        self.addCleanup(parche.stop)

        self.driver = DriverSimulado(verboso=False)
        self.cfg = Config()
        self.almacen = AlmacenPosicion(Path(self._tmp.name) / "pos_ini.json", (0.0, 0.0, 0.0))
        self.robot = RobotDeltaX(self.driver, self.cfg, self.almacen)

    # ----- movimiento ---------------------------------------------------------
    def test_ir_a_posicion_envia_gcode(self):
        self.robot.ir_a_posicion(40, -20)
        self.assertEqual(
            self.driver.comandos,
            ["G90", f"G1 X40.00 Y-20.00 Z{self.cfg.z_trabajo:.2f} F{self.cfg.velocidad:.0f}"],
        )
        self.assertEqual(self.robot.pos_actual, (40, -20, self.cfg.z_trabajo))

    def test_w_opcional_se_anade_al_g1(self):
        robot = RobotDeltaX(self.driver, replace(self.cfg, w_fijo=1.0), self.almacen)
        robot.ir_a_posicion(0, 0, -768)
        self.assertEqual(self.driver.comandos[-1], "G1 X0.00 Y0.00 Z-768.00 W1.00 F50")

    def test_fuera_de_rango_no_envia_nada(self):
        with self.assertRaises(ErrorFueraDeRango):
            self.robot.ir_a_posicion(999, 0)
        with self.assertRaises(ErrorFueraDeRango):
            self.robot.ir_a_posicion(0, 0, -300)  # por encima del punto más alto (-728)
        self.assertEqual(self.driver.comandos, [])

    def test_no_usa_comandos_de_marlin(self):
        self.robot.ir_a_posicion(0, 0)
        self.robot.succionar()
        self.robot.dejar_de_succionar()
        self.robot.parar_todo()
        todos = self.driver.comandos + self.driver.urgentes
        for prohibido in ("M42", "M400", "M112", "M999", "M114", "M115", "M360"):
            self.assertFalse(any(c.startswith(prohibido) for c in todos), prohibido)

    # ----- vacío y soplo -----------------------------------------------------------
    def test_succionar_apaga_soplo_y_enciende_vacio(self):
        self.robot.succionar()
        self.assertTrue(self.robot.succionando)
        self.assertEqual(self.driver.comandos, ["M05 D6", "M03 D7"])

    def test_dejar_de_succionar_apaga_vacio_y_da_soplo(self):
        self.robot.succionar()
        self.driver.comandos.clear()
        self.robot.dejar_de_succionar()
        self.assertFalse(self.robot.succionando)
        self.assertEqual(self.driver.comandos, ["M05 D7", "M03 D6", "M05 D6"])

    def test_esperas_de_agarre_y_soplo(self):
        cfg = replace(self.cfg, espera_tras_succionar_s=0.4, espera_soplo_s=0.6)
        robot = RobotDeltaX(self.driver, cfg, self.almacen)
        robot.succionar()
        robot.dejar_de_succionar()
        self.assertEqual([c.args[0] for c in self.dormir.call_args_list], [0.4, 0.6])

    def test_esperas_por_defecto_son_las_de_tu_script(self):
        self.robot.succionar()
        self.robot.dejar_de_succionar()
        self.assertEqual([c.args[0] for c in self.dormir.call_args_list], [5.0, 1.0])

    def test_sin_esperas_no_duerme(self):
        cfg = replace(self.cfg, espera_tras_succionar_s=0, espera_soplo_s=0)
        robot = RobotDeltaX(self.driver, cfg, self.almacen)
        robot.succionar()
        robot.dejar_de_succionar()
        self.dormir.assert_not_called()

    def test_sin_soplo_configurado(self):
        cfg = replace(self.cfg, cmd_soplo_on=None, cmd_soplo_off=None)
        robot = RobotDeltaX(self.driver, cfg, self.almacen)
        robot.succionar()
        robot.dejar_de_succionar()
        self.assertEqual(self.driver.comandos, ["M03 D7", "M05 D7"])

    def test_comandos_de_vacio_configurables(self):
        cfg = replace(self.cfg, cmd_succionar="M03 D9", cmd_soltar="M05 D9")
        robot = RobotDeltaX(self.driver, cfg, self.almacen)
        robot.succionar()
        robot.dejar_de_succionar()
        self.assertIn("M03 D9", self.driver.comandos)
        self.assertIn("M05 D9", self.driver.comandos)

    # ----- otros comandos --------------------------------------------------------------
    def test_inicializar_por_defecto_no_envia_nada(self):
        # Este firmware no soporta M360: por defecto no se envía ningún comando
        self.robot.inicializar()
        self.assertEqual(self.driver.comandos, [])

    def test_inicializar_envia_cmd_efector_si_esta_configurado(self):
        robot = RobotDeltaX(self.driver, replace(self.cfg, cmd_efector="M360 E0"), self.almacen)
        robot.inicializar()
        self.assertEqual(self.driver.comandos, ["M360 E0"])

    def test_homing(self):
        self.robot.homing()
        self.assertEqual(self.driver.comandos, ["G28"])

    # ----- posición inicial -----------------------------------------------------------
    def test_pos_ini_por_defecto_de_config_es_alcanzable(self):
        almacen = AlmacenPosicion(Path(self._tmp.name) / "otro.json", self.cfg.pos_ini_defecto)
        robot = RobotDeltaX(self.driver, self.cfg, almacen)
        robot.ir_a_pos_ini()  # no debe lanzar ErrorFueraDeRango

    def test_pos_ini_por_defecto_y_persistencia(self):
        self.assertEqual(self.robot.mostrar_pos_ini(), (0.0, 0.0, 0.0))
        self.robot.establecer_pos_ini(10, 20, -760)
        # Un robot nuevo con el mismo almacén recupera el valor
        otro = RobotDeltaX(self.driver, self.cfg, self.almacen)
        self.assertEqual(otro.mostrar_pos_ini(), (10.0, 20.0, -760.0))

    def test_establecer_pos_ini_fuera_de_rango(self):
        with self.assertRaises(ErrorFueraDeRango):
            self.robot.establecer_pos_ini(500, 0, -760)
        self.assertEqual(self.robot.mostrar_pos_ini(), (0.0, 0.0, 0.0))

    def test_ir_a_pos_ini(self):
        self.robot.establecer_pos_ini(10, 20, -760)
        self.robot.ir_a_pos_ini()
        self.assertEqual(self.robot.pos_actual, (10.0, 20.0, -760.0))

    # ----- parada ------------------------------------------------------------------------
    def test_parar_todo_bloquea_y_apaga_vacio_y_soplo(self):
        self.robot.succionar()
        self.robot.parar_todo()
        self.assertEqual(self.driver.urgentes, ["Emergency:Stop", "M05 D7", "M05 D6"])
        self.assertFalse(self.robot.succionando)
        with self.assertRaises(ErrorParadaActiva):
            self.robot.ir_a_posicion(0, 0)

    def test_parar_todo_sin_cmd_parada_solo_apaga_salidas(self):
        robot = RobotDeltaX(self.driver, replace(self.cfg, cmd_parada=None), self.almacen)
        robot.parar_todo()
        self.assertEqual(self.driver.urgentes, ["M05 D7", "M05 D6"])

    def test_rearmar_sin_cmd_rearmar_no_reconecta(self):
        robot = RobotDeltaX(self.driver, replace(self.cfg, cmd_rearmar=None), self.almacen)
        robot.parar_todo()
        robot.rearmar()
        self.assertEqual(self.driver.reconexiones, 0)
        self.assertFalse(robot.parado)

    def test_rearmar_permite_volver_a_mover(self):
        self.robot.parar_todo()
        self.robot.rearmar()
        self.assertEqual(self.driver.urgentes[-1], "Emergency:Reset")
        self.assertEqual(self.driver.reconexiones, 1)  # el Reset reinicia el robot y su USB
        self.robot.ir_a_posicion(0, 0)
        self.assertFalse(self.robot.parado)


if __name__ == "__main__":
    unittest.main()
