package es.uca.app_anchoas.data

import android.content.Context

/** Dirección del servidor y token, guardados en el dispositivo. */
class Ajustes(contexto: Context) {
    private val prefs = contexto.getSharedPreferences("ajustes", Context.MODE_PRIVATE)

    var servidor: String
        get() = prefs.getString("servidor", SERVIDOR_DEFECTO) ?: SERVIDOR_DEFECTO
        set(valor) = prefs.edit().putString("servidor", valor).apply()

    var token: String
        get() = prefs.getString("token", "") ?: ""
        set(valor) = prefs.edit().putString("token", valor).apply()

    companion object {
        // La Raspberry Pi en su propia WiFi (ajústala en la pantalla de ajustes)
        const val SERVIDOR_DEFECTO = "http://192.168.102.2:5000"
    }
}

/** "192.168.1.5:5000" -> "http://192.168.1.5:5000"; quita espacios y barras finales. */
fun normalizarServidor(texto: String): String {
    val t = texto.trim().trimEnd('/')
    return if (t.startsWith("http://") || t.startsWith("https://")) t else "http://$t"
}
