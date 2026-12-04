"""Driver de simulación: no necesita hardware."""
from __future__ import annotations

import re

from .base import Driver


class DriverSimulado(Driver):
    """Guarda los comandos enviados (útil en pruebas) y opcionalmente los imprime."""

    def __init__(self, verboso: bool = True) -> None:
        self.verboso = verboso
        self.comandos: list[str] = []
        self.urgentes: list[str] = []
        self.reconexiones = 0
        self._pos = (0.0, 0.0, -728.0)
        self.host = "simulado"
        self.puerto = 0

    def enviar(self, comando: str) -> str:
        self.comandos.append(comando)
        if m := re.match(r"G1 X(\S+) Y(\S+) Z(\S+)", comando):
            self._pos = (float(m[1]), float(m[2]), float(m[3]))
        if self.verboso:
            print(f"[SIM] >> {comando}")
        return "ok"

    def consultar(self, comando: str) -> str:
        self.comandos.append(comando)
        x, y, z = self._pos
        return f"{x:.2f},{y:.2f},{z:.2f},0.00"

    def destino(self) -> dict:
        return {"tipo": "simulado", "ip": self.host, "puerto": self.puerto}

    def cambiar_destino(self, host: str, puerto: int) -> None:
        self.host, self.puerto = host, puerto

    def enviar_urgente(self, comando: str) -> None:
        self.urgentes.append(comando)
        if self.verboso:
            print(f"[SIM] !! {comando}")

    def reconectar(self) -> None:
        self.reconexiones += 1
        if self.verboso:
            print("[SIM] reconectado")
