package es.uca.app_anchoas.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.material3.Button
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import es.uca.app_anchoas.data.CicloEstado
import es.uca.app_anchoas.data.DatosCiclo

/** Pantalla «Ciclo»: progreso y parámetros del ciclo de recogida y dejada de anchoas. */
@Composable
internal fun PantallaCiclo(ui: UiState, vm: RobotViewModel, pedir: (Confirmacion) -> Unit, ancha: Boolean) {
    Columnas(
        ancha = ancha,
        izquierda = { TarjetaProgreso(ui) },
        derecha = { TarjetaCiclo(ui, vm, pedir) },
    )
}

@Composable
private fun TarjetaProgreso(ui: UiState) {
    val ciclo = ui.estado?.ciclo ?: CicloEstado()
    Tarjeta("Progreso del ciclo") {
        val (titulo, detalle) = when (ciclo.estado) {
            "en_curso" -> "En curso" to "Para detenerlo pulsa PARAR TODO."
            "terminado" -> "Terminado" to "El robot ha vuelto a la posición inicial."
            "cancelado" -> "Detenido" to "Para seguir: Rearmar y Homing (pantalla Control)."
            "error" -> "Error" to ciclo.mensaje
            else -> "Sin ciclo en marcha" to "Configura los puntos y pulsa «Iniciar ciclo»."
        }
        Text(titulo, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
        LinearProgressIndicator(
            progress = { if (ciclo.total > 0) ciclo.hechas.toFloat() / ciclo.total else 0f },
            modifier = Modifier.fillMaxWidth().height(12.dp),
        )
        Text(
            "${ciclo.hechas} de ${ciclo.total} anchoas",
            style = MaterialTheme.typography.titleMedium,
        )
        Text(detalle, style = MaterialTheme.typography.bodyMedium)
    }
}

@Composable
private fun TarjetaCiclo(ui: UiState, vm: RobotViewModel, pedir: (Confirmacion) -> Unit) {
    var rx by rememberSaveable { mutableStateOf("") }
    var ry by rememberSaveable { mutableStateOf("") }
    var sx by rememberSaveable { mutableStateOf("") }
    var sy by rememberSaveable { mutableStateOf("") }
    var cantidad by rememberSaveable { mutableStateOf("") }
    var pasoX by rememberSaveable { mutableStateOf("") }
    var zRec by rememberSaveable { mutableStateOf("") }
    var zSol by rememberSaveable { mutableStateOf("") }

    // Valores por defecto del servidor la primera vez que llegan
    LaunchedEffect(ui.config) {
        ui.config?.ciclo?.let { c ->
            if (rx.isEmpty() && ry.isEmpty() && cantidad.isEmpty()) {
                rx = c.recogerX.sinCeros()
                ry = c.recogerY.sinCeros()
                sx = c.soltarX.sinCeros()
                sy = c.soltarY.sinCeros()
                cantidad = c.cantidad.toString()
                pasoX = c.pasoX.sinCeros()
                zRec = c.zRecoger.sinCeros()
                zSol = c.zSoltar.sinCeros()
            }
        }
    }

    // Si se cambian las alturas Z en «Configuración», los campos de Z del ciclo las siguen
    LaunchedEffect(ui.config?.ciclo?.zRecoger, ui.config?.ciclo?.zSoltar) {
        ui.config?.ciclo?.let { c ->
            zRec = c.zRecoger.sinCeros()
            zSol = c.zSoltar.sinCeros()
        }
    }

    val cant = cantidad.trim().toIntOrNull()
    val datos: DatosCiclo? = run {
        val a = rx.aNumero()
        val b = ry.aNumero()
        val c = sx.aNumero()
        val d = sy.aNumero()
        val p = pasoX.aNumero() ?: if (pasoX.isBlank()) 0.0 else null
        val e = zRec.aNumero()
        val f = zSol.aNumero()
        if (a == null || b == null || c == null || d == null || p == null || e == null || f == null ||
            cant == null || cant < 1
        ) {
            null
        } else {
            DatosCiclo(a, b, c, d, cant, p, e, f)
        }
    }

    Tarjeta("Ciclo de anchoas") {
        Text("Recoger", style = MaterialTheme.typography.labelLarge)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            CampoNumero(rx, { rx = it }, "X (mm)", Modifier.weight(1f))
            CampoNumero(ry, { ry = it }, "Y (mm)", Modifier.weight(1f))
            CampoNumero(zRec, { zRec = it }, "Z recoger", Modifier.weight(1f))
        }
        Text("Soltar", style = MaterialTheme.typography.labelLarge)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            CampoNumero(sx, { sx = it }, "X (mm)", Modifier.weight(1f))
            CampoNumero(sy, { sy = it }, "Y (mm)", Modifier.weight(1f))
            CampoNumero(zSol, { zSol = it }, "Z soltar", Modifier.weight(1f))
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            CampoNumero(cantidad, { cantidad = it.filter { ch -> ch.isDigit() } }, "Anchoas", Modifier.weight(1f))
            CampoNumero(pasoX, { pasoX = it }, "Paso en X (mm)", Modifier.weight(1f))
        }
        ui.config?.let {
            Text(
                "Z segura: ${it.zSeguro.sinCeros()} · Si Z recoger o Z soltar son iguales a la Z segura, el robot no baja. " +
                    "Las alturas por defecto se cambian en «Ajustes».",
                style = MaterialTheme.typography.bodySmall,
            )
        }
        Button(
            onClick = {
                datos?.let { d ->
                    pedir(
                        Confirmacion(
                            "Iniciar ciclo",
                            "El robot moverá ${d.cantidad} anchoa(s) de (X ${d.recogerX.sinCeros()}, Y ${d.recogerY.sinCeros()}) " +
                                "a (X ${d.soltarX.sinCeros()}, Y ${d.soltarY.sinCeros()}).\n" +
                                "Deja libre la zona y ten cerca el botón PARAR TODO.",
                        ) { vm.iniciarCiclo(d) },
                    )
                }
            },
            enabled = ui.puedeOrdenar && datos != null,
            modifier = Modifier.fillMaxWidth(),
        ) { Text("Iniciar ciclo") }
    }
}
