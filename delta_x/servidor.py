"""API HTTP (Flask) para controlar el robot desde otra aplicación (p. ej. la app Android).

Todas las respuestas son JSON:  {"ok": true, ...}  o  {"ok": false, "error": "...", "codigo": "..."}

    GET  /api/salud                 comprobar que el servidor responde (sin token)
    GET  /api/configuracion         límites, alturas Z, conexión con el robot y valores por defecto del ciclo
    PUT  /api/configuracion         {"z_seguro","z_trabajo","z_recoger","z_soltar"} (cualquiera de ellas)
    PUT  /api/robot/conexion        {"ip":"192.168.101.112","puerto":12345} cambia la IP del robot y reconecta
    GET  /api/estado                estado del robot y del ciclo (sondeo rápido, no habla con el robot)
    GET  /api/posicion              posición real del robot (G93); 409 si está ocupado
    POST /api/mover                 {"x":..,"y":..,"z":..(opcional)}
    POST /api/succionar
    POST /api/soltar                dejar de succionar (apaga el vacío y da un soplo breve)
    GET  /api/pos_ini               ver la posición inicial
    PUT  /api/pos_ini               {"x":..,"y":..,"z":..} fijar la posición inicial
    POST /api/pos_ini/ir            ir a la posición inicial
    POST /api/homing
    POST /api/parar                 parada inmediata (sin token y sin esperar a ninguna otra orden)
    POST /api/rearmar               reiniciar el robot tras una parada (después, homing)
    POST /api/ciclo                 {"recoger":{"x","y"},"soltar":{"x","y"},"cantidad","paso_x","z_recoger","z_soltar"}
    GET  /api/ciclo                 estado y progreso del ciclo
    POST /api/ciclo/cancelar        igual que parar

Códigos HTTP: 400 datos inválidos · 401 token · 409 ocupado/parado · 422 fuera de rango · 503 sin
comunicación con el robot · 500 error inesperado.

Seguridad: si se define un token, todas las rutas lo exigen en la cabecera `X-Token`, salvo /api/salud y
/api/parar (parar es siempre seguro). Aun así, usa esta API solo en una red de confianza.
"""
from __future__ import annotations

import hmac
import ipaddress
import math
import re
import threading
from typing import Any

from flask import Flask, jsonify, request

from . import __version__
from .ajustes import AlmacenAjustes
from .ciclo import ciclo_anchoas, puntos_del_ciclo
from .errores import ErrorComunicacion, ErrorFueraDeRango, ErrorParadaActiva, ErrorRobot
from .robot import RobotDeltaX


class ErrorPeticion(Exception):
    """Datos de entrada inválidos (HTTP 400)."""


class EstadoCiclo:
    """Estado del ciclo que corre en segundo plano (acceso protegido por un cerrojo)."""

    def __init__(self) -> None:
        self._cerrojo = threading.Lock()
        self.estado = "inactivo"  # inactivo | en_curso | terminado | cancelado | error
        self.hechas = 0
        self.total = 0
        self.mensaje = ""
        self.hilo: threading.Thread | None = None

    def instantanea(self) -> dict[str, Any]:
        with self._cerrojo:
            return {
                "estado": self.estado,
                "hechas": self.hechas,
                "total": self.total,
                "mensaje": self.mensaje,
            }

    def actualizar(self, **campos: Any) -> None:
        with self._cerrojo:
            for k, v in campos.items():
                setattr(self, k, v)

    def reservar(self, total: int) -> bool:
        """Marca el ciclo como en curso; False si ya había uno (comprobación atómica)."""
        with self._cerrojo:
            if self.estado == "en_curso":
                return False
            self.estado, self.hechas, self.total, self.mensaje = "en_curso", 0, total, ""
            return True

    @property
    def activo(self) -> bool:
        with self._cerrojo:
            return self.estado == "en_curso"


