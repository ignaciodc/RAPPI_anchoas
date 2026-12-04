package es.uca.app_anchoas.ui

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import es.uca.app_anchoas.data.Ajustes
import es.uca.app_anchoas.data.ApiException
import es.uca.app_anchoas.data.CicloEstado
import es.uca.app_anchoas.data.Configuracion
import es.uca.app_anchoas.data.DatosCiclo
import es.uca.app_anchoas.data.EstadoRobot
import es.uca.app_anchoas.data.Pos
import es.uca.app_anchoas.data.RobotApi
import es.uca.app_anchoas.data.normalizarServidor
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import java.time.LocalTime
import java.time.format.DateTimeFormatter

data class UiState(
    val servidor: String,
    val token: String,
    /** null = aún no se ha intentado; true/false = resultado del último sondeo. */
    val conectado: Boolean? = null,
    val errorConexion: String? = null,
    val estado: EstadoRobot? = null,
    val config: Configuracion? = null,
    val posReal: Pos? = null,
    /** Últimos eventos (el más reciente primero), para la pantalla «Registro». */
    val registro: List<String> = emptyList(),
    /** Hay una orden manual en curso (se deshabilitan los botones, pero NUNCA el de parar). */
    val ocupado: Boolean = false,
) {
    val cicloEnCurso: Boolean get() = estado?.ciclo?.enCurso == true
    val parado: Boolean get() = estado?.parado == true

    /** Se pueden mandar órdenes de movimiento/efector. */
    val puedeOrdenar: Boolean get() = conectado == true && !ocupado && !cicloEnCurso && !parado
}

class RobotViewModel(app: Application) : AndroidViewModel(app) {
    private val ajustes = Ajustes(app)
    private var api = RobotApi(ajustes.servidor, ajustes.token)

    private val _ui = MutableStateFlow(UiState(servidor = ajustes.servidor, token = ajustes.token))
    val ui: StateFlow<UiState> = _ui.asStateFlow()

    private val _mensajes = MutableSharedFlow<String>(extraBufferCapacity = 16)
    val mensajes: SharedFlow<String> = _mensajes.asSharedFlow()

    private var sondeo: Job? = null

    // ----- sondeo del estado -----------------------------------------------------------------
    /** Se llama al ponerse la app en primer plano. */
    fun iniciarSondeo() {
        if (sondeo?.isActive == true) return
        sondeo = viewModelScope.launch {
            while (isActive) {
                refrescar()
                delay(1_000)
            }
        }
    }

    /** Se llama al pasar la app a segundo plano (no hace falta sondear). */
    fun detenerSondeo() {
        sondeo?.cancel()
        sondeo = null
    }

    private suspend fun refrescar() {
        try {
            val estado = api.estado()
            val antes = _ui.value
            _ui.update { it.copy(conectado = true, errorConexion = null, estado = estado) }
            if (antes.conectado == false) registrar("Conectado con el servidor")
            if (antes.estado?.parado == false && estado.parado) registrar("Robot parado")
            avisarCambioDeCiclo(antes.estado?.ciclo, estado.ciclo)
            if (_ui.value.config == null) {
                _ui.update { it.copy(config = api.configuracion()) }
            }
        } catch (e: ApiException) {
            val antes = _ui.value.conectado
            _ui.update { it.copy(conectado = false, errorConexion = e.message) }
            if (antes != false) registrar("Sin conexión: ${e.message}")
        }
    }

    private fun avisarCambioDeCiclo(antes: CicloEstado?, ahora: CicloEstado) {
        if (antes == null || antes.estado == ahora.estado) return
        when (ahora.estado) {
            "terminado" -> avisar("Ciclo terminado: ${ahora.hechas}/${ahora.total} anchoas")
            "cancelado" -> avisar("Ciclo detenido")
            "error" -> avisar("Error en el ciclo: ${ahora.mensaje}")
        }
    }

