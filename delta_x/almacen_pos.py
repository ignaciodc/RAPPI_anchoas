"""Persistencia de la posición inicial (pos_ini) en un archivo JSON."""
from __future__ import annotations

import json
from pathlib import Path

Posicion = tuple[float, float, float]


class AlmacenPosicion:
    def __init__(self, archivo: Path, defecto: Posicion = (0.0, 0.0, 0.0)) -> None:
        self.archivo = Path(archivo)
        self.defecto = defecto

    def cargar(self) -> Posicion:
        """Devuelve la posición guardada, o la de por defecto si no hay o está dañada."""
        try:
            datos = json.loads(self.archivo.read_text())
            return (float(datos["x"]), float(datos["y"]), float(datos["z"]))
        except (OSError, ValueError, KeyError, TypeError):
            return self.defecto

    def guardar(self, pos: Posicion) -> None:
        x, y, z = pos
        self.archivo.parent.mkdir(parents=True, exist_ok=True)
        self.archivo.write_text(json.dumps({"x": x, "y": y, "z": z}))