def _numero(datos: dict, clave: str, obligatorio: bool = True) -> float | None:
    if clave not in datos or datos[clave] is None:
        if obligatorio:
            raise ErrorPeticion(f"Falta '{clave}'")
        return None
    valor = datos[clave]
    if isinstance(valor, bool) or not isinstance(valor, int | float):
        raise ErrorPeticion(f"'{clave}' debe ser un número")
    if not math.isfinite(valor):
        raise ErrorPeticion(f"'{clave}' no es un número válido")
    return float(valor)


def _punto(datos: dict, clave: str) -> tuple[float, float]:
    sub = datos.get(clave)
    if not isinstance(sub, dict):
        raise ErrorPeticion(f"Falta '{clave}' con x e y")
    return _numero(sub, "x"), _numero(sub, "y")  # type: ignore[return-value]


_NOMBRE_HOST = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9.-]{0,251}[A-Za-z0-9])?$")


def _host(datos: dict, clave: str) -> str:
    """IP (v4/v6) o nombre de equipo válido; nada de URLs, espacios ni caracteres raros."""
    valor = datos.get(clave)
    if not isinstance(valor, str) or not valor.strip():
        raise ErrorPeticion(f"Falta '{clave}'")
    valor = valor.strip()
    try:
        return str(ipaddress.ip_address(valor))
    except ValueError:
        pass
    if re.fullmatch(r"[0-9.]+", valor) or not _NOMBRE_HOST.match(valor):
        raise ErrorPeticion(f"'{clave}' no es una IP ni un nombre de equipo válido")
    return valor


def _json(datos: dict | None = None, codigo: int = 200):
    cuerpo: dict[str, Any] = {"ok": True}
    if datos:
        cuerpo.update(datos)
    return jsonify(cuerpo), codigo


def _error(mensaje: str, codigo_http: int, codigo: str):
    return jsonify({"ok": False, "error": mensaje, "codigo": codigo}), codigo_http


def _pos(p: tuple[float, ...] | None) -> dict[str, float] | None:
    return None if p is None else {"x": p[0], "y": p[1], "z": p[2]}


