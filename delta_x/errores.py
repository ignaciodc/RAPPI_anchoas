"""Excepciones propias del proyecto."""


class ErrorRobot(Exception):
    """Error genérico del robot."""


class ErrorFueraDeRango(ErrorRobot):
    """La posición pedida está fuera del rango de trabajo seguro."""


class ErrorParadaActiva(ErrorRobot):
    """Se intentó operar el robot después de parar_todo() sin rearmar()."""


class ErrorComunicacion(ErrorRobot):
    """Fallo de comunicación con el robot (red, respuesta de error...)."""
