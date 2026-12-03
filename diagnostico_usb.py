"""Terminal USB para diagnosticar la comunicación con el robot Delta X.

    python diagnostico_usb.py              # lista los puertos disponibles
    python diagnostico_usb.py COM4         # abre COM4 a 115200 baudios
    python diagnostico_usb.py COM4 250000  # abre COM4 a 250000 baudios

Escribe un comando (por ejemplo G93) y pulsa Enter: se muestra, línea a línea
y tal cual, lo que responde el robot, con el tiempo que tardó cada línea. Tras
un comando de movimiento (G28, G1...) espera hasta 30 s la respuesta.
Con Enter vacío se ven las respuestas que lleguen tarde. 'salir' para terminar.

CUIDADO: los comandos de movimiento (G28, G1...) mueven el robot de verdad.
Deja libre la zona de trabajo y ten a mano el interruptor de apagado.

Tras 'Emergency:Reset' el robot se reinicia y su USB se desconecta unos
segundos: este terminal avisará y habrá que volver a abrirlo.
"""
from __future__ import annotations

import sys
import time

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    sys.exit("Falta pyserial. Instálalo con: pip install pyserial")

SILENCIO_S = 1.5  # se deja de esperar tras este tiempo sin recibir nada
ESPERA_MOVIMIENTO_S = 30.0  # tras un comando de movimiento se espera hasta 30 s la 1.ª respuesta
COMANDOS_DE_MOVIMIENTO = ("G0", "G1", "G2", "G3", "G28")


def listar_puertos() -> None:
    puertos = list(list_ports.comports())
    if not puertos:
        print("No se encontró ningún puerto serie/USB.")
        return
    print("Puertos disponibles:")
    for p in puertos:
        print(f"  {p.device:<12} {p.description}")


def mostrar_respuesta(
    ser: serial.Serial,
    silencio_s: float = SILENCIO_S,
    t0: float | None = None,
    primera_espera_s: float | None = None,
) -> int:
    """Imprime lo que llegue hasta que haya `silencio_s` segundos sin datos.

    Con `t0` (instante en que se envió el comando) muestra el tiempo de cada línea.
    Con `primera_espera_s` espera más tiempo la primera línea (movimientos lentos).
    """
    recibidas = 0
    fin = time.monotonic() + (primera_espera_s or silencio_s)
    while time.monotonic() < fin:
        linea = ser.readline()
        if linea:
            ahora = time.monotonic()
            marca = f"[+{ahora - t0:5.1f} s] " if t0 is not None else ""
            print(f"<< {marca}{linea.decode('ascii', errors='replace')!r}")
            recibidas += 1
            fin = ahora + silencio_s
    return recibidas


def bucle(ser: serial.Serial) -> None:
    print("Esperando arranque...")
    time.sleep(2)
    if not mostrar_respuesta(ser):
        print("(el robot no envió nada al conectar; es normal en algunos firmwares)")
    print("Escribe un comando y pulsa Enter ('salir' para terminar).")
    while True:
        try:
            comando = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if comando.lower() in ("salir", "exit", "q"):
            return
        if not comando:
            mostrar_respuesta(ser)
            continue
        movimiento = comando.upper().startswith(COMANDOS_DE_MOVIMIENTO)
        t0 = time.monotonic()
        ser.write((comando + "\n").encode("ascii"))
        if movimiento:
            print(f"(esperando hasta {ESPERA_MOVIMIENTO_S:g} s la respuesta del movimiento...)")
        if not mostrar_respuesta(
            ser, t0=t0, primera_espera_s=ESPERA_MOVIMIENTO_S if movimiento else None
        ):
            print("(sin respuesta)")


def main() -> None:
    if len(sys.argv) < 2:
        listar_puertos()
        print(__doc__)
        return

    puerto = sys.argv[1]
    baudios = int(sys.argv[2]) if len(sys.argv) > 2 else 115200

    try:
        ser = serial.Serial(puerto, baudios, timeout=0.2)
    except OSError as exc:
        sys.exit(f"No se pudo abrir {puerto}: {exc}")

    print(f"Conectado a {puerto} a {baudios} baudios.")
    try:
        with ser:
            bucle(ser)
    except OSError as exc:
        print(
            f"\nSe perdió la conexión con el robot ({exc}).\n"
            "Es normal si el robot se acaba de reiniciar (por ejemplo tras "
            "'Emergency:Reset'): espera unos segundos, comprueba que el puerto COM "
            "sigue siendo el mismo y vuelve a abrir este terminal."
        )


if __name__ == "__main__":
    main()
