package es.uca.app_anchoas.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import es.uca.app_anchoas.data.DatosCiclo
import es.uca.app_anchoas.data.Pos
import kotlinx.coroutines.launch

private data class Confirmacion(val titulo: String, val texto: String, val alAceptar: () -> Unit)

/** Ancho a partir del cual se usan dos columnas (tablet). */
private val ANCHO_TABLET = 720.dp

@Composable
fun PantallaControl(vm: RobotViewModel) {
    val ui by vm.ui.collectAsState()
    val snackbar = remember { SnackbarHostState() }
    var verAjustes by rememberSaveable { mutableStateOf(false) }
    var confirmacion by remember { mutableStateOf<Confirmacion?>(null) }

    LaunchedEffect(vm) {
        vm.mensajes.collect { mensaje ->
            snackbar.currentSnackbarData?.dismiss()
            launch { snackbar.showSnackbar(mensaje) }
        }
    }

    Scaffold(
        snackbarHost = { SnackbarHost(snackbar) },
        // La parada está SIEMPRE visible y activa, en cualquier tamaño de pantalla
        bottomBar = { BarraParar(onParar = vm::parar) },
    ) { padding ->
        BoxWithConstraints(Modifier.fillMaxSize().padding(padding).statusBarsPadding()) {
            val ancha = maxWidth >= ANCHO_TABLET
            val pedir: (Confirmacion) -> Unit = { confirmacion = it }

            Column(Modifier.fillMaxSize()) {
                Cabecera(ui, onAjustes = { verAjustes = true })
                if (ui.conectado == false) AvisoSinConexion(ui.errorConexion)
                if (ui.parado) AvisoParado()

                if (ancha) {
                    Row(
                        Modifier.weight(1f).fillMaxWidth().padding(horizontal = 16.dp),
                        horizontalArrangement = Arrangement.spacedBy(16.dp),
                    ) {
                        Column(
                            Modifier.weight(1f).fillMaxHeight().verticalScroll(rememberScrollState()),
                            verticalArrangement = Arrangement.spacedBy(16.dp),
                        ) {
                            TarjetaEstado(ui, vm, pedir)
                            TarjetaMover(ui, vm)
                            TarjetaVacio(ui, vm)
                        }
                        Column(
                            Modifier.weight(1f).fillMaxHeight().verticalScroll(rememberScrollState()),
                            verticalArrangement = Arrangement.spacedBy(16.dp),
                        ) {
                            TarjetaPosIni(ui, vm)
                            TarjetaCiclo(ui, vm, pedir)
                        }
                    }
                } else {
                    Column(
                        Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState()).padding(horizontal = 16.dp),
                        verticalArrangement = Arrangement.spacedBy(16.dp),
                    ) {
                        TarjetaEstado(ui, vm, pedir)
                        TarjetaMover(ui, vm)
                        TarjetaVacio(ui, vm)
                        TarjetaPosIni(ui, vm)
                        TarjetaCiclo(ui, vm, pedir)
                    }
                }
            }
        }
    }

    if (verAjustes) {
        DialogoAjustes(
            servidor = ui.servidor,
            token = ui.token,
            alGuardar = vm::guardarAjustes,
            alCerrar = { verAjustes = false },
        )
    }

    confirmacion?.let { c ->
        AlertDialog(
            onDismissRequest = { confirmacion = null },
            title = { Text(c.titulo) },
            text = { Text(c.texto) },
            confirmButton = {
                Button(onClick = {
                    confirmacion = null
                    c.alAceptar()
                }) { Text("Aceptar") }
            },
            dismissButton = { TextButton(onClick = { confirmacion = null }) { Text("Cancelar") } },
        )
    }
}

// ----- elementos fijos -------------------------------------------------------------------------

@Composable
private fun BarraParar(onParar: () -> Unit) {
    Surface(tonalElevation = 6.dp) {
        Button(
            onClick = onParar,
            colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFD32F2F), contentColor = Color.White),
            modifier = Modifier.fillMaxWidth().navigationBarsPadding().padding(12.dp).height(72.dp),
        ) {
            Text("PARAR TODO", fontSize = 26.sp, fontWeight = FontWeight.Bold)
        }
    }
}

