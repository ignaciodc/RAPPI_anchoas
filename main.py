"""Ciclo de recogida y dejada de anchoas con el robot Delta X.

    python main.py                         # simulación (no necesita robot)
    python main.py --real --homing         # robot real por USB: homing y ciclo (pide confirmación)
    python main.py --wifi --ip 192.168.101.112 --homing   # robot real por WiFi/red (TCP)

Con tus valores (ejemplo):
    python main.py --real --homing --recoger 40 -20 --soltar -60 30 \\
        --z-recoger -800 --z-soltar -790 --cantidad 6 --paso-x 25

Otras opciones: --puerto COM5, --debug (muestra lo enviado y recibido), --si (no pide confirmación).
Los valores que no indiques salen de delta_x/config.py. Ctrl+C = parada inmediata.
"""
from __future__ import annotations

import argparse
from dataclasses import replace

from delta_x import Config, Driver, DriverSerie, DriverSimulado, DriverWifi, ErrorComunicacion, RobotDeltaX
from delta_x.ciclo import ciclo_anchoas, puntos_del_ciclo


def leer_argumentos() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Ciclo de recogida y dejada de anchoas (Delta X)")
    p.add_argument("--real", action="store_true", help="usar el robot real por USB")
    p.add_argument("--wifi", action="store_true", help="usar el robot real por WiFi/red (TCP)")
    p.add_argument("--ip", help="IP del robot para --wifi (por defecto, la de config.py)")
    p.add_argument("--puerto", help="puerto USB/serie (por ejemplo COM5 o /dev/ttyACM0)")
    p.add_argument("--debug", action="store_true", help="mostrar lo enviado (>>) y recibido (<<)")
    p.add_argument("--homing", action="store_true", help="hacer homing (G28) antes del ciclo: ¡el robot se mueve!")
    p.add_argument("--si", action="store_true", help="no pedir confirmación antes de mover el robot real")
    p.add_argument("--recoger", nargs=2, type=float, metavar=("X", "Y"), help="posición de la 1.ª anchoa")
    p.add_argument("--soltar", nargs=2, type=float, metavar=("X", "Y"), help="posición de dejada")
    p.add_argument("--z-recoger", type=float, help="Z de recogida (#PickZ)")
    p.add_argument("--z-soltar", type=float, help="Z de dejada (#DropZ)")
    p.add_argument("--cantidad", type=int, help="anchoas por fila")
    p.add_argument("--paso-x", type=float, help="separación en X entre anchoas (#PitchX)")
    return p.parse_args()


def mostrar_plan(
    cfg: Config, args: argparse.Namespace
) -> tuple[tuple[float, float], tuple[float, float], int, float, float, float]:
    recoger = (args.recoger[0], args.recoger[1]) if args.recoger else cfg.pos_recoger
    soltar = (args.soltar[0], args.soltar[1]) if args.soltar else cfg.pos_soltar
    cantidad = cfg.cantidad if args.cantidad is None else args.cantidad
    paso_x = cfg.paso_x if args.paso_x is None else args.paso_x
    z_rec = cfg.z_recoger if args.z_recoger is None else args.z_recoger
    z_sol = cfg.z_soltar if args.z_soltar is None else args.z_soltar
    print("Plan del ciclo:")
    print(f"  Anchoas por fila : {cantidad} (paso en X: {paso_x} mm)")
    print(f"  Recoger en       : X={recoger[0]}, Y={recoger[1]}  (Z segura {cfg.z_seguro}, Z recogida {z_rec})")
    print(f"  Soltar en        : X={soltar[0]}, Y={soltar[1]}  (Z dejada {z_sol})")
    print(f"  Velocidad        : F{cfg.velocidad:g} mm/s   Vacío: {cfg.cmd_succionar}   Soplo: {cfg.cmd_soplo_on}")
    if z_rec == cfg.z_seguro and z_sol == cfg.z_seguro:
        print("  AVISO: las Z de recogida y dejada son iguales a la Z segura: el robot NO baja a recoger.")
    return recoger, soltar, cantidad, paso_x, z_rec, z_sol


def confirmar() -> bool:
    """Pide confirmación antes de mover el robot real.

    Ctrl+C (o Ctrl+Z) aquí cancelan SIN enviar ninguna orden al robot: todavía no se ha
    movido nada y un Emergency:Stop lo dejaría parado, obligando a hacer Reset.
    """
    print("\nDeja libre la zona de trabajo y ten la mano cerca del interruptor de apagado.")
    try:
        return input("¿Empezar? (s/n): ").strip().lower() in ("s", "si", "sí", "y")
    except (KeyboardInterrupt, EOFError):
        print()
        return False


def main() -> None:
    args = leer_argumentos()
    cfg = Config()
    if args.puerto:
        cfg = replace(cfg, puerto_serie=args.puerto)
    if args.ip:
        cfg = replace(cfg, ip_robot=args.ip)
    real = args.real or args.wifi

    try:
        driver: Driver
        if args.wifi:
            driver = DriverWifi(cfg.ip_robot, cfg.puerto_tcp, cfg.timeout_s, verboso=args.debug)
        elif args.real:
            driver = DriverSerie(
                cfg.puerto_serie, cfg.baudios, cfg.timeout_s, cfg.espera_arranque_s, verboso=args.debug
            )
        else:
            driver = DriverSimulado()
    except ErrorComunicacion as exc:
        raise SystemExit(f"No se pudo conectar con el robot: {exc}") from exc
    robot = RobotDeltaX(driver, cfg)

    try:
        recoger, soltar, cantidad, paso_x, z_rec, z_sol = mostrar_plan(cfg, args)
        # Validar el recorrido completo ANTES de mover nada
        for punto in puntos_del_ciclo(robot, recoger, soltar, cantidad, paso_x, z_rec, z_sol):
            robot.validar_posicion(*punto)

        if real and not args.si and not confirmar():
            print("Cancelado. No se movió nada.")
            return

        robot.inicializar()
        robot.mostrar_pos_ini()
        if args.homing:
            robot.homing()
        ciclo_anchoas(robot, recoger, soltar, cantidad, paso_x, z_rec, z_sol)
        robot.ir_a_pos_ini()
        print("Ciclo terminado.")
    except KeyboardInterrupt:
        print("\nCtrl+C: parada inmediata.")
        robot.parar_todo()
    except Exception as exc:
        print(f"\nError: {exc}")
        robot.apagar_salidas()  # no dejar el vacío ni el soplo encendidos
        raise SystemExit(1) from exc
    finally:
        robot.cerrar()


if __name__ == "__main__":
    main()
