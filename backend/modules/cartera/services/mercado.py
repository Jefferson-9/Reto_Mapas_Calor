"""Indicadores de oportunidad y mercado de las zonas. Funciones puras compartidas por analítica y clasificación."""

from decimal import Decimal

from core.utils.numeros import razon_pct, redondear


def _suma(valores):
    """Suma completa o None: un dato faltante no se trata como cero."""
    return None if not valores or any(v is None for v in valores) else sum(valores)


def potencial_colocacion(fila, hogares):
    """Demanda estimada de crédito de una zona hoja: hogares que aún no son socios × cartera promedio por socio de la zona."""
    if hogares is None or not fila["total_socios"]:
        return None
    return Decimal(max(0, hogares - fila["total_socios"])) * Decimal(fila["monto_cartera"]) / fila["total_socios"]


def mercado(filas, zonas, prospectos):
    """Indicadores de oportunidad y mercado de un grupo de zonas hoja con datos.

    brecha = 100 − penetración (mínimo 0); cuota = socios / (socios + posibles socios registrados) × 100.
    Sin posibles socios registrados la cuota es None: un 100 % solo diría que nadie ha levantado el mercado.
    """
    socios = sum(f["total_socios"] for f in filas)
    hogares = _suma([zonas[f["zona_id"]]["hogares_estimados"] for f in filas])
    negocios = _suma([zonas[f["zona_id"]]["negocios_estimados"] for f in filas])
    posibles = sum(prospectos.get(f["zona_id"], 0) for f in filas)
    potencial = _suma([potencial_colocacion(f, zonas[f["zona_id"]]["hogares_estimados"]) for f in filas])
    return {
        "hogares": hogares, "negocios": negocios,
        "brecha_penetracion_pct": max(Decimal("0.00"), 100 - razon_pct(socios, hogares)) if hogares else None,
        "cuota_mercado_pct": razon_pct(socios, socios + posibles) if posibles else None,
        "potencial_colocacion": None if potencial is None else redondear(potencial),
    }
