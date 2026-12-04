package es.uca.app_anchoas.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.size
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import es.uca.app_anchoas.data.Pos

/** Pantalla «Control»: estado, ir a posición, ventosa y posición inicial. */
@Composable
internal fun PantallaManual(ui: UiState, vm: RobotViewModel, pedir: (Confirmacion) -> Unit, ancha: Boolean) {
    Columnas(
        ancha = ancha,
        izquierda = {
            TarjetaEstado(ui, vm, pedir)
            TarjetaVacio(ui, vm)
        },
        derecha = {
            TarjetaMover(ui, vm)
            TarjetaPosIni(ui, vm)
        },
    )
}

@Composable
private fun TarjetaEstado(ui: UiState, vm: RobotViewModel, pedir: (Confirmacion) -> Unit) {
    Tarjeta("Estado del robot") {
        val e = ui.estado
        Dato("Vacío", if (e?.succionando == true) "Succionando" else "Apagado")
        Dato("Posición (última orden)", e?.posActual.texto())
        Dato("Posición real (G93)", ui.posReal.texto())
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
            OutlinedButton(onClick = vm::leerPosicionReal, enabled = ui.puedeOrdenar, modifier = Modifier.weight(1f)) {
                Text("Leer posición")
            }
            OutlinedButton(
                onClick = {
                    pedir(
                        Confirmacion(
                            "Homing",
                            "El robot se moverá a su posición de referencia. Deja libre la zona de trabajo.",
                            vm::homing,
                        ),
                    )
                },
                enabled = ui.puedeOrdenar,
                modifier = Modifier.weight(1f),
            ) { Text("Homing") }
            if (ui.ocupado) CircularProgressIndicator(Modifier.size(24.dp))
        }
        if (ui.parado) {
            Button(
                onClick = {
                    pedir(
                        Confirmacion(
                            "Rearmar",
                            "Se reiniciará el robot (tarda unos segundos). Después tendrás que hacer Homing.",
                            vm::rearmar,
                        ),
                    )
                },
                enabled = ui.conectado == true && !ui.ocupado && !ui.cicloEnCurso,
                modifier = Modifier.fillMaxWidth(),
            ) { Text("Rearmar") }
        }
    }
}

@Composable
private fun TarjetaMover(ui: UiState, vm: RobotViewModel) {
    var x by rememberSaveable { mutableStateOf("") }
    var y by rememberSaveable { mutableStateOf("") }
    var z by rememberSaveable { mutableStateOf("") }
    val xn = x.aNumero()
    val yn = y.aNumero()
    val zValida = z.isBlank() || z.aNumero() != null

    Tarjeta("Ir a posición") {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            CampoNumero(x, { x = it }, "X (mm)", Modifier.weight(1f))
            CampoNumero(y, { y = it }, "Y (mm)", Modifier.weight(1f))
            CampoNumero(z, { z = it }, "Z (opc.)", Modifier.weight(1f))
        }
        ui.config?.let { c ->
            Text(
                "Rango seguro: X ${c.limX.texto()} · Y ${c.limY.texto()} · Z ${c.limZ.texto()}\n" +
                    "Z vacía = Z de trabajo (${c.zTrabajo.sinCeros()})",
                style = MaterialTheme.typography.bodySmall,
            )
        }
        Button(
            onClick = { if (xn != null && yn != null) vm.mover(xn, yn, z.aNumero()) },
            enabled = ui.puedeOrdenar && xn != null && yn != null && zValida,
            modifier = Modifier.fillMaxWidth(),
        ) { Text("Ir") }
    }
}

@Composable
private fun TarjetaVacio(ui: UiState, vm: RobotViewModel) {
    Tarjeta("Ventosa") {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = vm::succionar, enabled = ui.puedeOrdenar, modifier = Modifier.weight(1f)) {
                Text("Succionar")
            }
            OutlinedButton(onClick = vm::dejarDeSuccionar, enabled = ui.puedeOrdenar, modifier = Modifier.weight(1f)) {
                Text("Dejar de succionar")
            }
        }
        Text(
            "Succionar espera unos segundos para asegurar el agarre. Dejar de succionar da un soplo breve para despegar la anchoa.",
            style = MaterialTheme.typography.bodySmall,
        )
    }
}

@Composable
private fun TarjetaPosIni(ui: UiState, vm: RobotViewModel) {
    var x by rememberSaveable { mutableStateOf("") }
    var y by rememberSaveable { mutableStateOf("") }
    var z by rememberSaveable { mutableStateOf("") }
    val actual = ui.estado?.posIni

    // Rellenar los campos con la posición inicial actual la primera vez que llega
    LaunchedEffect(actual) {
        if (actual != null && x.isEmpty() && y.isEmpty() && z.isEmpty()) {
            x = actual.x.sinCeros()
            y = actual.y.sinCeros()
            z = actual.z.sinCeros()
        }
    }
    val xn = x.aNumero()
    val yn = y.aNumero()
    val zn = z.aNumero()

    Tarjeta("Posición inicial (pos_ini)") {
        Dato("Actual", actual.texto())
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedButton(
                onClick = vm::mostrarPosIni,
                enabled = ui.conectado == true && !ui.ocupado,
                modifier = Modifier.weight(1f),
            ) { Text("Mostrar") }
            Button(onClick = vm::irAPosIni, enabled = ui.puedeOrdenar, modifier = Modifier.weight(1f)) {
                Text("Ir a pos_ini")
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            CampoNumero(x, { x = it }, "X (mm)", Modifier.weight(1f))
            CampoNumero(y, { y = it }, "Y (mm)", Modifier.weight(1f))
            CampoNumero(z, { z = it }, "Z (mm)", Modifier.weight(1f))
        }
        OutlinedButton(
            onClick = { if (xn != null && yn != null && zn != null) vm.establecerPosIni(Pos(xn, yn, zn)) },
            enabled = ui.conectado == true && !ui.ocupado && !ui.cicloEnCurso && xn != null && yn != null && zn != null,
            modifier = Modifier.fillMaxWidth(),
        ) { Text("Establecer como posición inicial") }
    }
}
