import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from delta_x import AlmacenPosicion, Config
from delta_x.config import _ruta_pos_ini


class TestRutaPosIni(unittest.TestCase):
    def test_junto_al_proyecto_si_es_codigo_fuente(self):
        with tempfile.TemporaryDirectory() as raiz:
            (Path(raiz) / "pyproject.toml").write_text("")
            with patch("delta_x.config.RAIZ_PROYECTO", Path(raiz)):
                self.assertEqual(_ruta_pos_ini(), Path(raiz) / "pos_ini.json")

    def test_en_la_carpeta_del_usuario_si_esta_instalado_como_paquete(self):
        # Sin pyproject.toml al lado: no se debe escribir dentro de site-packages
        with (
            tempfile.TemporaryDirectory() as raiz,
            tempfile.TemporaryDirectory() as casa,
            patch("delta_x.config.RAIZ_PROYECTO", Path(raiz)),
            patch("pathlib.Path.home", return_value=Path(casa)),
        ):
            self.assertEqual(_ruta_pos_ini(), Path(casa) / ".delta_x" / "pos_ini.json")

    def test_config_usa_esa_ruta_por_defecto(self):
        self.assertEqual(Config().archivo_pos_ini, _ruta_pos_ini())


class TestAlmacenPosicion(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def test_guardar_crea_las_carpetas_que_falten(self):
        almacen = AlmacenPosicion(self.dir / "a" / "b" / "pos_ini.json")
        almacen.guardar((1.0, 2.0, -760.0))
        self.assertEqual(almacen.cargar(), (1.0, 2.0, -760.0))

    def test_sin_archivo_devuelve_el_valor_por_defecto(self):
        almacen = AlmacenPosicion(self.dir / "no_existe.json", (0.0, 0.0, -768.0))
        self.assertEqual(almacen.cargar(), (0.0, 0.0, -768.0))

    def test_archivo_danado_devuelve_el_valor_por_defecto(self):
        archivo = self.dir / "pos_ini.json"
        archivo.write_text("{esto no es json")
        self.assertEqual(AlmacenPosicion(archivo, (0.0, 0.0, -768.0)).cargar(), (0.0, 0.0, -768.0))

    def test_archivo_incompleto_devuelve_el_valor_por_defecto(self):
        archivo = self.dir / "pos_ini.json"
        archivo.write_text('{"x": 1, "y": 2}')  # falta z
        self.assertEqual(AlmacenPosicion(archivo, (0.0, 0.0, -768.0)).cargar(), (0.0, 0.0, -768.0))


if __name__ == "__main__":
    unittest.main()
