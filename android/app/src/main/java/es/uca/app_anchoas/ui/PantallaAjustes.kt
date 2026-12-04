package es.uca.app_anchoas.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp

/** Pantalla «Ajustes»: alturas Z, IP del robot y dirección del servidor. */
@Composable
internal fun PantallaAjustes(ui: UiState, vm: RobotViewModel, pedir: (Confirmacion) -> Unit, ancha: Boolean) {
    Columnas(
        ancha = ancha,
        izquierda = {
            TarjetaServidor(ui, vm)
            TarjetaConexionRobot(ui, vm, pedir)
        },
        derecha = {
            TarjetaAlturas(ui, vm)
        },
    )
}

/** Dirección del servidor Python (Raspberry Pi) a la que se conecta la app, y su token. */
@Composable
private fun TarjetaServidor(ui: UiState, vm: RobotViewModel) {
    var servidor by rememberSaveable { mutableStateOf(ui.servidor) }
    var token by rememberSaveable { mutableStateOf(ui.token) }

    Tarjeta("Servidor (Raspberry Pi)") {
        Text(
            "Dirección de la API. La tablet debe estar en la misma WiFi que la Pi.",
            style = MaterialTheme.typography.bodyMedium,
        )
        OutlinedTextField(
            value = servidor,
            onValueChange = { servidor = it },
            label = { Text("Servidor, p. ej. http://192.168.102.2:5000") },
            singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
            modifier = Modifier.fillMaxWidth(),
        )
        OutlinedTextField(
            value = token,
            onValueChange = { token = it },
            label = { Text("Token (si el servidor lo exige)") },
            singleLine = true,
            visualTransformation = PasswordVisualTransformation(),
            modifier = Modifier.fillMaxWidth(),
        )
        Text(
            when (ui.conectado) {
                true -> "Estado: conectado con ${ui.servidor}"
                false -> "Estado: sin conexión (${ui.errorConexion ?: "sin respuesta"})"
                null -> "Estado: conectando…"
            },
            style = MaterialTheme.typography.bodySmall,
        )
        Button(
            onClick = { vm.guardarAjustes(servidor, token) },
            enabled = servidor.isNotBlank(),
            modifier = Modifier.fillMaxWidth(),
        ) { Text("Guardar y conectar") }
    }
}

/** IP y puerto con los que el SERVIDOR habla con el robot (no la dirección del servidor). */
@Composable
private fun TarjetaConexionRobot(ui: UiState, vm: RobotViewModel, pedir: (Confirmacion) -> Unit) {
    var ip by rememberSaveable { mutableStateOf("") }
    var puerto by rememberSaveable { mutableStateOf("") }
    val cfg = ui.config
    val robot = cfg?.robot

    LaunchedEffect(robot?.ip, robot?.puerto) {
        robot?.let {
            ip = it.ip
            puerto = if (it.puerto > 0) it.puerto.toString() else ""
        }
    }
    val puertoN = puerto.trim().toIntOrNull()
    val puedeEditar = ui.conectado == true && !ui.ocupado && !ui.cicloEnCurso

    Tarjeta("Robot Delta X") {
        val descripcion = when (robot?.tipo) {
            null -> "Sin datos todavía (conecta con el servidor)"
            "wifi" -> "WiFi/red · ${robot.ip}:${robot.puerto}"
            "usb" -> "USB: no tiene IP que cambiar"
            "simulado" -> "Simulación (sin robot) · ${robot.ip}:${robot.puerto}"
            else -> robot.tipo
        }
        Dato("Conexión", descripcion)
        if (robot?.editable == true) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedTextField(
                    value = ip,
                    onValueChange = { ip = it.filter { c -> !c.isWhitespace() } },
                    label = { Text("IP del robot") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
                    modifier = Modifier.weight(2f),
                )
                OutlinedTextField(
                    value = puerto,
                    onValueChange = { puerto = it.filter { c -> c.isDigit() } },
                    label = { Text("Puerto") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                    modifier = Modifier.weight(1f),
                )
            }
            OutlinedButton(
                onClick = {
                    if (ip.isNotBlank() && puertoN != null) {
                        pedir(
                            Confirmacion(
                                "Cambiar la IP del robot",
                                "El servidor se conectará con el robot en ${ip.trim()}:$puertoN. " +
                                    "Tarda unos segundos; si no responde, se mantiene la conexión actual.",
                            ) { vm.cambiarIpRobot(ip, puertoN) },
                        )
                    }
                },
                enabled = puedeEditar && ip.isNotBlank() && puertoN != null && puertoN in 1..65535,
                modifier = Modifier.fillMaxWidth(),
            ) { Text("Cambiar IP del robot") }
        }
        Text(
            "Se guarda en el servidor y se mantiene al reiniciarlo. No se puede cambiar con un ciclo en curso.",
            style = MaterialTheme.typography.bodySmall,
        )
    }
}

/** Alturas Z (segura, de trabajo, de recogida y de dejada). */
@Composable
private fun TarjetaAlturas(ui: UiState, vm: RobotViewModel) {
    var zSeguro by rememberSaveable { mutableStateOf("") }
    var zTrabajo by rememberSaveable { mutableStateOf("") }
    var zRecoger by rememberSaveable { mutableStateOf("") }
    var zSoltar by rememberSaveable { mutableStateOf("") }
    val cfg = ui.config

    // Rellenar con lo que tiene el servidor (y refrescar cuando cambia tras guardar)
    LaunchedEffect(cfg?.zSeguro, cfg?.zTrabajo, cfg?.ciclo?.zRecoger, cfg?.ciclo?.zSoltar) {
        cfg?.let {
            zSeguro = it.zSeguro.sinCeros()
            zTrabajo = it.zTrabajo.sinCeros()
            zRecoger = it.ciclo.zRecoger.sinCeros()
            zSoltar = it.ciclo.zSoltar.sinCeros()
        }
    }
    val zs = zSeguro.aNumero()
    val zt = zTrabajo.aNumero()
    val zr = zRecoger.aNumero()
    val zl = zSoltar.aNumero()
    val puedeEditar = ui.conectado == true && !ui.ocupado && !ui.cicloEnCurso

    Tarjeta("Alturas Z (mm)") {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            CampoNumero(zSeguro, { zSeguro = it }, "Z segura", Modifier.weight(1f))
            CampoNumero(zTrabajo, { zTrabajo = it }, "Z trabajo", Modifier.weight(1f))
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            CampoNumero(zRecoger, { zRecoger = it }, "Z recoger", Modifier.weight(1f))
            CampoNumero(zSoltar, { zSoltar = it }, "Z soltar", Modifier.weight(1f))
        }
        cfg?.let {
            Text(
                "Rango seguro de Z: ${it.limZ.texto()} (más negativa = más abajo). " +
                    "Z recoger y Z soltar no pueden estar por encima de la Z segura. " +
                    "Si son iguales a la Z segura, el robot no baja a recoger.",
                style = MaterialTheme.typography.bodySmall,
            )
        }
        Button(
            onClick = {
                if (zs != null && zt != null && zr != null && zl != null) vm.guardarAlturas(zs, zt, zr, zl)
            },
            enabled = puedeEditar && zs != null && zt != null && zr != null && zl != null,
            modifier = Modifier.fillMaxWidth(),
        ) { Text("Guardar alturas Z") }
        Text(
            "Se guardan en el servidor y se mantienen al reiniciarlo. Los límites de seguridad solo se cambian en config.py.",
            style = MaterialTheme.typography.bodySmall,
        )
    }
}
