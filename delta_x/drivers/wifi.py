"""Driver WiFi/red: envía G-code por TCP al robot y espera 'Ok'.

Comprobado en un Delta X 2 (módulo de red del robot, puerto 12345): habla el mismo protocolo que
por USB (`IsDelta` -> `YesDelta`, líneas terminadas en `\\n`, `Ok` al terminar cada comando),
pero cada respuesta llega con una línea vacía de más. Por eso se lee por líneas, se descartan las
vacías y, antes de cada envío, se tira lo que haya pendiente en el socket.
"""
from __future__ import annotations

import contextlib
import socket
import time

from ..errores import ErrorComunicacion
from .base import Driver


class DriverWifi(Driver):
    def __init__(
        self,
        host: str,
        puerto: int = 12345,
        timeout_s: float = 30.0,
        conexion=None,
        verboso: bool = False,
        fabrica=None,
        comprobar_robot: bool = True,
    ) -> None:
        """`conexion`/`fabrica` permiten inyectar un socket (pruebas).

        Con `comprobar_robot=True` se envía `IsDelta` al conectar y se exige `YesDelta`.
        """
        self.verboso = verboso
        self._host = host
        self._puerto = puerto
        self._timeout_s = timeout_s
        self._fabrica = fabrica
        self._comprobar = comprobar_robot
        self._buf = b""
        self._sock = conexion if conexion is not None else self._conectar()

    # ----- conexión -------------------------------------------------------------------
    def _conectar(self):
        try:
            if self._fabrica is not None:
                sock = self._fabrica()
            else:
                sock = socket.create_connection((self._host, self._puerto), timeout=5.0)
        except OSError as exc:
            raise ErrorComunicacion(
                f"No se pudo conectar con el robot en {self._host}:{self._puerto}: {exc}"
            ) from exc
        sock.settimeout(0.5)
        self._buf = b""
        self._sock = sock
        if self._comprobar:
            try:
                self._enviar_bytes("IsDelta")
                if not self._esperar(lambda linea: "yesdelta" in linea.lower(), min(5.0, self._timeout_s)):
                    raise ErrorComunicacion(
                        f"{self._host}:{self._puerto} no contestó 'YesDelta': no parece un Delta X"
                    )
            except (OSError, ErrorComunicacion):
                with contextlib.suppress(OSError):
                    sock.close()
                raise
        return sock

    def _enviar_bytes(self, texto: str) -> None:
        self._sock.sendall((texto.strip() + "\n").encode("ascii"))

    def _descartar_pendiente(self) -> None:
        """Tira lo que haya ya recibido: pertenece a comandos anteriores."""
        self._buf = b""
        self._sock.settimeout(0.0)
        try:
            while self._sock.recv(4096):
                pass
        except (BlockingIOError, TimeoutError):
            pass
        finally:
            self._sock.settimeout(0.5)

    def _leer_linea(self, limite: float) -> str | None:
        """Devuelve la siguiente línea no vacía, o None si se acaba el tiempo."""
        while time.monotonic() < limite:
            while b"\n" in self._buf:
                bruta, self._buf = self._buf.split(b"\n", 1)
                linea = bruta.decode("ascii", errors="replace").strip()
                if linea:
                    return linea
            try:
                trozo = self._sock.recv(4096)
            except TimeoutError:
                continue
            if not trozo:
                raise ErrorComunicacion("El robot cerró la conexión")
            self._buf += trozo
        return None

    def _esperar(self, condicion, timeout_s: float) -> bool:
        limite = time.monotonic() + timeout_s
        while (linea := self._leer_linea(limite)) is not None:
            if condicion(linea):
                return True
        return False

    # ----- Driver ---------------------------------------------------------------------
    def enviar(self, comando: str) -> str:
        limite = time.monotonic() + self._timeout_s
        recibidas: list[str] = []
        try:
            self._descartar_pendiente()
            self._enviar_bytes(comando)
            if self.verboso:
                print(f"[WIFI] >> {comando}")
            while (linea := self._leer_linea(limite)) is not None:
                if self.verboso:
                    print(f"[WIFI] << {linea}")
                minusculas = linea.lower()
                if minusculas.startswith("ok"):
                    return linea
                if minusculas.startswith("unknown"):
                    raise ErrorComunicacion(
                        f"El robot no reconoce el comando '{comando}' (respondió: {linea})"
                    )
                if minusculas.startswith("error"):
                    raise ErrorComunicacion(f"El robot respondió: {linea}")
                recibidas.append(linea)
        except OSError as exc:
            raise ErrorComunicacion(f"Fallo de comunicación WiFi: {exc}") from exc

        detalle = (
            "Líneas recibidas sin 'Ok': " + " | ".join(recibidas[-5:])
            if recibidas
            else "El robot no envió ninguna línea."
        )
        raise ErrorComunicacion(
            f"Tiempo agotado ({self._timeout_s:g} s) esperando 'Ok' tras '{comando}'. {detalle}"
        )

    def consultar(self, comando: str) -> str:
        """Como `enviar`, pero devuelve la primera línea de datos (G93 no responde 'Ok')."""
        limite = time.monotonic() + self._timeout_s
        try:
            self._descartar_pendiente()
            self._enviar_bytes(comando)
            while (linea := self._leer_linea(limite)) is not None:
                if self.verboso:
                    print(f"[WIFI] << {linea}")
                minusculas = linea.lower()
                if minusculas.startswith(("unknown", "error")):
                    raise ErrorComunicacion(f"El robot respondió a '{comando}': {linea}")
                if minusculas.startswith("ok"):
                    continue
                return linea
        except OSError as exc:
            raise ErrorComunicacion(f"Fallo de comunicación WiFi: {exc}") from exc
        raise ErrorComunicacion(f"Tiempo agotado ({self._timeout_s:g} s) esperando respuesta a '{comando}'")

    def destino(self) -> dict:
        return {"tipo": "wifi", "ip": self._host, "puerto": self._puerto}

    def cambiar_destino(self, host: str, puerto: int) -> None:
        """Cierra la conexión y abre otra con el robot en `host:puerto` (comprobando `YesDelta`).

        Si no se puede, vuelve a conectar con el destino anterior y lanza ErrorComunicacion.
        """
        anterior = (self._host, self._puerto)
        self.cerrar()
        self._host, self._puerto = host, puerto
        try:
            self._sock = self._conectar()
        except ErrorComunicacion as exc:
            self._host, self._puerto = anterior
            try:
                self._sock = self._conectar()
            except ErrorComunicacion:
                raise exc from None  # tampoco con el anterior: se informa del fallo nuevo
            raise ErrorComunicacion(f"{exc}. Se mantiene la conexión con {anterior[0]}:{anterior[1]}") from exc

    def enviar_urgente(self, comando: str) -> None:
        # Sin esperar respuesta y sin tomar ningún cerrojo
        self._enviar_bytes(comando)

    def reconectar(
        self, espera_s: float = 3.0, intentos: int = 15, pausa_reintento_s: float = 1.0
    ) -> None:
        """Cierra y vuelve a abrir la conexión (p. ej. tras 'Emergency:Reset')."""
        self.cerrar()
        time.sleep(espera_s)
        ultimo: ErrorComunicacion | None = None
        for _ in range(intentos):
            try:
                self._sock = self._conectar()
            except ErrorComunicacion as exc:
                ultimo = exc
                time.sleep(pausa_reintento_s)
                continue
            if self.verboso:
                print(f"[WIFI] reconectado a {self._host}:{self._puerto}")
            return
        raise ErrorComunicacion(
            f"No se pudo reconectar con {self._host}:{self._puerto} tras el reinicio: {ultimo}"
        )

    def cerrar(self) -> None:
        with contextlib.suppress(OSError):
            self._sock.close()
