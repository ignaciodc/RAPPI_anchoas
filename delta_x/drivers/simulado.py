"""Driver de simulación: no necesita hardware."""
from __future__ import annotations

from .base import Driver


class DriverSimulado(Driver):
    """Guarda los comandos enviados (útil en pruebas) y opcionalmente los imprime."""

    def __init__(self, verboso: bool = True) -> None:
        self.verboso = verboso
        self.comandos: list[str] = []
        self.urgentes: list[str] = []
        self.reconexiones = 0

    def enviar(self, comando: str) -> str:
        self.comandos.append(comando)
        if self.verboso:
            print(f"[SIM] >> {comando}")
        return "ok"

    def enviar_urgente(self, comando: str) -> None:
        self.urgentes.append(comando)
        if self.verboso:
            print(f"[SIM] !! {comando}")

    def reconectar(self) -> None:
        self.reconexiones += 1
        if self.verboso:
            print("[SIM] reconectado")
