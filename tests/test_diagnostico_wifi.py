import contextlib
import socket
import sys
import threading
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

import diagnostico_wifi as dw  # noqa: E402


class ServidorFalso:
    """Servidor TCP local que contesta YesDelta a IsDelta."""

    def __init__(self, respuesta=b"YesDelta\r\n"):
        self.srv = socket.socket()
        self.srv.bind(("127.0.0.1", 0))
        self.srv.listen(5)
        self.puerto = self.srv.getsockname()[1]
        self.respuesta = respuesta
        threading.Thread(target=self._servir, daemon=True).start()

    def _servir(self):
        while True:
            try:
                c, _ = self.srv.accept()
            except OSError:
                return
            with c:
                c.settimeout(1)
                try:
                    if c.recv(100).startswith(b"IsDelta"):
                        c.sendall(self.respuesta)
                except OSError:
                    pass

    def cerrar(self):
        # shutdown desbloquea el accept() del hilo; sin él el puerto sigue abierto en Linux
        with contextlib.suppress(OSError):
            self.srv.shutdown(socket.SHUT_RDWR)
        self.srv.close()


class TestDiagnosticoWifi(unittest.TestCase):
    def setUp(self):
        self.srv = ServidorFalso()
        self.addCleanup(self.srv.cerrar)

    def test_puerto_abierto_y_cerrado(self):
        self.assertTrue(dw.puerto_abierto("127.0.0.1", self.srv.puerto))
        cerrado = ServidorFalso()
        p = cerrado.puerto
        cerrado.cerrar()
        self.assertFalse(dw.puerto_abierto("127.0.0.1", p))

    def test_handshake(self):
        self.assertEqual(dw.probar_handshake("127.0.0.1", self.srv.puerto), "YesDelta")

    def test_escanear_encuentra_el_puerto(self):
        res = dw.escanear("127.0.0.1", (self.srv.puerto,))
        self.assertEqual(res, [(self.srv.puerto, "YesDelta")])

    def test_handshake_sin_servidor_devuelve_vacio(self):
        s = ServidorFalso()
        p = s.puerto
        s.cerrar()
        self.assertEqual(dw.probar_handshake("127.0.0.1", p, 0.3), "")


if __name__ == "__main__":
    unittest.main()
