"""Interfaz común de los drivers de comunicación."""
from __future__ import annotations

from abc import ABC, abstractmethod


class Driver(ABC):
    """Permite cambiar entre robot real y simulación sin tocar el resto."""

    @abstractmethod
    def enviar(self, comando: str) -> str:
        """Envía un comando y espera la respuesta."""

    @abstractmethod
    def enviar_urgente(self, comando: str) -> None:
        """Envía un comando sin esperar respuesta ni bloquearse.

        Se usa para la parada de emergencia, que puede llamarse desde otro
        hilo mientras un movimiento sigue en curso.
        """

    def consultar(self, comando: str) -> str:
        """Envía un comando que responde con una línea de datos y SIN 'Ok' (p. ej. G93)."""
        raise NotImplementedError(f"{type(self).__name__} no soporta consultas")

    def destino(self) -> dict:
        """Con qué está conectado el driver (para mostrarlo en la app)."""
        return {"tipo": "desconocido"}

    def cambiar_destino(self, host: str, puerto: int) -> None:
        """Cambia la IP y el puerto del robot y reconecta (solo los drivers de red)."""
        raise NotImplementedError(f"{type(self).__name__} no permite cambiar la IP del robot")

    def reconectar(self) -> None:
        """Vuelve a abrir la conexión (si hace falta, por ejemplo tras un reinicio del robot)."""

    def cerrar(self) -> None:
        """Libera la conexión (si la hay)."""
