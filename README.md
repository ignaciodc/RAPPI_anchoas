# RAPPI – Robot Delta X

API en Python (orientada a objetos) para controlar un robot **Delta X** conectado por
**USB** o por **WiFi/red (TCP)**, con una ventosa en el efector final: coge anchoas en una posición y las suelta en otra.

> **Seguridad.** Este código mueve un robot de verdad. Probado con un **Delta X 2** por USB.
> Los límites de X/Y/Z y las alturas de `delta_x/config.py` son valores de **ejemplo**: ponlos
> con los de tu montaje antes de usar `--real`, con la zona despejada y la mano cerca del
> interruptor de apagado. La parada por software no sustituye al botón de emergencia físico.

## Estructura

```
rappi_delta_x/
├── README.md
├── CHANGELOG.md
├── pyproject.toml           # paquete y configuración de ruff
├── requirements.txt         # pyserial (USB) y Flask (API)
├── main.py                  # ciclo de recoger y soltar anchoas
├── servidor.py              # arranca la API HTTP para la app Android
├── diagnostico_usb.py       # terminal para hablar con el robot a mano
├── diagnostico_wifi.py      # descubre IP/puerto TCP del WiFi del robot
├── delta_x/
│   ├── __init__.py          # exporta las clases públicas
│   ├── config.py            # puerto USB, comandos, límites, alturas, velocidad, esperas
│   ├── errores.py           # excepciones propias
│   ├── almacen_pos.py       # guarda/carga pos_ini en JSON
│   ├── robot.py             # clase RobotDeltaX (las funciones del robot)
│   ├── ciclo.py             # ciclo de recogida y dejada de las anchoas
│   ├── servidor.py          # API HTTP (Flask) que usa la app Android
│   └── drivers/
│       ├── base.py          # interfaz Driver
│       ├── simulado.py      # DriverSimulado (sin hardware)
│       ├── wifi.py          # DriverWifi (G-code por TCP, puerto 12345)
│       └── serie.py         # DriverSerie (G-code por USB / puerto serie)
├── android/                 # app Android (Kotlin + Jetpack Compose)
├── tests/                   # pruebas (no necesitan el robot)
└── .github/workflows/       # pruebas automáticas en GitHub
```

`pos_ini.json` se crea al usar `establecer_pos_ini()` y no se sube a git (es de cada instalación).

## Instalación

Requiere Python 3.11 o superior.

```
git clone https://github.com/ignaciodc/RAPPI_anchoas.git
cd RAPPI_anchoas
python -m venv .venv
.venv\Scripts\activate            # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

También se puede instalar como paquete con `pip install -e .`.

## Uso

```python
from delta_x import Config, DriverSimulado, DriverSerie, RobotDeltaX

cfg = Config()
robot = RobotDeltaX(DriverSimulado(), cfg)                          # simulación
# robot = RobotDeltaX(DriverSerie(cfg.puerto_serie, cfg.baudios), cfg)  # robot real

