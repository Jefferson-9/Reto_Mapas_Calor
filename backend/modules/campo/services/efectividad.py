"""Efectividad de las visitas y cumplimiento de la frecuencia. Funciones puras: sin base de datos ni HTTP."""

from decimal import Decimal

from core.utils.numeros import razon_pct, redondear

CREDITO = "credito_colocado"
CIERRES = {"socio_captado", CREDITO}


def _s(v):
    return None if v is None else str(v)


def resumir(visitas):
    """Razones sobre visitas REALIZADAS (None = «Sin datos» si no hubo ninguna).

    conversion = visitas con socio captado o crédito colocado / realizadas; exito = créditos colocados / realizadas.
    """
    hechas = [v for v in visitas if v["realizada"]]
    creditos = sum(1 for v in hechas if v["resultado"] == CREDITO)
    cierres = sum(1 for v in hechas if v["resultado"] in CIERRES)
    monto = sum((Decimal(v["monto_colocado"]) for v in hechas if v["monto_colocado"] is not None), Decimal(0))
    return {
        "visitas": len(hechas), "creditos_colocados": creditos, "socios_captados": cierres - creditos, "monto_colocado": str(redondear(monto)),
        "conversion_pct": _s(razon_pct(cierres, len(hechas))), "exito_pct": _s(razon_pct(creditos, len(hechas))),
    }


def dias_desde(ultima, referencia):
    return None if ultima is None else max(0, (referencia - ultima).days)


def estado_frecuencia(dias, frecuencia):
    """al_dia / atrasada / sin_visitas; None si la categoría de la zona no define una frecuencia."""
    if not frecuencia:
        return None
    if dias is None:
        return "sin_visitas"
    return "al_dia" if dias <= frecuencia else "atrasada"


def cumplimiento(estados):
    """Zonas al día / zonas con frecuencia definida. Una zona nunca visitada cuenta como incumplida."""
    con = [e for e in estados if e]
    al_dia = con.count("al_dia")
    return {"zonas_al_dia": al_dia, "zonas_con_frecuencia": len(con), "porcentaje": _s(razon_pct(al_dia, len(con)))}
