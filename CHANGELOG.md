# Cambios

## 0.7.0
- **Imagen:** logo de Casa Santoña en la cabecera, icono propio de la app y pantalla de arranque.
- **Alturas Z e IP del robot desde la app:** `PUT /api/configuracion` y `PUT /api/robot/conexion`; se validan
  (límites de `config.py`, z_recoger/z_soltar <= z_seguro, IP/host válidos), se rechazan (409) con un ciclo en curso
  y se guardan en `ajustes.json` (ignorado por git) para el próximo arranque. Si la nueva IP no responde,
  se mantiene la conexión anterior. `GET /api/configuracion` incluye el bloque `robot`.
- **App Android reorganizada en pantallas:** Control, Ciclo, Ajustes (Z, IP del robot, servidor/token) y Registro;
  barra lateral en tablet, inferior en móvil; PARAR TODO siempre visible.
- El código Kotlin aún no se ha compilado en Android Studio.

## 0.6.0
- **API HTTP (Flask)** para la app Android: `delta_x/servidor.py` + `servidor.py` (arranque). Endpoints: estado,
  posición real (G93), mover, succionar, soltar, pos_ini (ver/fijar/ir), homing, parar, rearmar, ciclo con
  progreso y configuración. `/api/parar` no espera a ninguna otra orden y no pide token; el estado no habla con
  el robot (se puede sondear sin interferir). Las órdenes manuales se rechazan (409) con un ciclo en curso.
- Token opcional (`--token` o `RAPPI_TOKEN`, cabecera `X-Token`).
- `ciclo_anchoas` acepta un callback de progreso; `RobotDeltaX.leer_posicion()` (G93) y `pos_ini`;
  los drivers tienen `consultar()` para comandos que responden sin `Ok` (G93).
- **App Android** (Kotlin + Jetpack Compose) en `android/`: todas las funciones de la API, 2 columnas en
  tablet y 1 en móvil, botón PARAR TODO siempre visible, ajustes de servidor y token.
- 94 pruebas (servidor con robot simulado, parada en pleno ciclo, token, rangos).

## 0.5.0
- **Comunicación por WiFi/red comprobada:** el Delta X 2 acepta G-code por **TCP, puerto 12345** (con el
  robot en `192.168.101.112`, detrás de una Raspberry Pi): `IsDelta` -> `YesDelta`, `G93` y `Ok` como por USB.
- Nuevo `DriverWifi` (`delta_x/drivers/wifi.py`): lee por líneas y descarta las líneas vacías que el robot
  manda de más, tira lo pendiente antes de cada envío, falla al instante con `Unknown:Gcode!` y reconecta.
- `main.py`: nuevas opciones `--wifi` y `--ip` (la IP por defecto sale de `config.py`).
- `config.py`: `ip_robot` y `puerto_tcp`.
- Nuevo `diagnostico_wifi.py` (escáner de puertos con `--todos`, prueba `IsDelta` y terminal TCP).
- 74 pruebas, con un robot falso por TCP.

## 0.4.1
- **Corrección:** Ctrl+C en la pregunta «¿Empezar? (s/n)» enviaba `Emergency:Stop` al robot aunque no se
  hubiera movido nada (lo dejaba parado y obligaba a hacer Reset). Ahora solo cancela.
- **Corrección:** instalado como paquete (`pip install .`), `pos_ini.json` se escribía dentro de
  `site-packages`. Ahora va junto al proyecto si se ejecuta desde el código fuente y a `~/.delta_x/` si no.
- README: la posición inicial por defecto es (0, 0, -768), no (0, 0, 0).
- Preparado para GitHub: `.gitignore`, `.gitattributes`, `pyproject.toml`, pruebas y `ruff` en
  GitHub Actions, y README con instalación y aviso de seguridad.
- Nuevas pruebas de `main.py`, de la ruta de `pos_ini.json` y del almacén de posición.
- Código: `ruff` sin avisos, y eliminado el parámetro sin usar de `mostrar_plan`.