robot.ir_a_posicion(40, -20)
robot.succionar()
robot.ir_a_posicion(-60, 30)
robot.dejar_de_succionar()
robot.ir_a_pos_ini()
robot.parar_todo()      # parada inmediata; después hay que llamar a rearmar()
```

| Función | Qué hace |
|---|---|
| `ir_a_posicion(x, y, z=None)` | Mueve a (x, y); si no hay z usa `z_trabajo` |
| `succionar()` / `dejar_de_succionar()` | Vacío ON (`M03 D7`) / vacío OFF y soplo breve (`D6`) para despegar la anchoa |
| `ir_a_pos_ini()` | Va a la posición inicial |
| `establecer_pos_ini(x, y, z)` | Cambia y guarda la posición inicial (por defecto 0, 0, -768) |
| `mostrar_pos_ini()` | Muestra y devuelve la posición inicial |
| `parar_todo()` | Bloquea nuevas órdenes, envía `Emergency:Stop` y apaga vacío y soplo |
| `inicializar()` | Extra: envía `cmd_efector` si está configurado (por defecto no envía nada); no mueve el robot |
| `homing()` | Extra: envía `G28` (¡el robot se mueve!) |
| `rearmar()` | Extra: envía `Emergency:Reset` (el robot se reinicia), reconecta el USB y permite volver a operar (después hace falta `homing()`) |

### Comandos que se envían al robot

El firmware del Delta X **no es Marlin** (responde `Unknown:Gcode!` a `M115`/`M114`),
así que se usan sus propios comandos, configurables en `config.py`:

| Acción | Comando por defecto | Config |
|---|---|---|
| Modo absoluto | `G90` | — |
| Mover | `G1 X.. Y.. Z.. F..` | — |
| Efector de vacío | *(no se envía: el firmware no soporta `M360`)* | `cmd_efector` |
| Homing | `G28` | `cmd_homing` |
| Vacío ON / OFF | `M03 D7` / `M05 D7` | `cmd_succionar` / `cmd_soltar` |
| Soplo ON / OFF | `M03 D6` / `M05 D6` | `cmd_soplo_on` / `cmd_soplo_off` |
| Parada de emergencia | `Emergency:Stop` | `cmd_parada` |
| Reiniciar tras parar | `Emergency:Reset` | `cmd_rearmar` |

Las esperas salen de un G-code que ya funcionó con el SDK del robot: `succionar()` espera
`espera_tras_succionar_s` (5 s, para asegurar el agarre) y el soplo dura `espera_soplo_s` (1 s).
Se cambian en `config.py`. Tras cada movimiento no hace falta esperar: el robot responde `Ok`
al llegar. `M03 D<pin>` / `M05 D<pin>` (D7 = vacío, D6 = soplo) salen de ese mismo G-code, y
`Emergency:Stop` y `Emergency:Reset` están comprobados en el robot.

## Ejecutar

```
python main.py                        # simulación (no necesita robot)
python main.py --real --homing        # robot real: homing y ciclo (pide confirmación)

# Ciclo con tus valores (los que no indiques salen de delta_x/config.py):
python main.py --real --homing --recoger 40 -20 --soltar -60 30 \
    --z-recoger -800 --z-soltar -790 --cantidad 6 --paso-x 25

# Otras opciones: --puerto COM5 · --debug (muestra lo enviado y recibido) · --si (sin confirmación)
```

Ctrl+C durante el ciclo hace una parada inmediata. En la pregunta de confirmación solo cancela,
sin enviar nada al robot.

## Diagnóstico de la comunicación

```
python main.py --real --debug         # muestra todo lo enviado (>>) y recibido (<<)
python diagnostico_usb.py             # lista los puertos USB/serie
python diagnostico_usb.py COM4        # terminal: escribes un comando y ves la respuesta cruda
python diagnostico_usb.py COM4 250000 # igual, con otros baudios
```

`diagnostico_usb.py` sirve para ver exactamente qué contesta el robot a cada comando y cuánto
tarda (cuidado: los comandos de movimiento mueven el robot de verdad).

### Encontrar el puerto USB

- **Windows:** Administrador de dispositivos → Puertos (COM y LPT) → p. ej. `COM3`.
- **Linux:** `ls /dev/ttyACM* /dev/ttyUSB*` (puede hacer falta `sudo usermod -aG dialout $USER`).
- **macOS:** `ls /dev/tty.usbmodem*`.

## WiFi / red

Comprobado en un Delta X 2: el robot acepta G-code por **TCP en el puerto 12345** (el puerto 3000 es
solo la web de DeltaXStudio). Habla el mismo protocolo que por USB (`IsDelta` -> `YesDelta`, `Ok` al
terminar cada comando), pero con una línea vacía de más en cada respuesta, que `DriverWifi` descarta.

```
python main.py --wifi --ip 192.168.101.112 --homing      # ciclo por WiFi (pide confirmación)
python diagnostico_wifi.py 192.168.101.112 --todos        # encuentra el puerto TCP de G-code
python diagnostico_wifi.py 192.168.101.112 --puerto 12345 # terminal TCP para probar a mano
```

```python
from delta_x import Config, DriverWifi, RobotDeltaX
cfg = Config()
robot = RobotDeltaX(DriverWifi(cfg.ip_robot, cfg.puerto_tcp, cfg.timeout_s), cfg)
```

La IP del robot se pone en `delta_x/config.py` (`ip_robot`). Si está detrás de otra máquina (por ejemplo
una Raspberry Pi), ejecuta el programa en esa máquina o desde un PC que vea la IP del robot.

## API HTTP y app Android

La app Android no habla con el robot: habla con un servidor Python (`servidor.py`) que sí lo hace.
Arquitectura: **tablet → HTTP (WiFi) → servidor en la Raspberry Pi → TCP → robot**.

```
pip install -r requirements.txt                              # incluye Flask
python servidor.py                                           # simulación, sin robot
python servidor.py --wifi --ip 192.168.101.112 --token CLAVE # robot real por red
```

Escucha en `0.0.0.0:5000` (cambia con `--host`/`--port`); la app necesita `http://<IP de la Pi>:5000`.
El token también puede darse con la variable `RAPPI_TOKEN`; la app lo envía en la cabecera `X-Token`.
Usa la API solo en una red de confianza: no hay cifrado.

