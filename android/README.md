# App Android – RAPPI Anchoas

App en **Kotlin + Jetpack Compose** (Material 3) para controlar el robot Delta X 2 desde una tablet o un
móvil. No habla con el robot directamente: usa la API HTTP del servidor Python (`servidor.py`, en la
raíz del repositorio), que corre en la Raspberry Pi.

## Funciones
Ir a posición (X, Y, Z opcional) · succionar · dejar de succionar · ir a la posición inicial · establecer
y mostrar la posición inicial · homing · rearmar tras una parada · leer la posición real (G93) ·
ciclo de anchoas con progreso · **PARAR TODO** (botón siempre visible).

## Puesta en marcha
1. En la Pi: `python servidor.py --wifi --ip 192.168.101.112` (opcional: `--token CLAVE`).
2. Conecta la tablet a la WiFi de la Pi (red `192.168.102.x`).
3. Abre el proyecto `android/` con Android Studio y ejecútalo en la tablet.
4. En **Ajustes** de la app pon la dirección del servidor (por defecto `http://192.168.102.2:5000`) y el
   token si lo has activado.

Con el emulador de Android Studio, el PC anfitrión es `http://10.0.2.2:5000` (arranca `python servidor.py`
sin robot para probar la interfaz).

## Notas
- La app permite HTTP sin cifrar (`usesCleartextTraffic`), porque la API va por una red local de confianza.
- Diseño responsive: a partir de 720 dp de ancho (tablet) usa dos columnas; en móvil, una.
- Si pierde la conexión, la app avisa de que **PARAR TODO no funcionará**: usa el interruptor físico.
- Sondea el estado cada segundo mientras está en primer plano; la pantalla no se apaga.
- Pruebas de las funciones de formato: `./gradlew test` (`FormatoTest`).

## Pantallas
- **Control**: estado, mover a (x,y), succionar/soltar, posición inicial (ver, fijar, ir).
- **Ciclo**: ciclo de anchoas con progreso y cancelar.
- **Ajustes**: alturas Z (segura, trabajo, recoger, soltar), IP y puerto del robot (la que usa el servidor) y
  dirección/token del servidor. Z e IP se guardan en el servidor (`ajustes.json`).
- **Registro**: últimos avisos y eventos.
En tablet (≥ 720 dp) la navegación es lateral y el contenido va a dos columnas; en móvil, barra inferior.
PARAR TODO está siempre visible.

> El código Kotlin no se ha compilado todavía: si Android Studio da errores, pásamelos y los corrijo.

## Imagen
- Logo de la empresa: `logo-casa-santona.svg` (en la app, `res/drawable-nodpi/logo_casa_santona.png`), en la cabecera de todas las pantallas y en la de arranque.
- Icono de la app: `icono-app.svg` (objetivo de cámara + Delta X + anchoa). Icono adaptable con versión monocroma para iconos temáticos.
- Pantalla de arranque: `ui/PantallaInicio.kt` (1,8 s).
