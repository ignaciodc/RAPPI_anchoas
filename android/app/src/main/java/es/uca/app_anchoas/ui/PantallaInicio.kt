package es.uca.app_anchoas.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.unit.dp
import es.uca.app_anchoas.R
import kotlinx.coroutines.delay

/** Pantalla de arranque: icono de la app, logo de la empresa y nombre. Se cierra sola. */
@Composable
fun PantallaInicio(alTerminar: () -> Unit, duracionMs: Long = 1800) {
    LaunchedEffect(Unit) {
        delay(duracionMs)
        alTerminar()
    }
    // Fondo blanco fijo (el logo es azul oscuro), igual con el tema claro y el oscuro
    Column(
        Modifier.fillMaxSize().background(Color.White),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Image(
            painter = painterResource(R.drawable.icono_app),
            contentDescription = "RAPPI Anchoas",
            modifier = Modifier.size(160.dp).clip(RoundedCornerShape(36.dp)),
        )
        Text(
            "RAPPI Anchoas",
            modifier = Modifier.padding(top = 20.dp),
            style = MaterialTheme.typography.headlineMedium,
            color = Color(0xFF0A3457),
        )
        Text(
            "Delta X 2 · control de la ventosa",
            style = MaterialTheme.typography.bodyMedium,
            color = Color(0xFF0A3457),
        )
        Image(
            painter = painterResource(R.drawable.logo_casa_santona),
            contentDescription = "Casa Santoña",
            modifier = Modifier.padding(top = 40.dp).height(56.dp),
        )
    }
}
