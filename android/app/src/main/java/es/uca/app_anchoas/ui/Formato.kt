package es.uca.app_anchoas.ui

import es.uca.app_anchoas.data.Pos
import es.uca.app_anchoas.data.Rango
import java.util.Locale

/** Convierte lo escrito en un campo ("-768", "12,5") en número; null si no es válido. */
fun String.aNumero(): Double? =
    replace(',', '.').trim().toDoubleOrNull()?.takeIf { it.isFinite() }

/** Deja solo lo que puede formar un número (dígitos, signo menos, punto y coma). */
fun String.soloNumero(): String = filter { it.isDigit() || it == '-' || it == '.' || it == ',' }

fun Double.fmt(): String = String.format(Locale.US, "%.2f", this)

fun Pos?.texto(): String = if (this == null) "desconocida" else "X ${x.fmt()}   Y ${y.fmt()}   Z ${z.fmt()}"

fun Rango.texto(): String = "${min.fmt()} … ${max.fmt()}"

fun Double.sinCeros(): String = if (this == toLong().toDouble()) toLong().toString() else toString()
