import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

import main  # noqa: E402
from delta_x import Config, DriverSimulado, ErrorComunicacion  # noqa: E402

ARGS_CICLO = ["--cantidad", "1", "--z-recoger", "-780", "--z-soltar", "-775"]


class TestMain(unittest.TestCase):
    """Prueba main.main() con un robot simulado (no usa USB ni espera de verdad)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.sim = DriverSimulado(verboso=False)
        cfg = Config(archivo_pos_ini=Path(tmp.name) / "pos_ini.json")
        for parche in (
            patch("main.Config", new=lambda: cfg),
            patch("main.DriverSerie", new=lambda *a, **k: self.sim),
            patch("main.DriverWifi", new=lambda *a, **k: self.sim),
            patch("delta_x.robot.time.sleep"),
        ):
            parche.start()
            self.addCleanup(parche.stop)

    def ejecutar(self, *args, entrada=None):
        """Devuelve (código de salida o None, texto impreso)."""
        salida = io.StringIO()
        with patch.object(sys, "argv", ["main.py", *args]), redirect_stdout(salida):
            if entrada is None:
                codigo = self._llamar_main()
            else:
                with patch("builtins.input", side_effect=entrada):
                    codigo = self._llamar_main()
        return codigo, salida.getvalue()

    @staticmethod
    def _llamar_main():
        try:
            main.main()
        except SystemExit as exc:
            return exc.code
        return None

    # ----- confirmación antes de mover -----------------------------------------------
    def test_ctrl_c_en_la_confirmacion_no_envia_nada_al_robot(self):
        # Antes enviaba Emergency:Stop aunque no se hubiera movido nada
        codigo, salida = self.ejecutar("--real", *ARGS_CICLO, entrada=KeyboardInterrupt)
        self.assertIsNone(codigo)
        self.assertIn("Cancelado", salida)
        self.assertEqual(self.sim.comandos, [])
        self.assertEqual(self.sim.urgentes, [])

    def test_responder_n_no_mueve_nada(self):
        _, salida = self.ejecutar("--real", *ARGS_CICLO, entrada=["n"])
        self.assertIn("Cancelado", salida)
        self.assertEqual(self.sim.comandos, [])
        self.assertEqual(self.sim.urgentes, [])

    def test_fin_de_entrada_cancela(self):
        self.ejecutar("--real", *ARGS_CICLO, entrada=EOFError)
        self.assertEqual(self.sim.comandos, [])

    def test_confirmar_con_s_ejecuta_el_ciclo(self):
        _, salida = self.ejecutar("--real", *ARGS_CICLO, entrada=["s"])
        self.assertIn("Ciclo terminado", salida)
        self.assertIn("M03 D7", self.sim.comandos)
        self.assertIn("G1 X40.00 Y-20.00 Z-780.00 F50", self.sim.comandos)

    def test_si_omite_la_confirmacion(self):
        with patch("builtins.input", side_effect=AssertionError("no debe preguntar")):
            codigo, salida = self.ejecutar("--real", "--si", *ARGS_CICLO)
        self.assertIsNone(codigo)
        self.assertIn("Ciclo terminado", salida)

    # ----- errores y paradas ------------------------------------------------------------
    def test_fuera_de_rango_no_mueve_y_sale_con_error(self):
        codigo, salida = self.ejecutar(
            "--real", "--si", "--recoger", "0", "0", "--cantidad", "6", "--paso-x", "60"
        )
        self.assertEqual(codigo, 1)
        self.assertIn("fuera del rango", salida)
        self.assertEqual(self.sim.comandos, [])
        self.assertEqual(self.sim.urgentes, ["M05 D7", "M05 D6"])  # salidas apagadas

    def test_ctrl_c_durante_el_ciclo_para_el_robot(self):
        with patch("main.ciclo_anchoas", side_effect=KeyboardInterrupt):
            _, salida = self.ejecutar("--real", "--si", *ARGS_CICLO)
        self.assertIn("parada inmediata", salida)
        self.assertEqual(self.sim.urgentes[0], "Emergency:Stop")

    def test_no_se_pudo_conectar(self):
        with patch("main.DriverSerie", side_effect=ErrorComunicacion("sin puerto")):
            codigo, _ = self.ejecutar("--real", "--si")
        self.assertIn("No se pudo conectar", str(codigo))
        self.assertIn("sin puerto", str(codigo))

    def test_wifi_usa_el_driver_de_red_y_pide_confirmacion(self):
        _, salida = self.ejecutar("--wifi", "--ip", "192.168.101.112", *ARGS_CICLO, entrada=["n"])
        self.assertIn("Cancelado", salida)
        self.assertEqual(self.sim.comandos, [])

    def test_wifi_ejecuta_el_ciclo(self):
        _, salida = self.ejecutar("--wifi", "--si", *ARGS_CICLO)
        self.assertIn("Ciclo terminado", salida)
        self.assertIn("M03 D7", self.sim.comandos)

    def test_simulacion_sin_real_no_pregunta(self):
        with patch("builtins.input", side_effect=AssertionError("no debe preguntar")):
            _, salida = self.ejecutar(*ARGS_CICLO)
        self.assertIn("Ciclo terminado", salida)


if __name__ == "__main__":
    unittest.main()