def crear_app(
    robot: RobotDeltaX,
    token: str | None = None,
    almacen: AlmacenAjustes | None = None,
) -> Flask:
    """`almacen`: dónde guardar los ajustes cambiados desde la app (por defecto, `cfg.archivo_ajustes`)."""
    app = Flask(__name__)
    app.json.ensure_ascii = False  # type: ignore[attr-defined]  # tildes legibles
    ciclo = EstadoCiclo()
    almacen = almacen or AlmacenAjustes(robot.cfg.archivo_ajustes)

    # ----- seguridad y errores -------------------------------------------------------
    @app.before_request
    def comprobar_token():
        if not token or request.path in ("/api/salud", "/api/parar"):
            return None
        enviado = request.headers.get("X-Token", "")
        if not hmac.compare_digest(enviado.encode(), token.encode()):
            return _error("Token incorrecto o ausente", 401, "no_autorizado")
        return None

    @app.errorhandler(ErrorPeticion)
    def _e_peticion(exc):
        return _error(str(exc), 400, "peticion_invalida")

    @app.errorhandler(ErrorFueraDeRango)
    def _e_rango(exc):
        return _error(str(exc), 422, "fuera_de_rango")

    @app.errorhandler(ErrorParadaActiva)
    def _e_parado(exc):
        return _error(str(exc), 409, "parado")

    @app.errorhandler(ErrorComunicacion)
    def _e_comunicacion(exc):
        return _error(str(exc), 503, "sin_comunicacion")

    @app.errorhandler(ErrorRobot)
    def _e_robot(exc):
        return _error(str(exc), 409, "ocupado")

    @app.errorhandler(404)
    def _e_404(_exc):
        return _error("Ruta no encontrada", 404, "no_encontrada")

    @app.errorhandler(405)
    def _e_405(_exc):
        return _error("Método no permitido", 405, "metodo_no_permitido")

    @app.errorhandler(Exception)
    def _e_inesperado(exc):
        app.logger.exception("Error inesperado")
        return _error(f"Error inesperado: {exc}", 500, "error_interno")

    def _cuerpo() -> dict:
        datos = request.get_json(silent=True)
        if not isinstance(datos, dict):
            raise ErrorPeticion("El cuerpo debe ser un JSON (objeto)")
        return datos

    def _sin_ciclo() -> None:
        if ciclo.activo:
            raise ErrorRobot("Hay un ciclo en curso: espera a que termine o pulsa parar")

    # ----- información -----------------------------------------------------------------
    @app.get("/api/salud")
    def salud():
        return _json({"version": __version__})

    def _configuracion() -> dict:
        cfg = robot.cfg  # se relee en cada petición: las alturas pueden cambiar desde la app
        destino = robot.destino()
        return {
            "limites": {
                "x": list(cfg.limite_x),
                "y": list(cfg.limite_y),
                "z": list(cfg.limite_z),
            },
            "z_seguro": cfg.z_seguro,
            "z_trabajo": cfg.z_trabajo,
            "velocidad": cfg.velocidad,
            "robot": {**destino, "editable": destino.get("tipo") in ("wifi", "simulado")},
            "ciclo": {
                "recoger": {"x": cfg.pos_recoger[0], "y": cfg.pos_recoger[1]},
                "soltar": {"x": cfg.pos_soltar[0], "y": cfg.pos_soltar[1]},
                "cantidad": cfg.cantidad,
                "paso_x": cfg.paso_x,
                "z_recoger": cfg.z_recoger,
                "z_soltar": cfg.z_soltar,
            },
        }

    @app.get("/api/configuracion")
    def configuracion():
        return _json(_configuracion())

    @app.put("/api/configuracion")
    def cambiar_configuracion():
        datos = _cuerpo()
        alturas = {
            clave: valor
            for clave in ("z_seguro", "z_trabajo", "z_recoger", "z_soltar")
            if (valor := _numero(datos, clave, False)) is not None
        }
        if not alturas:
            raise ErrorPeticion("Indica al menos una de: z_seguro, z_trabajo, z_recoger, z_soltar")
        _sin_ciclo()
        robot.actualizar_alturas(**alturas)  # valida todo antes de cambiar nada
        almacen.actualizar(**alturas)
        return _json(_configuracion())

    @app.put("/api/robot/conexion")
    def cambiar_conexion():
        datos = _cuerpo()
        host = _host(datos, "ip")
        puerto_f = _numero(datos, "puerto", False)
        puerto = robot.cfg.puerto_tcp if puerto_f is None else puerto_f
        if puerto != int(puerto) or not 1 <= puerto <= 65535:
            raise ErrorPeticion("'puerto' debe ser un entero entre 1 y 65535")
        _sin_ciclo()
        robot.cambiar_conexion(host, int(puerto))
        almacen.actualizar(ip_robot=host, puerto_tcp=int(puerto))
        return _json(_configuracion())

    @app.get("/api/estado")
    def estado():
        # No habla con el robot: se puede sondear a menudo sin interferir con un movimiento
        return _json(
            {
                "parado": robot.parado,
                "succionando": robot.succionando,
                "pos_actual": _pos(robot.pos_actual),
                "pos_ini": _pos(robot.pos_ini),
                "ciclo": ciclo.instantanea(),
            }
        )

    @app.get("/api/posicion")
    def posicion():
        x, y, z, w = robot.leer_posicion(esperar=False)
        return _json({"posicion": {"x": x, "y": y, "z": z, "w": w}})

    # ----- órdenes manuales ------------------------------------------------------------
    @app.post("/api/mover")
    def mover():
        datos = _cuerpo()
        x, y, z = _numero(datos, "x"), _numero(datos, "y"), _numero(datos, "z", False)
        _sin_ciclo()
        robot.ir_a_posicion(x, y, z)  # type: ignore[arg-type]
        return _json({"pos_actual": _pos(robot.pos_actual)})

    @app.post("/api/succionar")
    def succionar():
        _sin_ciclo()
        robot.succionar()
        return _json({"succionando": robot.succionando})

    @app.post("/api/soltar")
    def soltar():
        _sin_ciclo()
        robot.dejar_de_succionar()
        return _json({"succionando": robot.succionando})

    @app.get("/api/pos_ini")
    def ver_pos_ini():
        return _json({"pos_ini": _pos(robot.pos_ini)})

    @app.put("/api/pos_ini")
    def fijar_pos_ini():
        datos = _cuerpo()
        robot.establecer_pos_ini(_numero(datos, "x"), _numero(datos, "y"), _numero(datos, "z"))  # type: ignore[arg-type]
        return _json({"pos_ini": _pos(robot.pos_ini)})

    @app.post("/api/pos_ini/ir")
    def ir_pos_ini():
        _sin_ciclo()
        robot.ir_a_pos_ini()
        return _json({"pos_actual": _pos(robot.pos_actual)})

    @app.post("/api/homing")
    def homing():
        _sin_ciclo()
        robot.homing()
        return _json()

    @app.post("/api/parar")
    def parar():
        robot.parar_todo()  # no espera a ninguna otra orden
        return _json({"parado": True})

    @app.post("/api/rearmar")
    def rearmar():
        _sin_ciclo()
        robot.rearmar()
        return _json({"parado": robot.parado, "aviso": "Haz homing antes de mover"})

    # ----- ciclo de anchoas ------------------------------------------------------------
    @app.get("/api/ciclo")
    def ver_ciclo():
        return _json({"ciclo": ciclo.instantanea()})

    @app.post("/api/ciclo")
    def iniciar_ciclo():
        datos = _cuerpo()
        recoger, soltar = _punto(datos, "recoger"), _punto(datos, "soltar")
        cantidad_f = _numero(datos, "cantidad")
        if cantidad_f is None or cantidad_f != int(cantidad_f) or not 1 <= cantidad_f <= 200:
            raise ErrorPeticion("'cantidad' debe ser un entero entre 1 y 200")
        cantidad = int(cantidad_f)
        paso_x = _numero(datos, "paso_x", False) or 0.0
        z_rec = _numero(datos, "z_recoger")
        z_sol = _numero(datos, "z_soltar")

        # Validar TODO el recorrido antes de empezar (422 si algún punto sale del rango)
        for p in puntos_del_ciclo(robot, recoger, soltar, cantidad, paso_x, z_rec, z_sol):  # type: ignore[arg-type]
            robot.validar_posicion(*p)
        if robot.parado:
            raise ErrorParadaActiva("Robot detenido. Usa rearmar y haz homing antes de seguir.")

        if not ciclo.reservar(cantidad):
            raise ErrorRobot("Ya hay un ciclo en curso")

        def trabajo() -> None:
            try:
                ciclo_anchoas(
                    robot, recoger, soltar, cantidad, paso_x, z_rec, z_sol,  # type: ignore[arg-type]
                    progreso=lambda hechas, total: ciclo.actualizar(hechas=hechas, total=total),
                )
                robot.ir_a_pos_ini()
                ciclo.actualizar(estado="terminado", mensaje="Ciclo terminado")
            except ErrorParadaActiva:
                ciclo.actualizar(estado="cancelado", mensaje="Ciclo detenido")
            except Exception as exc:
                robot.apagar_salidas()  # no dejar vacío ni soplo encendidos
                ciclo.actualizar(estado="error", mensaje=str(exc))

        ciclo.hilo = threading.Thread(target=trabajo, name="ciclo-anchoas", daemon=True)
        ciclo.hilo.start()
        return _json({"ciclo": ciclo.instantanea()}, 202)

    @app.post("/api/ciclo/cancelar")
    def cancelar_ciclo():
        robot.parar_todo()
        return _json({"parado": True})

    app.config["ESTADO_CICLO"] = ciclo
    return app


def esperar_ciclo(app: Flask, timeout_s: float = 10.0) -> None:
    """Espera a que termine el hilo del ciclo (útil en pruebas)."""
    ciclo: EstadoCiclo = app.config["ESTADO_CICLO"]
    if ciclo.hilo is not None:
        ciclo.hilo.join(timeout_s)
