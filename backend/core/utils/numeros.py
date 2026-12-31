from decimal import ROUND_HALF_UP, Decimal

DOS = Decimal("0.01")


def entero(texto):
    """Entero de un parámetro de la URL; None si falta o no es un número."""
    return int(texto) if texto and str(texto).isdecimal() else None


def redondear(valor, q=DOS):
    if valor is None:
        return None
    return Decimal(valor).quantize(q, rounding=ROUND_HALF_UP)


def razon_pct(numerador, denominador):
    """numerador / denominador × 100 redondeado a 2 decimales; None si el denominador es 0 o nulo."""
    if denominador in (None, 0) or Decimal(denominador) == 0 or numerador is None:
        return None
    return redondear(Decimal(numerador) / Decimal(denominador) * 100)


def normalizar(valores):
    """Min-máx a [0, 1] entre las zonas del mismo nivel y ámbito. Valores iguales → 0.5 (sin diferenciación)."""
    presentes = [v for v in valores.values() if v is not None]
    if not presentes:
        return {k: None for k in valores}
    lo, hi = min(presentes), max(presentes)
    return {k: (None if v is None else (0.5 if hi == lo else (v - lo) / (hi - lo))) for k, v in valores.items()}
