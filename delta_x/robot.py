"""Clase principal de control del robot Delta X.

Funciones públicas:
    ir_a_posicion(x, y)       succionar()            dejar_de_succionar()
    ir_a_pos_ini()            establecer_pos_ini()   mostrar_pos_ini()
    parar_todo()              (extras) inicializar(), homing(), rearmar()
"""
from __future__ import annotations

import contextlib
import threading
import time
from dataclasses import replace

from .almacen_pos import AlmacenPosicion, Posicion
from .config import Config
from .drivers.base import Driver
from .errores import ErrorComunicacion, ErrorFueraDeRango, ErrorParadaActiva, ErrorRobot


class RobotDeltaX:
    def __init__(
        self,
        driver: Driver,
        config: Config | None = None,
        almacen: AlmacenPosicion | None = None,
    ) -> None:
        self.cfg = config or Config()
        self._driver = driver
        self._almacen = almacen or AlmacenPosicion(
            self.cfg.archivo_pos_ini, self.cfg.pos_ini_defecto
        )
        self._cerrojo = threading.Lock()
        self._parado = False
        self._succionando = False
        self._pos_ini: Posicion = self._almacen.cargar()
        self._pos_actual: Posicion | None = None

    # ----- estado (solo lectura) ----------------------------------------------
    @property
    def succionando(self) -> bool:
        return self._succionando

    @property
    def pos_actual(self) -> Posicion | None:
        return self._pos_actual

    @property
    def pos_ini(self) -> Posicion:
        return self._pos_ini

    @property
    def parado(self) -> bool:
        return self._parado

    # ----- utilidades internas -------------------------------------------------
    def _validar(self, x: float, y: float, z: float) -> None:
        for nombre, valor, (mn, mx) in (
            ("X", x, self.cfg.limite_x),
            ("Y", y, self.cfg.limite_y),
            ("Z", z, self.cfg.limite_z),
        ):
            if not mn <= valor <= mx:
                raise ErrorFueraDeRango(
                    f"{nombre}={valor} fuera del rango seguro [{mn}, {mx}]"
                )

    def actualizar_alturas(self, **alturas: float) -> None:
        """Cambia z_seguro, z_trabajo, z_recoger y/o z_soltar (en memoria; el servidor las guarda).

        Cada Z debe estar dentro de `limite_z`, y las de recogida y dejada no pueden quedar por
        encima de la Z segura (el robot subiría en vez de bajar). Si algo falla no se cambia nada.
        """
        validas = {"z_seguro", "z_trabajo", "z_recoger", "z_soltar"}
        if (extra := set(alturas) - validas):
            raise ErrorRobot(f"Altura desconocida: {', '.join(sorted(extra))}")
        with self._cerrojo:
            nueva: Config = replace(self.cfg, **alturas)  # type: ignore[arg-type]
            zmin, zmax = nueva.limite_z
            for nombre in sorted(validas):
                valor = getattr(nueva, nombre)
                if not zmin <= valor <= zmax:
                    raise ErrorFueraDeRango(f"{nombre}={valor} fuera del rango seguro [{zmin}, {zmax}]")
            for nombre in ("z_recoger", "z_soltar"):
                if getattr(nueva, nombre) > nueva.z_seguro:
                    raise ErrorFueraDeRango(
                        f"{nombre}={getattr(nueva, nombre)} está por encima de la Z segura ({nueva.z_seguro})"
                    )
            self.cfg = nueva

    def destino(self) -> dict:
        """Con qué está conectado el robot (tipo, ip, puerto)."""
        return self._driver.destino()

    def cambiar_conexion(self, host: str, puerto: int) -> None:
        """Cambia la IP/puerto del robot y reconecta. Falla (ErrorRobot) si el driver no es de red."""
        with self._cerrojo:
            try:
                self._driver.cambiar_destino(host, puerto)
            except NotImplementedError as exc:
                raise ErrorRobot("Este robot está conectado por USB: no tiene IP que cambiar") from exc
            self.cfg = replace(self.cfg, ip_robot=host, puerto_tcp=puerto)
            self._pos_actual = None

    def _comprobar_activo(self) -> None:
        if self._parado:
            raise ErrorParadaActiva(
                "Robot detenido por parar_todo(). Usa rearmar() antes de seguir."
            )

    def _mover(self, x: float, y: float, z: float) -> None:
        self._validar(x, y, z)
        w = f" W{self.cfg.w_fijo:.2f}" if self.cfg.w_fijo is not None else ""
        with self._cerrojo:
            self._comprobar_activo()
            self._driver.enviar("G90")  # coordenadas absolutas
            # El robot responde 'Ok' al LLEGAR, así que enviar() ya espera el movimiento
            self._driver.enviar(
                f"G1 X{x:.2f} Y{y:.2f} Z{z:.2f}{w} F{self.cfg.velocidad:.0f}"
            )
            self._pos_actual = (x, y, z)
            if self.cfg.espera_tras_mover_s > 0:
                time.sleep(self.cfg.espera_tras_mover_s)

    # ----- funciones públicas ----------------------------------------------------
    def ir_a_posicion(self, x: float, y: float, z: float | None = None) -> None:
        """Va a (x, y). Si no se indica z, usa cfg.z_trabajo."""
        self._mover(x, y, self.cfg.z_trabajo if z is None else z)

    def succionar(self) -> None:
        """Apaga el soplo (por seguridad), enciende el vacío y espera el agarre."""
        with self._cerrojo:
            self._comprobar_activo()
            if self.cfg.cmd_soplo_off:
                self._driver.enviar(self.cfg.cmd_soplo_off)
            self._driver.enviar(self.cfg.cmd_succionar)
            self._succionando = True
            if self.cfg.espera_tras_succionar_s > 0:
                time.sleep(self.cfg.espera_tras_succionar_s)

    def dejar_de_succionar(self) -> None:
        """Apaga el vacío y, si hay soplo configurado, da un soplo breve para
        despegar la anchoa."""
        with self._cerrojo:
            self._comprobar_activo()
            self._driver.enviar(self.cfg.cmd_soltar)
            self._succionando = False
            if self.cfg.cmd_soplo_on:
                self._driver.enviar(self.cfg.cmd_soplo_on)
                try:
                    if self.cfg.espera_soplo_s > 0:
                        time.sleep(self.cfg.espera_soplo_s)
                finally:
                    if self.cfg.cmd_soplo_off:
                        self._driver.enviar(self.cfg.cmd_soplo_off)

    def ir_a_pos_ini(self) -> None:
        self._mover(*self._pos_ini)

    def establecer_pos_ini(self, x: float, y: float, z: float) -> None:
        self._validar(x, y, z)
        self._pos_ini = (x, y, z)
        self._almacen.guardar(self._pos_ini)

    def mostrar_pos_ini(self) -> Posicion:
        x, y, z = self._pos_ini
        print(f"pos_ini = (x={x}, y={y}, z={z})")
        return self._pos_ini

    def leer_posicion(self, esperar: bool = True) -> tuple[float, float, float, float]:
        """Pregunta al robot su posición real (G93): devuelve (x, y, z, w).

        Con `esperar=False` lanza ErrorRobot si el robot está ocupado con otra orden, en vez de
        quedarse esperando detrás de ella.
        """
        if not self._cerrojo.acquire(blocking=esperar):
            raise ErrorRobot("El robot está ocupado con otra orden")
        try:
            self._comprobar_activo()
            linea = self._driver.consultar("G93")
        finally:
            self._cerrojo.release()
        try:
            x, y, z, w = (float(v) for v in linea.split(","))
        except ValueError as exc:
            raise ErrorComunicacion(f"Respuesta inesperada a G93: {linea!r}") from exc
        return x, y, z, w

    def validar_posicion(self, x: float, y: float, z: float) -> None:
        """Lanza ErrorFueraDeRango si (x, y, z) no está en el rango seguro (no mueve nada)."""
        self._validar(x, y, z)

    def apagar_salidas(self) -> None:
        """Apaga vacío y soplo sin esperar ni tomar el cerrojo (para errores y paradas)."""
        for cmd in (self.cfg.cmd_soltar, self.cfg.cmd_soplo_off):
            if not cmd:
                continue
            with contextlib.suppress(OSError):  # el controlador puede no responder
                self._driver.enviar_urgente(cmd)
        self._succionando = False

    def parar_todo(self) -> None:
        """Parada: bloquea nuevas órdenes, envía la señal de emergencia
        (cmd_parada) y apaga el vacío y el soplo.

        No espera al cerrojo, para no quedar bloqueada detrás de un movimiento
        en curso, y puede llamarse desde otro hilo.

        La parada usa la señal "Emergency:Stop" del firmware. El botón físico de
        emergencia sigue siendo el corte definitivo.
        """
        self._parado = True
        try:
            if self.cfg.cmd_parada:
                self._driver.enviar_urgente(self.cfg.cmd_parada)
        finally:
            self.apagar_salidas()

    # ----- extras ----------------------------------------------------------------
    def inicializar(self) -> None:
        """Prepara el robot al empezar: envía cmd_efector si está configurado
        (por defecto no envía nada). No mueve el robot."""
        if self.cfg.cmd_efector:
            with self._cerrojo:
                self._comprobar_activo()
                self._driver.enviar(self.cfg.cmd_efector)

    def homing(self) -> None:
        """Lleva el robot a su posición de referencia (¡el robot se mueve!)."""
        with self._cerrojo:
            self._comprobar_activo()
            self._driver.enviar(self.cfg.cmd_homing)
            self._pos_actual = None  # la posición exacta la determina el firmware

    def rearmar(self) -> None:
        """Tras parar_todo(): reinicia el robot (cmd_rearmar) y permite operar de nuevo.

        El Reset reinicia el robot y su USB se desconecta unos segundos, así que
        se reconecta el puerto. Después hay que hacer homing() antes de mover.
        """
        if self.cfg.cmd_rearmar:
            self._driver.enviar_urgente(self.cfg.cmd_rearmar)
            # El Reset reinicia el robot y su USB se desconecta unos segundos
            self._driver.reconectar()
        self._parado = False
        self._pos_actual = None  # la posición ya no es fiable

    def cerrar(self) -> None:
        self._driver.cerrar()