| Método y ruta | Qué hace |
|---|---|
| `GET /api/salud` | El servidor responde (sin token) |
| `GET /api/configuracion` | Límites, alturas y valores por defecto del ciclo |
| `PUT /api/configuracion` | Cambia `z_seguro`, `z_trabajo`, `z_recoger`, `z_soltar` (se validan y se guardan en `ajustes.json`) |
| `PUT /api/robot/conexion` | `{"ip":..,"puerto":..}`: cambia la IP del robot (solo WiFi; se guarda) |
| `GET /api/estado` | Parado, vacío, posición, `pos_ini` y progreso del ciclo (no habla con el robot) |
| `GET /api/posicion` | Posición real con `G93` (409 si el robot está ocupado) |
| `POST /api/mover` | `{"x":..,"y":..,"z":..}` (z opcional) |
| `POST /api/succionar` · `/api/soltar` | Vacío ON · vacío OFF y soplo breve |
| `GET`/`PUT /api/pos_ini` · `POST /api/pos_ini/ir` | Ver · fijar · ir a la posición inicial |
| `POST /api/homing` | `G28` (el robot se mueve) |
| `POST /api/parar` | Parada inmediata (sin token ni esperas) |
| `POST /api/rearmar` | Reinicia el robot tras una parada; después, homing |
| `POST /api/ciclo` · `GET /api/ciclo` · `POST /api/ciclo/cancelar` | Ciclo de anchoas en segundo plano, progreso y cancelar |

Respuestas JSON: `{"ok": true, ...}` o `{"ok": false, "error": "...", "codigo": "..."}`. Códigos HTTP:
400 datos inválidos · 401 token · 409 parado u ocupado (p. ej. orden manual durante un ciclo) ·
422 fuera de rango · 503 sin comunicación con el robot.

La app está en [`android/`](android/README.md). Ábrela con Android Studio.

## Antes de usar el robot real

Revisa en `delta_x/config.py` (marcado como AJUSTAR): puerto USB y baudios, comandos de
succión/homing/parada, límites de X/Y/Z, alturas `z_seguro`/`z_recoger`/`z_soltar` y velocidad.
Los valores por defecto son de ejemplo. En el Delta X 2 la **Z es negativa** (cuanto más negativa,
más abajo) y la velocidad `F` de `G1` va en **mm/s**. Averigua las alturas reales con `G93`
(devuelve la posición actual) y ajusta `limite_z` y las alturas para no chocar con la mesa.
Si el robot usa otro protocolo, solo hay que reescribir `drivers/serie.py`.

## Desarrollo

```
python -m unittest discover tests     # pruebas (no necesitan el robot)
pip install ruff && ruff check .      # revisión del código
```

Las pruebas y `ruff` también se ejecutan en GitHub Actions en cada push y pull request.
