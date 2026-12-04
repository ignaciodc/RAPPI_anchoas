"""Ciclo de recogida y dejada de anchoas (equivale al bucle de tu script del SDK).

Para cada anchoa de la fila:
    1. Ir sobre la anchoa a Z segura.
    2. Bajar a z_recoger, apagar el soplo y encender el vacío (espera de agarre).
    3. Subir a Z segura con la anchoa.
    4. Ir al punto de dejada a Z segura.
    5. Bajar a z_soltar, apagar el vacío y dar un soplo breve.
    6. Subir a Z segura.
    7. Avanzar paso_x en X para la siguiente anchoa.
"""
from __future__ import annotations

from collections.abc import Callable

from .robot import RobotDeltaX

Punto = tuple[float, float, float]


def puntos_del_ciclo(
    robot: RobotDeltaX,
    recoger: tuple[float, float],
    soltar: tuple[float, float],
    cantidad: int,
    paso_x: float,
    z_recoger: float,
    z_soltar: float,
) -> list[Punto]:
    """Todos los puntos (x, y, z) que visitará el ciclo, en orden."""
    zs = robot.cfg.z_seguro
    dx, dy = soltar
    puntos: list[Punto] = []
    for i in range(cantidad):
        x = recoger[0] + i * paso_x
        y = recoger[1]
        puntos += [(x, y, zs), (x, y, z_recoger), (x, y, zs), (dx, dy, zs), (dx, dy, z_soltar), (dx, dy, zs)]
    return puntos


def ciclo_anchoas(
    robot: RobotDeltaX,
    recoger: tuple[float, float] | None = None,
    soltar: tuple[float, float] | None = None,
    cantidad: int | None = None,
    paso_x: float | None = None,
    z_recoger: float | None = None,
    z_soltar: float | None = None,
    progreso: Callable[[int, int], None] | None = None,
) -> None:
    """Mueve `cantidad` anchoas de la fila a `soltar`. Lo que no se indique sale de Config.

    `progreso(hechas, total)` se llama al empezar y al terminar cada anchoa.
    """
    cfg = robot.cfg
    recoger = cfg.pos_recoger if recoger is None else recoger
    soltar = cfg.pos_soltar if soltar is None else soltar
    cantidad = cfg.cantidad if cantidad is None else cantidad
    paso_x = cfg.paso_x if paso_x is None else paso_x
    z_recoger = cfg.z_recoger if z_recoger is None else z_recoger
    z_soltar = cfg.z_soltar if z_soltar is None else z_soltar

    # Validar TODO el recorrido antes de mover nada: así no se aborta a mitad de ciclo
    # con la anchoa agarrada.
    for p in puntos_del_ciclo(robot, recoger, soltar, cantidad, paso_x, z_recoger, z_soltar):
        robot.validar_posicion(*p)

    zs = cfg.z_seguro
    dx, dy = soltar
    if progreso:
        progreso(0, cantidad)
    for i in range(cantidad):
        x = recoger[0] + i * paso_x
        y = recoger[1]
        # Recoger
        robot.ir_a_posicion(x, y, z=zs)
        robot.ir_a_posicion(x, y, z=z_recoger)
        robot.succionar()
        robot.ir_a_posicion(x, y, z=zs)
        # Soltar
        robot.ir_a_posicion(dx, dy, z=zs)
        robot.ir_a_posicion(dx, dy, z=z_soltar)
        robot.dejar_de_succionar()
        robot.ir_a_posicion(dx, dy, z=zs)
        if progreso:
            progreso(i + 1, cantidad)
