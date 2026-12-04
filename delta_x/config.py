"""Configuración del robot Delta X.

Todos los valores marcados con AJUSTAR son supuestos: confírmalos con el
robot real antes de moverlo.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

RAIZ_PROYECTO = Path(__file__).resolve().parent.parent


def _ruta_pos_ini() -> Path:
    """Dónde se guarda pos_ini.json.

    Desde el código fuente (git clone o pip install -e) va junto al proyecto. Si está
    instalado como paquete (pip install .) va a ~/.delta_x/, para no escribir en site-packages.
    """
    if (RAIZ_PROYECTO / "pyproject.toml").exists():
        return RAIZ_PROYECTO / "pos_ini.json"
    return Path.home() / ".delta_x" / "pos_ini.json"


def _ruta_ajustes() -> Path:
    """Dónde se guardan los ajustes cambiados desde la app (alturas Z e IP del robot)."""
    return _ruta_pos_ini().with_name("ajustes.json")


@dataclass(frozen=True)
class Config:
    # --- Conexión USB (AJUSTAR) -----------------------------------------------
    # Windows: "COM3"   Linux: "/dev/ttyACM0"   macOS: "/dev/tty.usbmodemXXXX"
    puerto_serie: str = "COM4"
    baudios: int = 115200
    timeout_s: float = 30.0          # tiempo máximo esperando respuesta del robot
    espera_arranque_s: float = 2.0   # pausa tras abrir el puerto (la placa se reinicia)
    # Conexión por red (comprobado: el Delta X 2 acepta G-code por TCP en el puerto 12345)
    ip_robot: str = "192.168.101.112"  # AJUSTAR: IP del robot en tu red
    puerto_tcp: int = 12345

    # --- Comandos del firmware ----------------------------------------------------
    # Este firmware NO es Marlin: M42, M400, M112, M114, M115 no existen.
    cmd_homing: str = "G28"
    # Selección de efector (M360 E0 = vacío en la documentación). Tu firmware responde
    # "Unknown:Gcode!" a M360, así que no se envía. Pon "M360 E0" si algún día lo soporta.
    cmd_efector: str | None = None

    # Vacío y soplo: "M03 D<pin>" enciende y "M05 D<pin>" apaga esa salida.
    # Probado con el SDK del robot: D7 = VACÍO, D6 = SOPLO (despega la anchoa).
    cmd_succionar: str = "M03 D7"            # vacío ON
    cmd_soltar: str = "M05 D7"               # vacío OFF
    cmd_soplo_on: str | None = "M03 D6"      # soplo ON  (None = sin soplo)
    cmd_soplo_off: str | None = "M05 D6"     # soplo OFF

    # Señal de emergencia: "Emergency:<Stop|Pause|Resume|Reset>" (sin espacio; con
    # "Emergency:Stop" el robot responde "Delta:Stop"; "Reset" lo reinicia).
    cmd_parada: str | None = "Emergency:Stop"
    cmd_rearmar: str | None = "Emergency:Reset"  # tras un Stop; hace falta G28 después

    # --- Esperas (tomadas de tu script del SDK; AJUSTAR viendo el comportamiento) ---
    espera_tras_mover_s: float = 0.0       # el robot responde 'Ok' al LLEGAR: no hace falta
    espera_tras_succionar_s: float = 5.0   # tu script: G04 P5000 para asegurar el agarre
    espera_soplo_s: float = 1.0            # tu script: G04 P1000 para despegar la anchoa

    # --- Rango de trabajo seguro en mm (AJUSTAR) -----------------------------------
    # Z es NEGATIVA: más negativa = más abajo. Tu robot parte (homing) de Z=-728, que es
    # el punto más alto. El límite inferior (-800) es PROVISIONAL: pon el real.
    # X/Y: valores de EJEMPLO, pon el rango real.
    limite_x: tuple[float, float] = (-100.0, 100.0)
    limite_y: tuple[float, float] = (-100.0, 100.0)
    limite_z: tuple[float, float] = (-800.0, -728.0)

    # --- Alturas (AJUSTAR) ---------------------------------------------------------
    z_seguro: float = -768.0   # altura segura de tu script (#SafetyZ)
    # PROVISIONALES: iguales a z_seguro, es decir, NO descienden. Pon tu #PickZ y #DropZ reales
    # (aquí o con --z-recoger / --z-soltar al lanzar main.py).
    z_recoger: float = -768.0  # Z a la que la ventosa toca la anchoa (#PickZ)
    z_soltar: float = -768.0   # Z a la que se suelta la anchoa (#DropZ)
    z_trabajo: float = -768.0  # Z por defecto cuando solo se indica (x, y)

    # --- Ciclo de recogida y dejada (AJUSTAR: valores de EJEMPLO) -----------------------
    pos_recoger: tuple[float, float] = (40.0, -20.0)  # (X, Y) de la 1.ª anchoa (#CurrentPickX, #PickY)
    pos_soltar: tuple[float, float] = (-60.0, 30.0)   # (X, Y) del punto de dejada (#DropX, #DropY)
    paso_x: float = 0.0        # separación en X entre anchoas de la fila (#PitchX)
    cantidad: int = 1          # anchoas por fila (tu script usa 6)

    # Eje de rotación W: si se define, se añade W<valor> a cada G1 (tu script lo usa).
    w_fijo: float | None = None

    # --- Movimiento ----------------------------------------------------------------
    # La F de G1 va en mm/s (no mm/min). Empieza lento.
    velocidad: float = 50.0

    # --- Posición inicial --------------------------------------------------------
    # (0, 0, 0) no es alcanzable (la Z es negativa): se usa (0, 0, z_seguro).
    # Cámbiala con establecer_pos_ini().
    pos_ini_defecto: tuple[float, float, float] = (0.0, 0.0, -768.0)
    archivo_pos_ini: Path = field(default_factory=_ruta_pos_ini)
    archivo_ajustes: Path = field(default_factory=_ruta_ajustes)  # alturas Z e IP cambiadas desde la app
