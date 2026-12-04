"""Prueba de comunicación WiFi: ¿contesta el robot al G90 justo después de un movimiento?

    python3 prueba_wifi.py                      # usa la IP y el puerto de delta_x/config.py
    python3 prueba_wifi.py 192.168.101.112      # otra IP

Mueve el robot a (40, -20) y (0, 0) a la altura segura (-768); no succiona. Ten la mano cerca del
interruptor de apagado. Muestra lo enviado (>>), lo recibido (<<) y lo que tarda cada comando.
"""
from __future__ import annotations

import sys
import time

from delta_x import Config, DriverWifi

cfg = Config()
ip = sys.argv[1] if len(sys.argv) > 1 else cfg.ip_robot
d = DriverWifi(ip, cfg.puerto_tcp, timeout_s=8, verboso=True)


def probar(cmd: str, pausa: float = 0.0) -> None:
    if pausa:
        print(f"   (pausa de {pausa:g} s)")
        time.sleep(pausa)
    t = time.time()
    try:
        d.enviar(cmd)
        estado = "ok"
    except Exception as exc:
        estado = f"FALLO: {exc}"
    print(f"   {cmd!r} -> {estado} ({time.time() - t:.2f} s)\n")


try:
    probar("G90")
    probar("G1 X40 Y-20 Z-768 F50")
    probar("G90")                      # justo después de mover: aquí falló
    probar("G90", pausa=2)
    probar("G1 X0 Y0 Z-768 F50")
    probar("G90", pausa=2)
finally:
    d.cerrar()
