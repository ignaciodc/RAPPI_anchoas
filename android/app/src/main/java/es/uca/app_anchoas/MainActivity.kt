package es.uca.app_anchoas

import android.os.Bundle
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import es.uca.app_anchoas.ui.PantallaControl
import es.uca.app_anchoas.ui.PantallaInicio
import es.uca.app_anchoas.ui.RobotViewModel
import es.uca.app_anchoas.ui.theme.App_anchoasTheme

class MainActivity : ComponentActivity() {
    private val vm: RobotViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        // Mientras se controla el robot, la pantalla no debe apagarse
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        setContent {
            App_anchoasTheme {
                var mostrarInicio by rememberSaveable { mutableStateOf(true) }
                if (mostrarInicio) {
                    PantallaInicio(alTerminar = { mostrarInicio = false })
                } else {
                    PantallaControl(vm)
                }
            }
        }
    }

    override fun onStart() {
        super.onStart()
        vm.iniciarSondeo()
    }

    override fun onStop() {
        vm.detenerSondeo()
        super.onStop()
    }
}
