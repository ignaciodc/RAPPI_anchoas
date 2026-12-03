import unittest

from delta_x import DriverSerie, ErrorComunicacion


class PuertoFalso:
    """Imita un puerto serie.

    Las respuestas preparadas llegan al buffer de entrada cuando se escribe
    algo, y `reset_input_buffer` vacía lo que haya en ese buffer.
    """

    def __init__(self, respuestas=()):
        self.escrito: list[bytes] = []
        self._pendientes = list(respuestas)
        self._entrada: list[bytes] = []
        self.cerrado = False
        self.buffer_limpiado = False

    def reset_input_buffer(self):
        self.buffer_limpiado = True
        self._entrada.clear()

    def write(self, datos: bytes):
        self.escrito.append(datos)
        self._entrada.extend(self._pendientes)
        self._pendientes.clear()

    def readline(self) -> bytes:
        return self._entrada.pop(0) if self._entrada else b""

    def close(self):
        self.cerrado = True


class TestDriverSerie(unittest.TestCase):
    def test_descarta_mensaje_de_arranque(self):
        puerto = PuertoFalso()
        DriverSerie("COM_FALSO", conexion=puerto)
        self.assertTrue(puerto.buffer_limpiado)

    def test_enviar_espera_ok(self):
        puerto = PuertoFalso([b"echo:busy: processing\n", b"ok\n"])
        driver = DriverSerie("COM_FALSO", conexion=puerto, timeout_s=1)
        self.assertEqual(driver.enviar("G90"), "ok")
        self.assertEqual(puerto.escrito, [b"G90\n"])

    def test_acepta_ok_con_mayuscula_y_retorno_de_carro(self):
        puerto = PuertoFalso([b"Ok\r\n"])
        driver = DriverSerie("COM_FALSO", conexion=puerto, timeout_s=1)
        self.assertEqual(driver.enviar("G28"), "Ok")

    def test_comando_desconocido_falla_al_instante(self):
        puerto = PuertoFalso([b"Unknown:Gcode!\r\n"])
        driver = DriverSerie("COM_FALSO", conexion=puerto, timeout_s=30)
        with self.assertRaises(ErrorComunicacion) as ctx:
            driver.enviar("M115")  # si esperara el timeout, la prueba tardaría 30 s
        self.assertIn("no reconoce", str(ctx.exception))
        self.assertIn("M115", str(ctx.exception))

    def test_descarta_respuestas_viejas_antes_de_enviar(self):
        puerto = PuertoFalso([b"Error:fallo real\n"])
        puerto._entrada.append(b"ok\n")  # respuesta vieja, de un comando anterior
        driver = DriverSerie("COM_FALSO", conexion=puerto, timeout_s=1)
        with self.assertRaises(ErrorComunicacion):
            driver.enviar("G1 X0")  # no debe darse por bueno el 'ok' viejo

    def test_error_del_robot(self):
        puerto = PuertoFalso([b"Error:Printer halted\n"])
        driver = DriverSerie("COM_FALSO", conexion=puerto, timeout_s=1)
        with self.assertRaises(ErrorComunicacion):
            driver.enviar("G1 X0")

    def test_tiempo_agotado(self):
        driver = DriverSerie("COM_FALSO", conexion=PuertoFalso(), timeout_s=0.05)
        with self.assertRaises(ErrorComunicacion):
            driver.enviar("G1 X0")

    def test_tiempo_agotado_muestra_lineas_recibidas(self):
        puerto = PuertoFalso([b"echo:Home XYZ first\n"])
        driver = DriverSerie("COM_FALSO", conexion=puerto, timeout_s=0.05)
        with self.assertRaises(ErrorComunicacion) as ctx:
            driver.enviar("G1 X0 Y0 Z0")
        self.assertIn("Home XYZ first", str(ctx.exception))

    def test_tiempo_agotado_sin_respuesta_lo_indica(self):
        driver = DriverSerie("COM_FALSO", conexion=PuertoFalso(), timeout_s=0.05)
        with self.assertRaises(ErrorComunicacion) as ctx:
            driver.enviar("G1 X0 Y0 Z0")
        self.assertIn("no envió ninguna línea", str(ctx.exception))

    def test_urgente_no_espera_respuesta(self):
        puerto = PuertoFalso()
        driver = DriverSerie("COM_FALSO", conexion=puerto, timeout_s=1)
        driver.enviar_urgente("M05")
        self.assertEqual(puerto.escrito, [b"M05\n"])

    def test_reconectar_abre_un_puerto_nuevo(self):
        viejo, nuevo = PuertoFalso(), PuertoFalso([b"ok\n"])
        driver = DriverSerie(
            "COM_FALSO", conexion=viejo, timeout_s=1, espera_arranque_s=0, fabrica=lambda: nuevo
        )
        driver.reconectar(espera_s=0)
        self.assertTrue(viejo.cerrado)
        self.assertEqual(driver.enviar("G28"), "ok")
        self.assertEqual(nuevo.escrito, [b"G28\n"])

    def test_reconectar_reintenta_hasta_que_el_puerto_vuelve(self):
        nuevo = PuertoFalso()
        intentos = []

        def fabrica():
            intentos.append(1)
            if len(intentos) < 3:
                raise ErrorComunicacion("puerto aún no disponible")
            return nuevo

        driver = DriverSerie(
            "COM_FALSO", conexion=PuertoFalso(), espera_arranque_s=0, fabrica=fabrica
        )
        driver.reconectar(espera_s=0, intentos=5, pausa_reintento_s=0)
        self.assertEqual(len(intentos), 3)

    def test_reconectar_falla_si_el_puerto_no_vuelve(self):
        def fabrica():
            raise ErrorComunicacion("sin puerto")

        driver = DriverSerie(
            "COM_FALSO", conexion=PuertoFalso(), espera_arranque_s=0, fabrica=fabrica
        )
        with self.assertRaises(ErrorComunicacion) as ctx:
            driver.reconectar(espera_s=0, intentos=2, pausa_reintento_s=0)
        self.assertIn("COM_FALSO", str(ctx.exception))

    def test_cerrar(self):
        puerto = PuertoFalso()
        DriverSerie("COM_FALSO", conexion=puerto).cerrar()
        self.assertTrue(puerto.cerrado)

    def test_sin_pyserial_da_mensaje_claro(self):
        # En este equipo pyserial puede no estar instalado: el error debe ser claro
        try:
            import serial  # noqa: F401
        except ImportError:
            with self.assertRaises(ErrorComunicacion) as ctx:
                DriverSerie("COM_FALSO")
            self.assertIn("pyserial", str(ctx.exception))
        else:
            self.skipTest("pyserial instalado")


if __name__ == "__main__":
    unittest.main()
