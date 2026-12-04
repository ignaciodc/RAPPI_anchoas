"""Arranca la API HTTP del robot para la app Android (u otro cliente).

    python servidor.py                                   # simulación (sin robot), puerto 5000
    python servidor.py --wifi --ip 192.168.101.112       # robot real por WiFi/red (TCP)
    python servidor.py --real --puerto COM4              # robot real por USB
    python servidor.py --wifi --token MI_CLAVE           # exige la cabecera X-Token en la API

La IP del robot y las alturas Z se pueden cambiar desde la app: se guardan en `ajustes.json` y se
usan en los siguientes arranques (salvo que pongas --ip, que manda solo en ese arranque).

Escucha en todas las interfaces (0.0.0.0) para que la tablet pueda conectarse: la URL de la API es
http://<IP de este equipo>:5000/api/... Úsalo solo en una red de confianza. El token también puede
darse con la variable de entorno RAPPI_TOKEN. No se mueve nada hasta que la app lo pida.
"""
from __future__ import annotations

import argparse
import os
from dataclasses import replace

from delta_x.ajustes import AlmacenAjustes, aplicar_ajustes
from delta_x import Config, Driver, DriverSerie, DriverSimulado, DriverWifi, ErrorComunicacion, RobotDeltaX
from delta_x.servidor import crear_app


def leer_argumentos() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="API HTTP del robot Delta X")
    p.add_argument("--wifi", action="store_true", help="robot real por WiFi/red (TCP)")
    p.add_argument("--real", action="store_true", help="robot real por USB")
    p.add_argument("--ip", help="IP del robot para --wifi (por defecto, la de config.py)")
    p.add_argument("--puerto", help="puerto USB/serie para --real (p. ej. COM4 o /dev/ttyACM0)")
    p.add_argument("--host", default="0.0.0.0", help="dirección en la que escucha (por defecto, todas)")
    p.add_argument("--port", type=int, default=5000, help="puerto HTTP (por defecto 5000)")
    p.add_argument("--token", default=os.environ.get("RAPPI_TOKEN"), help="clave que debe enviar la app (X-Token)")
    p.add_argument("--debug", action="store_true", help="mostrar lo enviado y recibido del robot")
    return p.parse_args()


def main() -> None:
    args = leer_argumentos()
    cfg = Config()
    # Ajustes cambiados desde la app (IP del robot y alturas Z): sobreviven a un reinicio.
    # Un --ip escrito aquí manda sobre el guardado solo en este arranque.
    almacen = AlmacenAjustes(cfg.archivo_ajustes)
    cfg, avisos = aplicar_ajustes(cfg, almacen.cargar())
    for aviso in avisos:
        print(f"AVISO: {aviso}")
    if args.puerto:
        cfg = replace(cfg, puerto_serie=args.puerto)
    if args.ip:
        cfg = replace(cfg, ip_robot=args.ip)

    try:
        driver: Driver
        if args.wifi:
            driver = DriverWifi(cfg.ip_robot, cfg.puerto_tcp, cfg.timeout_s, verboso=args.debug)
        elif args.real:
            driver = DriverSerie(cfg.puerto_serie, cfg.baudios, cfg.timeout_s, cfg.espera_arranque_s, verboso=args.debug)
        else:
            driver = DriverSimulado(verboso=args.debug)
            print("MODO SIMULACIÓN: no se conecta con ningún robot (usa --wifi o --real).")
    except ErrorComunicacion as exc:
        raise SystemExit(f"No se pudo conectar con el robot: {exc}") from exc

    robot = RobotDeltaX(driver, cfg)
    robot.inicializar()
    app = crear_app(robot, args.token, almacen)
    print(f"API en http://{args.host}:{args.port}/api/salud   (token: {'sí' if args.token else 'NO'})")
    try:
        # threaded: /api/parar y /api/estado deben responder mientras un movimiento está en curso
        app.run(host=args.host, port=args.port, threaded=True)
    finally:
        robot.apagar_salidas()
        robot.cerrar()


if __name__ == "__main__":
    main()