    /** Apunta un evento en el registro (sin mostrarlo en pantalla). */
    private fun registrar(texto: String) {
        val hora = LocalTime.now().format(FORMATO_HORA)
        _ui.update { it.copy(registro = (listOf("$hora  $texto") + it.registro).take(MAX_REGISTRO)) }
    }

    /** Muestra un aviso (snackbar) y lo apunta en el registro. */
    private fun avisar(texto: String) {
        _mensajes.tryEmit(texto)
        registrar(texto)
    }

    fun limpiarRegistro() {
        _ui.update { it.copy(registro = emptyList()) }
    }

    // ----- ajustes ---------------------------------------------------------------------------------
    fun guardarAjustes(servidor: String, token: String) {
        val url = normalizarServidor(servidor)
        ajustes.servidor = url
        ajustes.token = token.trim()
        api = RobotApi(url, token.trim())
        _ui.update {
            it.copy(servidor = url, token = token.trim(), conectado = null, errorConexion = null, config = null, estado = null)
        }
        viewModelScope.launch { refrescar() }
    }

    // ----- órdenes -----------------------------------------------------------------------------------
    fun mover(x: Double, y: Double, z: Double?) = accion("Movimiento hecho") { api.mover(x, y, z) }

    fun succionar() = accion("Succionando") { api.succionar() }

    fun dejarDeSuccionar() = accion("Anchoa suelta") { api.soltar() }

    fun irAPosIni() = accion("En la posición inicial") { api.irPosIni() }

    fun establecerPosIni(p: Pos) = accion("Posición inicial guardada") { api.fijarPosIni(p) }

    fun mostrarPosIni() = accion(null) {
        avisar("pos_ini = ${api.posIni().texto()}")
    }

    fun homing() = accion("Homing hecho") { api.homing() }

    fun rearmar() = accion("Robot rearmado: haz homing antes de mover") { api.rearmar() }

    fun leerPosicionReal() = accion(null) {
        val p = api.posicionReal()
        _ui.update { it.copy(posReal = p) }
    }

    fun guardarAlturas(zSeguro: Double, zTrabajo: Double, zRecoger: Double, zSoltar: Double) =
        accion("Alturas Z guardadas") {
            api.fijarAlturas(zSeguro, zTrabajo, zRecoger, zSoltar)
            _ui.update { it.copy(config = api.configuracion()) }
        }

    fun cambiarIpRobot(ip: String, puerto: Int) = accion("Robot conectado en ${ip.trim()}:$puerto") {
        api.cambiarConexion(ip.trim(), puerto)
        _ui.update { it.copy(config = api.configuracion(), posReal = null) }
    }

    fun iniciarCiclo(d: DatosCiclo) = accion("Ciclo iniciado") { api.iniciarCiclo(d) }

    /**
     * PARADA. No pasa por `accion`: no espera a que acabe otra orden ni se deshabilita nunca.
     * Si el servidor no responde se avisa con claridad, porque entonces el robot NO se ha parado.
     */
    fun parar() {
        viewModelScope.launch {
            try {
                api.parar()
                avisar("Robot detenido. Para seguir: Rearmar y Homing")
            } catch (e: ApiException) {
                avisar("¡NO SE PUDO PARAR! Usa el interruptor físico. (${e.message})")
            } finally {
                refrescar()
            }
        }
    }

    private fun accion(exito: String?, bloque: suspend () -> Unit) {
        if (_ui.value.ocupado) return
        viewModelScope.launch {
            _ui.update { it.copy(ocupado = true) }
            try {
                bloque()
                if (exito != null) avisar(exito)
            } catch (e: ApiException) {
                avisar(e.message ?: "Error")
            } finally {
                _ui.update { it.copy(ocupado = false) }
                refrescar()
            }
        }
    }

    private companion object {
        val FORMATO_HORA: DateTimeFormatter = DateTimeFormatter.ofPattern("HH:mm:ss")
        const val MAX_REGISTRO = 100
    }
}
