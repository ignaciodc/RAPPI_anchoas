package es.uca.app_anchoas.data

/** Posición en mm. En el Delta X 2 la Z es negativa (cuanto más negativa, más abajo). */
data class Pos(val x: Double, val y: Double, val z: Double)

data class CicloEstado(
    val estado: String = "inactivo", // inactivo | en_curso | terminado | cancelado | error
    val hechas: Int = 0,
    val total: Int = 0,
    val mensaje: String = "",
) {
    val enCurso: Boolean get() = estado == "en_curso"
}

data class EstadoRobot(
    val parado: Boolean,
    val succionando: Boolean,
    val posActual: Pos?,
    val posIni: Pos?,
    val ciclo: CicloEstado,
)

data class Rango(val min: Double, val max: Double)

/** Parámetros de un ciclo de recogida y dejada de anchoas. */
data class DatosCiclo(
    val recogerX: Double,
    val recogerY: Double,
    val soltarX: Double,
    val soltarY: Double,
    val cantidad: Int,
    val pasoX: Double,
    val zRecoger: Double,
    val zSoltar: Double,
)

/** Con qué está conectado el servidor: tipo = wifi | usb | simulado. `editable`: se puede cambiar la IP. */
data class ConexionRobot(
    val tipo: String,
    val ip: String,
    val puerto: Int,
    val editable: Boolean,
)

data class Configuracion(
    val limX: Rango,
    val limY: Rango,
    val limZ: Rango,
    val zSeguro: Double,
    val zTrabajo: Double,
    val velocidad: Double,
    val robot: ConexionRobot,
    val ciclo: DatosCiclo,
)

/** Error al hablar con el servidor. `codigo` es el de la API (fuera_de_rango, parado, ocupado...). */
class ApiException(mensaje: String, val codigo: String = "", val http: Int = 0) : Exception(mensaje)
