package es.uca.app_anchoas

import es.uca.app_anchoas.data.Pos
import es.uca.app_anchoas.data.normalizarServidor
import es.uca.app_anchoas.ui.aNumero
import es.uca.app_anchoas.ui.sinCeros
import es.uca.app_anchoas.ui.soloNumero
import es.uca.app_anchoas.ui.texto
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class FormatoTest {
    @Test
    fun numeroAdmiteComaYSignoMenos() {
        assertEquals(-768.0, "-768".aNumero()!!, 0.0)
        assertEquals(12.5, "12,5".aNumero()!!, 0.0)
        assertEquals(40.0, " 40 ".aNumero()!!, 0.0)
    }

    @Test
    fun numeroInvalidoDevuelveNull() {
        assertNull("".aNumero())
        assertNull("-".aNumero())
        assertNull("abc".aNumero())
        assertNull("NaN".aNumero())
        assertNull("Infinity".aNumero())
    }

    @Test
    fun soloNumeroQuitaLetras() {
        assertEquals("-12.5", "-12a.5x".soloNumero())
    }

    @Test
    fun sinCerosQuitaElDecimalVacio() {
        assertEquals("40", 40.0.sinCeros())
        assertEquals("-768", (-768.0).sinCeros())
        assertEquals("12.5", 12.5.sinCeros())
    }

    @Test
    fun textoDePosicion() {
        assertEquals("desconocida", (null as Pos?).texto())
        assertEquals("X 1.00   Y -2.50   Z -768.00", Pos(1.0, -2.5, -768.0).texto())
    }

    @Test
    fun normalizaLaDireccionDelServidor() {
        assertEquals("http://192.168.1.5:5000", normalizarServidor("192.168.1.5:5000"))
        assertEquals("http://192.168.1.5:5000", normalizarServidor("  http://192.168.1.5:5000/ "))
        assertEquals("https://robot.local", normalizarServidor("https://robot.local"))
    }
}
