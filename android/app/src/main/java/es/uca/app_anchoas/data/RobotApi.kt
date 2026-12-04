package es.uca.app_anchoas.data

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONException
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

/**
 * Cliente de la API HTTP del robot (servidor Flask en la Raspberry Pi).
 * Usa solo HttpURLConnection y org.json, que ya vienen con Android.
 */
class RobotApi(servidor: String, private val token: String) {
    private val base = servidor.trimEnd('/') + "/api"

    // ----- lectura -------------------------------------------------------------------------
    suspend fun estado(): EstadoRobot = leer("/estado") { o ->
        EstadoRobot(
            parado = o.getBoolean("parado"),
            succionando = o.getBoolean("succionando"),
            posActual = o.posOpt("pos_actual"),
            posIni = o.posOpt("pos_ini"),
            ciclo = o.getJSONObject("ciclo").ciclo(),
        )
    }

    suspend fun configuracion(): Configuracion = leer("/configuracion") { o -> parsearConfiguracion(o) }

    private fun parsearConfiguracion(o: JSONObject): Configuracion {
        val lim = o.getJSONObject("limites")
        val c = o.getJSONObject("ciclo")
        val rec = c.getJSONObject("recoger")
        val sol = c.getJSONObject("soltar")
        val r = o.getJSONObject("robot")
        return Configuracion(
            limX = lim.rango("x"),
            limY = lim.rango("y"),
            limZ = lim.rango("z"),
            zSeguro = o.getDouble("z_seguro"),
            zTrabajo = o.getDouble("z_trabajo"),
            velocidad = o.getDouble("velocidad"),
            robot = ConexionRobot(
                tipo = r.optString("tipo", "desconocido"),
                ip = r.optString("ip", ""),
                puerto = r.optInt("puerto", 0),
                editable = r.optBoolean("editable", false),
            ),
            ciclo = DatosCiclo(
                recogerX = rec.getDouble("x"),
                recogerY = rec.getDouble("y"),
                soltarX = sol.getDouble("x"),
                soltarY = sol.getDouble("y"),
                cantidad = c.getInt("cantidad"),
                pasoX = c.getDouble("paso_x"),
                zRecoger = c.getDouble("z_recoger"),
                zSoltar = c.getDouble("z_soltar"),
            ),
        )
    }

    /** Posición real del robot (G93). Falla con "ocupado" si está moviéndose. */
    suspend fun posicionReal(): Pos = leer("/posicion", lecturaMs = 15_000) { o ->
        o.posOpt("posicion") ?: throw JSONException("sin posicion")
    }

    suspend fun posIni(): Pos = leer("/pos_ini") { o -> o.posOpt("pos_ini") ?: throw JSONException("sin pos_ini") }

    // ----- órdenes ---------------------------------------------------------------------------
    suspend fun mover(x: Double, y: Double, z: Double?) {
        val cuerpo = JSONObject().put("x", x).put("y", y)
        if (z != null) cuerpo.put("z", z)
        llamar("POST", "/mover", cuerpo, lecturaMs = LARGO)
    }

    suspend fun succionar() {
        llamar("POST", "/succionar", null, lecturaMs = LARGO)
    }

    suspend fun soltar() {
        llamar("POST", "/soltar", null, lecturaMs = LARGO)
    }

    suspend fun fijarPosIni(p: Pos) {
        llamar("PUT", "/pos_ini", JSONObject().put("x", p.x).put("y", p.y).put("z", p.z))
    }

    suspend fun irPosIni() {
        llamar("POST", "/pos_ini/ir", null, lecturaMs = LARGO)
    }

    suspend fun homing() {
        llamar("POST", "/homing", null, lecturaMs = LARGO)
    }

    suspend fun rearmar() {
        llamar("POST", "/rearmar", null, lecturaMs = 90_000)
    }

    suspend fun iniciarCiclo(d: DatosCiclo) {
        val cuerpo = JSONObject()
            .put("recoger", JSONObject().put("x", d.recogerX).put("y", d.recogerY))
            .put("soltar", JSONObject().put("x", d.soltarX).put("y", d.soltarY))
            .put("cantidad", d.cantidad)
            .put("paso_x", d.pasoX)
            .put("z_recoger", d.zRecoger)
            .put("z_soltar", d.zSoltar)
        llamar("POST", "/ciclo", cuerpo)
    }

