package es.uca.app_anchoas.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import es.uca.app_anchoas.R

/** Pregunta de confirmación antes de una acción que mueve el robot o lo reinicia. */
internal data class Confirmacion(val titulo: String, val texto: String, val alAceptar: () -> Unit)

// ----- barras fijas -------------------------------------------------------------------------------

/** PARAR TODO: está siempre visible y activa, en cualquier pantalla y tamaño. */
@Composable
internal fun BarraParar(onParar: () -> Unit, conInsets: Boolean) {
    Surface(tonalElevation = 6.dp) {
        Button(
            onClick = onParar,
            colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFD32F2F), contentColor = Color.White),
            modifier = Modifier
                .fillMaxWidth()
                .then(if (conInsets) Modifier.navigationBarsPadding() else Modifier)
                .padding(12.dp)
                .height(72.dp),
        ) {
            Text("PARAR TODO", fontSize = 26.sp, fontWeight = FontWeight.Bold)
        }
    }
}

@Composable
internal fun Cabecera(ui: UiState, titulo: String) {
    Row(
        Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        // Fondo blanco fijo: el logo es azul oscuro y no se vería con el tema oscuro
        Surface(color = Color.White, shape = MaterialTheme.shapes.small, modifier = Modifier.padding(end = 12.dp)) {
            Image(
                painter = painterResource(R.drawable.logo_casa_santona),
                contentDescription = "Casa Santoña",
                modifier = Modifier.height(40.dp).padding(horizontal = 8.dp, vertical = 4.dp),
            )
        }
        Column(Modifier.weight(1f)) {
            Text(titulo, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
            Text("RAPPI · Delta X 2 · ${ui.servidor}", style = MaterialTheme.typography.bodySmall)
        }
        val (texto, color) = when (ui.conectado) {
            true -> "Conectado" to MaterialTheme.colorScheme.primaryContainer
            false -> "Sin conexión" to MaterialTheme.colorScheme.errorContainer
            null -> "Conectando…" to MaterialTheme.colorScheme.surfaceVariant
        }
        Surface(color = color, shape = MaterialTheme.shapes.small) {
            Text(texto, Modifier.padding(horizontal = 10.dp, vertical = 6.dp), style = MaterialTheme.typography.labelLarge)
        }
    }
}

@Composable
internal fun AvisoSinConexion(error: String?) {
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
internal fun AvisoParado() {
    Surface(color = Color(0xFFB71C1C), modifier = Modifier.fillMaxWidth()) {
        Text(
            "ROBOT PARADO. Ve a «Control», pulsa «Rearmar» y después «Homing» para volver a mover.",
            Modifier.padding(12.dp),
            color = Color.White,
            fontWeight = FontWeight.Bold,
        )
    }
}

// ----- contenedores y campos -------------------------------------------------------------------------

@Composable
internal fun Tarjeta(titulo: String, contenido: @Composable ColumnScope.() -> Unit) {
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text(titulo, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
            contenido()
        }
    }
}

@Composable
internal fun Dato(etiqueta: String, valor: String) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
        Text(etiqueta, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Text(valor, fontWeight = FontWeight.Medium)
    }
}

@Composable
internal fun CampoNumero(valor: String, alCambiar: (String) -> Unit, etiqueta: String, modifier: Modifier = Modifier) {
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

/**
 * Reparte el contenido de una pantalla: en tablet, dos columnas con scroll independiente;
 * en móvil, una sola columna (izquierda y luego derecha).
 */
@Composable
internal fun Columnas(
    ancha: Boolean,
    izquierda: @Composable ColumnScope.() -> Unit,
    derecha: @Composable ColumnScope.() -> Unit,
) {
    if (ancha) {
        Row(
            Modifier.fillMaxSize().padding(horizontal = 16.dp),
            horizontalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Column(
                Modifier.weight(1f).fillMaxHeight().verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) { izquierda() }
            Column(
                Modifier.weight(1f).fillMaxHeight().verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) { derecha() }
        }
    } else {
        Column(
            Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            izquierda()
            derecha()
        }
    }
}