@Composable
private fun Cabecera(ui: UiState, onAjustes: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f)) {
            Text("RAPPI · Delta X 2", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
            Text(ui.servidor, style = MaterialTheme.typography.bodySmall)
        }
        val (texto, color) = when (ui.conectado) {
            true -> "Conectado" to MaterialTheme.colorScheme.primaryContainer
            false -> "Sin conexión" to MaterialTheme.colorScheme.errorContainer
            null -> "Conectando…" to MaterialTheme.colorScheme.surfaceVariant
        }
        Surface(color = color, shape = MaterialTheme.shapes.small) {
            Text(texto, Modifier.padding(horizontal = 10.dp, vertical = 6.dp), style = MaterialTheme.typography.labelLarge)
        }
        TextButton(onClick = onAjustes) { Text("Ajustes") }
    }
}

@Composable
private fun AvisoSinConexion(error: String?) {
    Surface(color = MaterialTheme.colorScheme.errorContainer, modifier = Modifier.fillMaxWidth()) {
        Text(
            "Sin conexión con el servidor${if (error != null) " ($error)" else ""}. " +
                "El botón PARAR TODO no funcionará: usa el interruptor físico de emergencia.",
            Modifier.padding(12.dp),
            color = MaterialTheme.colorScheme.onErrorContainer,
            style = MaterialTheme.typography.bodyMedium,
        )
    }
}

@Composable
private fun AvisoParado() {
    Surface(color = Color(0xFFB71C1C), modifier = Modifier.fillMaxWidth()) {
        Text(
            "ROBOT PARADO. Pulsa «Rearmar» y después «Homing» para volver a mover.",
            Modifier.padding(12.dp),
            color = Color.White,
            fontWeight = FontWeight.Bold,
        )
    }
}

// ----- tarjetas --------------------------------------------------------------------------------------

@Composable
private fun Tarjeta(titulo: String, contenido: @Composable ColumnScope.() -> Unit) {
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text(titulo, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
            contenido()
        }
    }
}

@Composable
private fun Dato(etiqueta: String, valor: String) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
        Text(etiqueta, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Text(valor, fontWeight = FontWeight.Medium)
    }
}

@Composable
private fun CampoNumero(valor: String, alCambiar: (String) -> Unit, etiqueta: String, modifier: Modifier = Modifier) {
    OutlinedTextField(
        value = valor,
        onValueChange = { alCambiar(it.soloNumero()) },
        label = { Text(etiqueta) },
        singleLine = true,
        isError = valor.isNotBlank() && valor.aNumero() == null,
        // Teclado de texto: el numérico de muchos móviles no deja escribir el signo menos (la Z es negativa)
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Text),
        modifier = modifier,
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
                "Z segura: ${it.zSeguro.sinCeros()} · Si Z recoger o Z soltar son iguales a la Z segura, el robot no baja.",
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

        val ciclo = ui.estado?.ciclo
        if (ciclo != null && ciclo.estado != "inactivo") {
            LinearProgressIndicator(
                progress = { if (ciclo.total > 0) ciclo.hechas.toFloat() / ciclo.total else 0f },
                modifier = Modifier.fillMaxWidth(),
            )
            val estado = when (ciclo.estado) {
                "en_curso" -> "en curso"
                "terminado" -> "terminado"
                "cancelado" -> "detenido"
                "error" -> "error: ${ciclo.mensaje}"
                else -> ciclo.estado
            }
            Text("Ciclo $estado · ${ciclo.hechas}/${ciclo.total} anchoas", fontWeight = FontWeight.Medium)
            if (ciclo.enCurso) {
                Text("Para detenerlo pulsa PARAR TODO.", style = MaterialTheme.typography.bodySmall)
            }
        }
    }
}

// ----- diálogo de ajustes ------------------------------------------------------------------------

@Composable
private fun DialogoAjustes(
    servidor: String,
    token: String,
    alGuardar: (String, String) -> Unit,
    alCerrar: () -> Unit,
) {
    var s by remember { mutableStateOf(servidor) }
    var t by remember { mutableStateOf(token) }
    AlertDialog(
        onDismissRequest = alCerrar,
        title = { Text("Ajustes del servidor") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text(
                    "Dirección de la API (el servidor Python en la Raspberry Pi). " +
                        "La tablet debe estar en su misma WiFi.",
                    style = MaterialTheme.typography.bodyMedium,
                )
                OutlinedTextField(
                    value = s,
                    onValueChange = { s = it },
                    label = { Text("Servidor, p. ej. http://192.168.102.2:5000") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = t,
                    onValueChange = { t = it },
                    label = { Text("Token (si el servidor lo exige)") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        },
        confirmButton = {
            TextButton(onClick = {
                alGuardar(s, t)
                alCerrar()
            }) { Text("Guardar y conectar") }
        },
        dismissButton = { TextButton(onClick = alCerrar) { Text("Cancelar") } },
    )
}
