import contextlib
import socket
import threading
import unittest

from delta_x import ErrorComunicacion
from delta_x.drivers import DriverWifi


class RobotFalso:
    """Servidor TCP local que imita al Delta X: YesDelta, Ok + línea vacía, Unknown..."""

    def __init__(self, respuestas=None):
        self.srv = socket.socket()
        self.srv.bind(("127.0.0.1", 0))
        self.srv.listen(5)
        self.puerto = self.srv.getsockname()[1]
        self.recibido: list[str] = []
        self.respuestas = respuestas or {}
        threading.Thread(target=self._servir, daemon=True).start()

    def _servir(self):
        while True:
            try:
                c, _ = self.srv.accept()
            except OSError:
                return
            threading.Thread(target=self._atender, args=(c,), daemon=True).start()

    def _atender(self, c):
        buf = b""
        with c:
            while True:
                try:
                    d = c.recv(1024)
                except OSError:
                    return
                if not d:
                    return
                buf += d
                while b"\n" in buf:
                    linea, buf = buf.split(b"\n", 1)
                    cmd = linea.decode().strip()
                    self.recibido.append(cmd)
                    resp = self.respuestas.get(cmd)
                    if resp is None:
                        resp = (
                            b"YesDelta\r\n" if cmd == "IsDelta"
                            else b"Unknown:Gcode!\r\n" if cmd.startswith("M115")
                            else b"Ok\r\n\r\n"  # el robot real manda una línea vacía de más
                        )
                    with contextlib.suppress(OSError):
                        c.sendall(resp)

    def cerrar(self):
        with contextlib.suppress(OSError):
            self.srv.shutdown(socket.SHUT_RDWR)
        self.srv.close()


class TestDriverWifi(unittest.TestCase):
    def setUp(self):
        self.robot = RobotFalso()
        self.addCleanup(self.robot.cerrar)

    def crear(self, **kw):
        d = DriverWifi("127.0.0.1", self.robot.puerto, timeout_s=2.0, **kw)
        self.addCleanup(d.cerrar)
        return d

    def test_handshake_y_ok(self):
        d = self.crear()
        self.assertEqual(d.enviar("G90"), "Ok")
        self.assertEqual(self.robot.recibido[:2], ["IsDelta", "G90"])

    def test_la_linea_vacia_de_mas_no_desfasa_las_respuestas(self):
        # Antes (terminal con una sola lectura) cada respuesta salía desplazada una posición
        self.robot.respuestas["G93"] = b"1.00,2.00,-728.00,0.00\r\nOk\r\n\r\n"
        d = self.crear()
        for _ in range(3):
            self.assertEqual(d.enviar("G90"), "Ok")
        self.assertEqual(d.enviar("G93"), "Ok")
        self.assertEqual(d.enviar("G90"), "Ok")

    def test_unknown_falla_al_instante(self):
        d = self.crear()
        with self.assertRaisesRegex(ErrorComunicacion, "no reconoce"):
            d.enviar("M115")

    def test_error_del_robot(self):
        self.robot.respuestas["G1 X1"] = b"Error: fuera de rango\r\n"
        d = self.crear()
        with self.assertRaisesRegex(ErrorComunicacion, "fuera de rango"):
            d.enviar("G1 X1")

    def test_timeout_si_no_hay_ok(self):
        self.robot.respuestas["G4"] = b"busy\r\n"
        d = DriverWifi("127.0.0.1", self.robot.puerto, timeout_s=0.6)
        self.addCleanup(d.cerrar)
        with self.assertRaisesRegex(ErrorComunicacion, "Tiempo agotado.*busy"):
            d.enviar("G4")

    def test_urgente_no_espera_respuesta(self):
        d = self.crear()
        d.enviar_urgente("Emergency:Stop")
        d.enviar("G90")  # la respuesta al urgente no debe confundirse con este Ok
        self.assertIn("Emergency:Stop", self.robot.recibido)

    def test_no_conecta_sin_robot(self):
        r = RobotFalso()
        p = r.puerto
        r.cerrar()
        with self.assertRaisesRegex(ErrorComunicacion, "No se pudo conectar"):
            DriverWifi("127.0.0.1", p)

    def test_rechaza_un_servidor_que_no_es_delta(self):
        self.robot.respuestas["IsDelta"] = b"HTTP/1.1 400 Bad Request\r\n"
        with self.assertRaisesRegex(ErrorComunicacion, "no parece un Delta X"):
            DriverWifi("127.0.0.1", self.robot.puerto, timeout_s=0.6)

    def test_destino(self):
        d = self.crear()
        self.assertEqual(d.destino(), {"tipo": "wifi", "ip": "127.0.0.1", "puerto": self.robot.puerto})

    def test_cambiar_destino_habla_con_el_nuevo_robot(self):
        otro = RobotFalso()
        self.addCleanup(otro.cerrar)
        d = self.crear()
        d.cambiar_destino("127.0.0.1", otro.puerto)
        self.assertEqual(d.enviar("G90"), "Ok")
        self.assertIn("G90", otro.recibido)
        self.assertNotIn("G90", self.robot.recibido)
        self.assertEqual(d.destino()["puerto"], otro.puerto)

    def test_cambiar_destino_fallido_mantiene_el_anterior(self):
        muerto = RobotFalso()
        p = muerto.puerto
        muerto.cerrar()
        d = self.crear()
        with self.assertRaisesRegex(ErrorComunicacion, "Se mantiene la conexión"):
            d.cambiar_destino("127.0.0.1", p)
        self.assertEqual(d.destino()["puerto"], self.robot.puerto)
        self.assertEqual(d.enviar("G90"), "Ok")  # el robot anterior sigue funcionando

    def test_cambiar_destino_a_algo_que_no_es_delta(self):
        web = RobotFalso({"IsDelta": b"HTTP/1.1 400 Bad Request\r\n"})
        self.addCleanup(web.cerrar)
        d = self.crear()
        d._timeout_s = 0.6  # el saludo falla antes
        with self.assertRaisesRegex(ErrorComunicacion, "no parece un Delta X"):
            d.cambiar_destino("127.0.0.1", web.puerto)
        d._timeout_s = 2.0
        self.assertEqual(d.enviar("G90"), "Ok")

    def test_reconectar(self):
        d = self.crear()
        d.reconectar(espera_s=0, intentos=2, pausa_reintento_s=0)
        self.assertEqual(d.enviar("G90"), "Ok")


if __name__ == "__main__":
    unittest.main()
