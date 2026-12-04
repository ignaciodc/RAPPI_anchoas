"""Averigua cómo habla tu Delta X por WiFi (IP, puerto TCP y protocolo).

La documentación oficial solo dice «envía G-code al módulo WiFi por TCP/IP», sin indicar el puerto.
Esta herramienta lo comprueba en TU robot:

    python diagnostico_wifi.py 192.168.1.50                 # busca puertos TCP abiertos y prueba IsDelta
    python diagnostico_wifi.py 192.168.1.50 --puertos 3000 8080
    python diagnostico_wifi.py 192.168.1.50 --todos         # los 65535 puertos
    python diagnostico_wifi.py 192.168.1.50 --puerto 8080   # terminal: escribes G-code y ves la respuesta

Solo envía `IsDelta` (el robot contesta `YesDelta`); no mueve nada. En el modo terminal, los
comandos de movimiento SÍ mueven el robot.
"""
from __future__ import annotations

import argparse
import socket
from concurrent.futures import ThreadPoolExecutor

PUERTOS_COMUNES = (23, 80, 81, 82, 88, 502, 1883, 2000, 3000, 3333, 4000, 5000, 5555, 6000,
                   6666, 7000, 8000, 8001, 8080, 8081, 8266, 8844, 8888, 9000, 9999, 10000)


def puerto_abierto(ip: str, puerto: int, timeout_s: float = 0.5) -> bool:
    try:
        with socket.create_connection((ip, puerto), timeout=timeout_s):
            return True
    except OSError:
        return False


def probar_handshake(ip: str, puerto: int, timeout_s: float = 2.0) -> str:
    """Envía `IsDelta\\n` y devuelve lo que conteste ('' si no contesta)."""
    try:
        with socket.create_connection((ip, puerto), timeout=timeout_s) as s:
            s.settimeout(timeout_s)
            s.sendall(b"IsDelta\n")
            return s.recv(1024).decode("utf-8", errors="replace").strip()
    except OSError:
        return ""


def escanear(ip: str, puertos=PUERTOS_COMUNES, timeout_s: float = 0.5) -> list[tuple[int, str]]:
    """Devuelve [(puerto, respuesta a IsDelta)] de los puertos abiertos (en paralelo)."""
    puertos = list(puertos)
    with ThreadPoolExecutor(max_workers=200) as pool:
        abiertos = [p for p, ok in zip(puertos, pool.map(lambda p: puerto_abierto(ip, p, timeout_s), puertos),
                                       strict=True) if ok]
    return [(p, probar_handshake(ip, p)) for p in abiertos]


def terminal(ip: str, puerto: int) -> None:
    with socket.create_connection((ip, puerto), timeout=5) as s:
        s.settimeout(30)
        print(f"Conectado a {ip}:{puerto}. Escribe un comando (vacío o Ctrl+C para salir).")
        while True:
            try:
                linea = input("> ").strip()
            except (KeyboardInterrupt, EOFError):
                break
            if not linea:
                break
            s.sendall(linea.encode() + b"\n")
            try:
                print("<<", s.recv(1024).decode("utf-8", errors="replace").strip())
            except TimeoutError:
                print("<< (sin respuesta en 30 s)")


def main() -> None:
    p = argparse.ArgumentParser(description="Diagnóstico WiFi del Delta X")
    p.add_argument("ip", help="IP del robot en tu red (la muestra la web http://deltax.com del robot)")
    p.add_argument("--puertos", nargs="+", type=int, help="puertos a probar (por defecto, los comunes)")
    p.add_argument("--todos", action="store_true", help="probar los 65535 puertos (tarda ~1 min)")
    p.add_argument("--puerto", type=int, help="abre un terminal TCP en este puerto")
    args = p.parse_args()

    if args.puerto:
        terminal(args.ip, args.puerto)
        return
    puertos = tuple(args.puertos) if args.puertos else PUERTOS_COMUNES
    if args.todos:
        puertos = tuple(range(1, 65536))
    print(f"Probando {len(puertos)} puertos en {args.ip} ...")
    encontrados = escanear(args.ip, puertos)
    if not encontrados:
        print("Ningún puerto abierto: comprueba la IP y que PC y robot estén en la misma red.")
    for puerto, resp in encontrados:
        marca = "  <-- ¡ES EL PUERTO DE G-CODE!" if "yesdelta" in resp.lower() else ""
        print(f"  {puerto}: abierto, respuesta a IsDelta: {resp!r}{marca}")


if __name__ == "__main__":
    main()
