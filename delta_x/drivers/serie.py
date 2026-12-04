"""Driver USB (puerto serie virtual): envía G-code línea a línea y espera 'ok'.

Al conectar el robot por USB, el sistema crea un puerto serie virtual:
    Windows: COM3, COM4...      Linux: /dev/ttyACM0 o /dev/ttyUSB0
    macOS:   /dev/tty.usbmodem...

Requiere la librería pyserial:  pip install pyserial

AJUSTAR: si tu Delta X usa otro protocolo, solo hay que reescribir esta clase;
el resto del proyecto no cambia.
"""
from __future__ import annotations

import contextlib
import time

from ..errores import ErrorComunicacion
from .base import Driver


class DriverSerie(Driver):
    def __init__(
        self,
        puerto: str,
        baudios: int = 115200,
        timeout_s: float = 30.0,
        espera_arranque_s: float = 2.0,
        conexion=None,
        verboso: bool = False,
        fabrica=None,
    ) -> None:
        """`conexion` permite inyectar un puerto ya abierto y `fabrica` una función
        que devuelve uno nuevo (ambos se usan en las pruebas).

        Con `verboso=True` se imprime todo lo enviado (>>) y recibido (<<).
        """
        self.verboso = verboso
        self._puerto = puerto
        self._baudios = baudios
        self._timeout_s = timeout_s
        self._espera_arranque_s = espera_arranque_s
        self._fabrica = fabrica
        if conexion is None:
            conexion = self._abrir_puerto()
            # Muchas placas se reinician al abrir el puerto USB: esperar el arranque
            time.sleep(espera_arranque_s)
        self._ser = conexion
        self._ser.reset_input_buffer()  # descartar el mensaje de arranque del firmware

    def _abrir_puerto(self):
        if self._fabrica is not None:
            return self._fabrica()
        try:
            import serial  # pyserial
        except ImportError as exc:
            raise ErrorComunicacion(
                "Falta la librería pyserial. Instálala con: pip install pyserial"
            ) from exc
        try:
            return serial.Serial(
                self._puerto, self._baudios, timeout=0.5, write_timeout=self._timeout_s
            )
        except OSError as exc:  # SerialException hereda de OSError
            raise ErrorComunicacion(
                f"No se pudo abrir el puerto {self._puerto}: {exc}"
            ) from exc

    def enviar(self, comando: str) -> str:
        limite = time.monotonic() + self._timeout_s
        recibidas: list[str] = []
        try:
            # Descartar respuestas viejas (p. ej. de comandos urgentes): el envío es
            # síncrono, así que todo lo que haya ahora en el buffer ya no corresponde
            # a este comando.
            self._ser.reset_input_buffer()
            self._ser.write((comando.strip() + "\n").encode("ascii"))
            if self.verboso:
                print(f"[USB] >> {comando}")
            while time.monotonic() < limite:
                linea = self._ser.readline().decode("ascii", errors="replace").strip()
                if not linea:
                    continue
                if self.verboso:
                    print(f"[USB] << {linea}")
                minusculas = linea.lower()
                if minusculas.startswith("ok"):
                    return linea
                if minusculas.startswith("unknown"):
                    raise ErrorComunicacion(
                        f"El robot no reconoce el comando '{comando}' (respondió: {linea})"
                    )
                if minusculas.startswith("error"):
                    raise ErrorComunicacion(f"El robot respondió: {linea}")
                # Otras líneas (echo:, busy:...) se ignoran y se sigue esperando
                recibidas.append(linea)
        except OSError as exc:
            raise ErrorComunicacion(f"Fallo de comunicación USB: {exc}") from exc

        if recibidas:
            detalle = "Líneas recibidas sin 'ok': " + " | ".join(recibidas[-5:])
        else:
            detalle = "El robot no envió ninguna línea."
        raise ErrorComunicacion(
            f"Tiempo agotado ({self._timeout_s:g} s) esperando 'ok' tras '{comando}'. {detalle}"
        )

    def consultar(self, comando: str) -> str:
        """Como `enviar`, pero devuelve la primera línea de datos (G93 no responde 'Ok')."""
        limite = time.monotonic() + self._timeout_s
        try:
            self._ser.reset_input_buffer()
            self._ser.write((comando.strip() + "\n").encode("ascii"))
            while time.monotonic() < limite:
                linea = self._ser.readline().decode("ascii", errors="replace").strip()
                if not linea:
                    continue
                minusculas = linea.lower()
                if minusculas.startswith(("unknown", "error")):
                    raise ErrorComunicacion(f"El robot respondió a '{comando}': {linea}")
                if minusculas.startswith("ok"):
                    continue
                return linea
        except OSError as exc:
            raise ErrorComunicacion(f"Fallo de comunicación USB: {exc}") from exc
        raise ErrorComunicacion(f"Tiempo agotado ({self._timeout_s:g} s) esperando respuesta a '{comando}'")

    def destino(self) -> dict:
        return {"tipo": "usb", "puerto": self._puerto}

    def enviar_urgente(self, comando: str) -> None:
        # No espera respuesta ni toma ningún cerrojo
        self._ser.write((comando.strip() + "\n").encode("ascii"))

    def reconectar(
        self, espera_s: float = 3.0, intentos: int = 15, pausa_reintento_s: float = 1.0
    ) -> None:
        """Cierra y vuelve a abrir el puerto.

        Hace falta tras 'Emergency:Reset': el robot se reinicia y su USB se
        desconecta unos segundos (el puerto antiguo deja de ser válido).
        """
        self.cerrar()
        time.sleep(espera_s)
        ultimo_error: ErrorComunicacion | None = None
        for _ in range(intentos):
            try:
                self._ser = self._abrir_puerto()
            except ErrorComunicacion as exc:
                ultimo_error = exc
                time.sleep(pausa_reintento_s)
                continue
            time.sleep(self._espera_arranque_s)
            self._ser.reset_input_buffer()
            if self.verboso:
                print(f"[USB] reconectado a {self._puerto}")
            return
        raise ErrorComunicacion(
            f"No se pudo reconectar con {self._puerto} tras el reinicio: {ultimo_error}. "
            "Comprueba en el Administrador de dispositivos que el puerto COM no ha cambiado."
        )

    def cerrar(self) -> None:
        with contextlib.suppress(OSError):
            self._ser.close()
