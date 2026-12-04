"""Ajustes que se cambian desde la app y se guardan en un JSON (sobreviven a un reinicio).

Son la IP y el puerto TCP del robot y las alturas Z (segura, de trabajo, de recogida y de dejada).
Los límites de seguridad NO se cambian desde aquí: siguen en `config.py`.
"""
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from .config import Config

CLAVES_Z = ("z_seguro", "z_trabajo", "z_recoger", "z_soltar")


class AlmacenAjustes:
    def __init__(self, archivo: Path) -> None:
        self.archivo = Path(archivo)

    def cargar(self) -> dict:
        """Ajustes guardados ({} si no hay archivo o está dañado)."""
        try:
            datos = json.loads(self.archivo.read_text())
        except (OSError, ValueError):
            return {}
        return datos if isinstance(datos, dict) else {}

    def actualizar(self, **nuevos: float | int | str) -> None:
        """Añade o cambia valores y guarda."""
        datos = self.cargar()
        datos.update(nuevos)
        self.archivo.parent.mkdir(parents=True, exist_ok=True)
        self.archivo.write_text(json.dumps(datos, indent=2))


def _es_numero(valor: object) -> bool:
    return isinstance(valor, int | float) and not isinstance(valor, bool)


def aplicar_ajustes(cfg: Config, datos: dict) -> tuple[Config, list[str]]:
    """Aplica a `cfg` los ajustes guardados. Devuelve (nueva config, avisos de lo ignorado).

    Se ignora lo que no sea válido (tipo incorrecto o Z fuera del rango seguro): nunca se
    arranca con una altura peligrosa por un archivo dañado.
    """
    cambios: dict = {}
    avisos: list[str] = []
    zmin, zmax = cfg.limite_z
    for clave in CLAVES_Z:
        if clave not in datos:
            continue
        valor = datos[clave]
        if _es_numero(valor) and zmin <= valor <= zmax:
            cambios[clave] = float(valor)
        else:
            avisos.append(f"Se ignora {clave}={valor!r} del archivo de ajustes")
    ip = datos.get("ip_robot")
    if isinstance(ip, str) and ip.strip():
        cambios["ip_robot"] = ip.strip()
    puerto = datos.get("puerto_tcp")
    if isinstance(puerto, int) and not isinstance(puerto, bool) and 1 <= puerto <= 65535:
        cambios["puerto_tcp"] = puerto
    return replace(cfg, **cambios), avisos
