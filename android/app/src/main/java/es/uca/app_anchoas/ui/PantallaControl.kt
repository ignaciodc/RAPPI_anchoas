package es.uca.app_anchoas.ui

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationRail
import androidx.compose.material3.NavigationRailItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.launch

/** Ancho (dp) a partir del cual se usa el diseño de tablet: navegación lateral y dos columnas. */
private const val ANCHO_TABLET_DP = 720

private enum class Seccion(val titulo: String, val simbolo: String) {
    CONTROL("Control", "⌖"),
    CICLO("Ciclo", "↻"),
    AJUSTES("Ajustes", "⚙"),
    REGISTRO("Registro", "≡"),
}

@Composable
fun PantallaControl(vm: RobotViewModel) {
    val ui by vm.ui.collectAsState()
    val snackbar = remember { SnackbarHostState() }
    var indice by rememberSaveable { mutableIntStateOf(0) }
    var confirmacion by remember { mutableStateOf<Confirmacion?>(null) }
    val ancha = LocalConfiguration.current.screenWidthDp >= ANCHO_TABLET_DP
    val seccion = Seccion.entries[indice]
    val pedir: (Confirmacion) -> Unit = { confirmacion = it }

    LaunchedEffect(vm) {
        vm.mensajes.collect { mensaje ->
            snackbar.currentSnackbarData?.dismiss()
            launch { snackbar.showSnackbar(mensaje) }
        }
    }

    Scaffold(
        snackbarHost = { SnackbarHost(snackbar) },
        // PARAR TODO está SIEMPRE visible y activa, en cualquier pantalla y tamaño
        bottomBar = {
            Column {
                BarraParar(onParar = vm::parar, conInsets = ancha)
                if (!ancha) BarraNavegacion(indice) { indice = it }
            }
        },
    ) { padding ->
        Row(Modifier.fillMaxSize().padding(padding).statusBarsPadding()) {
            if (ancha) RailNavegacion(indice) { indice = it }
            Column(Modifier.weight(1f).fillMaxHeight()) {
                Cabecera(ui, seccion.titulo)
                if (ui.conectado == false) AvisoSinConexion(ui.errorConexion)
                if (ui.parado) AvisoParado()
                Column(Modifier.weight(1f).fillMaxWidth()) {
                    when (seccion) {
                        Seccion.CONTROL -> PantallaManual(ui, vm, pedir, ancha)
                        Seccion.CICLO -> PantallaCiclo(ui, vm, pedir, ancha)
                        Seccion.AJUSTES -> PantallaAjustes(ui, vm, pedir, ancha)
                        Seccion.REGISTRO -> PantallaRegistro(ui, vm)
                    }
                }
            }
        }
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

/** Navegación inferior (móvil). */
@Composable
private fun BarraNavegacion(seleccion: Int, alElegir: (Int) -> Unit) {
    NavigationBar {
        Seccion.entries.forEachIndexed { i, sec ->
            NavigationBarItem(
                selected = i == seleccion,
                onClick = { alElegir(i) },
                icon = { Text(sec.simbolo, fontSize = 20.sp) },
                label = { Text(sec.titulo) },
            )
        }
    }
}

/** Navegación lateral (tablet). */
@Composable
private fun RailNavegacion(seleccion: Int, alElegir: (Int) -> Unit) {
    // Sin insets propios: el contenedor ya aplica el margen de la barra de estado
    NavigationRail(windowInsets = WindowInsets(0.dp, 0.dp, 0.dp, 0.dp)) {
        Seccion.entries.forEachIndexed { i, sec ->
            NavigationRailItem(
                selected = i == seleccion,
                onClick = { alElegir(i) },
                icon = { Text(sec.simbolo, fontSize = 20.sp) },
                label = { Text(sec.titulo) },
            )
        }
    }
}