## 0.4.0
- Nuevo `delta_x/ciclo.py`: el bucle de tu script (recoger, subir, ir al punto de dejada, soltar con
  soplo, subir) para varias anchoas de una fila, con `paso_x` entre ellas.
- `main.py` acepta tus valores por argumentos (`--recoger`, `--soltar`, `--z-recoger`, `--z-soltar`,
  `--cantidad`, `--paso-x`), enseña el plan y pide confirmación antes de mover el robot real.
- Se validan TODOS los puntos del ciclo antes de mover nada: si alguno está fuera de rango, no se mueve.
- Si hay un error durante el ciclo, se apagan vacío y soplo.

## 0.3.0
- **Vacío y soplo con el pin como parámetro**, según tu script del SDK: `M03 D7` / `M05 D7` (vacío) y
  `M03 D6` / `M05 D6` (soplo). El `M03` a secas respondía `ok` pero no activaba nada.
- `succionar()`: apaga el soplo, enciende el vacío y espera 5 s (agarre). `dejar_de_succionar()`: apaga
  el vacío y da 1 s de soplo para despegar la anchoa. `parar_todo()` apaga vacío y soplo.
- Z de seguridad -768 (la de tu script) y límite superior -728 (punto de partida tras el homing).
  `z_trabajo` es provisional (= `z_seguro`, no desciende): hay que poner la Z de recogida real.
- Opción `w_fijo` para añadir el eje W a cada `G1`, como en tu script.
- Comprobado: el `Ok` de un `G1` llega al terminar el movimiento; `F` va en mm/s.

## 0.2.3
- Comprobado en el robot: `Emergency:Reset` responde `Delta:Reset` y **reinicia el robot**; su USB se
  desconecta unos segundos. `rearmar()` ahora reconecta el puerto solo (`DriverSerie.reconectar()`).
- `diagnostico_usb.py` ya no termina con un traceback si se pierde la conexión: avisa y explica qué hacer.
- `diagnostico_usb.py` muestra el tiempo de cada respuesta y espera hasta 30 s tras G28/G1 (para saber cuándo responde el robot).

## 0.2.2
- Comprobado en el robot: `M360` da `Unknown:Gcode!`, así que `cmd_efector` es `None` por defecto
  (antes el programa habría fallado al arrancar).
- La parada se envía sin espacio, `Emergency:Stop` (el robot responde `Delta:Stop`).
- `M03` responde `ok` pero la válvula no se activa: pendiente de resolver (ver abajo).

## 0.2.1
- Parada de emergencia con la señal del firmware del Delta X 2: `parar_todo()` envía
  `Emergency: Stop` y apaga la succión; `rearmar()` envía `Emergency: Reset`.

## 0.2.0
- Conexión por **USB** (puerto serie) con `DriverSerie`; se elimina el driver Ethernet.
- Adaptado al firmware del **Delta X 2** (no es Marlin): succión con `M03`/`M05`,
  homing con `G28`; ya no se usan `M42`, `M400`, `M112` ni `M999`.
- Un `Unknown:Gcode!` del robot falla al instante con un mensaje claro.
- Z negativa y velocidad en mm/s (valores por defecto de ejemplo, ajustar en `config.py`).
- Posición inicial por defecto (0, 0, -300), porque (0, 0, 0) no es alcanzable.
- `inicializar()` selecciona el efector de vacío (`M360 E0`) al empezar.
- Esperas configurables tras succionar y tras soltar (aire comprimido).
- Nuevo `diagnostico_usb.py` (terminal USB) y opción `--debug` en `main.py`.
- Nuevo `homing()` y opción `--homing` en `main.py`.

## Pendiente
- Tras `Emergency:Reset` hace falta un `G28` (homing) antes de mover: comprobarlo en el robot.
- Comprobar en el robot `M03 D7`/`M05 D7` y `M03 D6`/`M05 D6` desde el terminal.
- Primera prueba real del ciclo con tus valores (empezar con una sola anchoa, `--cantidad 1`).
- Comprobar en el robot real: alturas Z, límites X/Y y momento en que responde `Ok`.