    /** Cambia las alturas Z. El servidor valida el rango y las guarda (sobreviven a un reinicio). */
    suspend fun fijarAlturas(zSeguro: Double, zTrabajo: Double, zRecoger: Double, zSoltar: Double) {
        val cuerpo = JSONObject()
            .put("z_seguro", zSeguro)
            .put("z_trabajo", zTrabajo)
            .put("z_recoger", zRecoger)
            .put("z_soltar", zSoltar)
        llamar("PUT", "/configuracion", cuerpo)
    }

    /** Cambia la IP/puerto con los que el SERVIDOR habla con el robot (no la dirección del servidor). */
    suspend fun cambiarConexion(ip: String, puerto: Int) {
        llamar("PUT", "/robot/conexion", JSONObject().put("ip", ip).put("puerto", puerto), lecturaMs = 45_000)
    }

    /** Parada inmediata. Tiempos cortos: si el servidor no responde, hay que saberlo ya. */
    suspend fun parar() {
        llamar("POST", "/parar", null, conexionMs = 2_000, lecturaMs = 4_000)
    }

    // ----- HTTP --------------------------------------------------------------------------------
    private suspend fun <T> leer(
        ruta: String,
        lecturaMs: Int = 8_000,
        convertir: (JSONObject) -> T,
    ): T {
        val json = llamar("GET", ruta, null, lecturaMs = lecturaMs)
        try {
            return convertir(json)
        } catch (e: JSONException) {
            throw ApiException("Respuesta inesperada del servidor en $ruta", "respuesta_invalida")
        }
    }

    private suspend fun llamar(
        metodo: String,
        ruta: String,
        cuerpo: JSONObject?,
        conexionMs: Int = 3_000,
        lecturaMs: Int = 10_000,
    ): JSONObject = withContext(Dispatchers.IO) {
        var conexion: HttpURLConnection? = null
        try {
            conexion = URL(base + ruta).openConnection() as HttpURLConnection
            conexion.requestMethod = metodo
            conexion.connectTimeout = conexionMs
            conexion.readTimeout = lecturaMs
            conexion.setRequestProperty("Accept", "application/json")
            if (token.isNotBlank()) conexion.setRequestProperty("X-Token", token)
            if (cuerpo != null) {
                conexion.doOutput = true
                conexion.setRequestProperty("Content-Type", "application/json; charset=utf-8")
                conexion.outputStream.use { it.write(cuerpo.toString().toByteArray(Charsets.UTF_8)) }
            }
            val http = conexion.responseCode
            val flujo = if (http in 200..299) conexion.inputStream else conexion.errorStream
            val texto = flujo?.bufferedReader(Charsets.UTF_8)?.use { it.readText() }.orEmpty()
            val json = try {
                JSONObject(texto)
            } catch (e: JSONException) {
                throw ApiException("Respuesta no válida del servidor (HTTP $http)", "respuesta_invalida", http)
            }
            if (!json.optBoolean("ok", false)) {
                throw ApiException(
                    json.optString("error", "Error HTTP $http"),
                    json.optString("codigo", ""),
                    http,
                )
            }
            json
        } catch (e: IOException) {
            throw ApiException("Sin conexión con el servidor: ${e.message ?: e.javaClass.simpleName}", "sin_conexion")
        } finally {
            conexion?.disconnect()
        }
    }

    private companion object {
        const val LARGO = 60_000 // un movimiento, la succión (5 s) o el homing pueden tardar
    }
}

private fun JSONObject.posOpt(clave: String): Pos? {
    val o = optJSONObject(clave) ?: return null
    return Pos(o.getDouble("x"), o.getDouble("y"), o.getDouble("z"))
}

private fun JSONObject.rango(clave: String): Rango {
    val a = getJSONArray(clave)
    return Rango(a.getDouble(0), a.getDouble(1))
}

private fun JSONObject.ciclo(): CicloEstado = CicloEstado(
    estado = optString("estado", "inactivo"),
    hechas = optInt("hechas", 0),
    total = optInt("total", 0),
    mensaje = optString("mensaje", ""),
)
