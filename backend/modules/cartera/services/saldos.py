"""Validación de los saldos por corte: cuentas de ahorro y depósitos a plazo fijo (funciones puras).

Los archivos de la cooperativa no traen un identificador por cuenta, así que cada carga es la foto completa de un corte (período)
y reemplaza a la anterior del mismo período. El número de socio a veces es una cédula: solo se conservan su huella y una máscara.
"""

import re
from decimal import Decimal

from core.security.privacy import identificador_hash, identificador_mascara
from core.utils.periodos import fin_de_periodo
from modules.cartera.services.validacion import Resultado, _extras, _requeridos, parse_decimal, parse_entero, parse_fecha

TIPOS_CORTE = ("ahorros", "dpf")
# Columna con el importe principal de cada tipo (se totaliza para poder cotejar la carga con el archivo)
CAMPO_MONTO = {"ahorros": "saldo", "dpf": "monto"}
SIN_DATO = {"", "N", "NULL", "NONE"}


def codigo_agencia(texto):
    """«01», «1» y «1.0» identifican a la misma agencia."""
    s = (texto or "").strip().upper()
    s = re.sub(r"^(\d+)\.0+$", r"\1", s)
    return s.lstrip("0") or s


def _texto(fila, campo, largo):
    return re.sub(r"\s+", " ", (fila.get(campo) or "").strip())[:largo]


def _identificar(res, fila):
    d = res.datos
    if fila.get("socio_hash"):  # corrección de un observado: el número ya viene como huella
        d["socio_hash"], d["socio_mascara"] = fila["socio_hash"], fila.get("socio_mascara", "")
    else:
        d["socio_hash"] = identificador_hash(fila.get("numero_socio"))
        d["socio_mascara"] = identificador_mascara(fila.get("numero_socio"))


def _agencia(res, fila, ctx):
    cod = codigo_agencia(fila.get("agencia_codigo"))
    if cod:
        res.datos["agencia_id"] = ctx["agencias"].get(cod)
        if res.datos["agencia_id"] is None:
            res.observar("agencia_codigo", f"Agencia «{cod[:20]}» no registrada")


def _importe(res, fila, campo, etiqueta, decimales="0.01", maximo=Decimal("999999999999"), admite_negativo=False):
    texto = (fila.get(campo) or "").strip()
    if not texto:
        return
    v = parse_decimal(texto)
    if v is None or abs(v) > maximo:
        res.rechazar(campo, f"{etiqueta} no válido (número con punto decimal)")
        return
    if v < 0 and not admite_negativo:
        res.observar(campo, f"{etiqueta} negativo")
    res.datos[campo] = str(v.quantize(Decimal(decimales)))


def _fecha(res, fila, campo, etiqueta, hasta=None):
    texto = (fila.get(campo) or "").strip()
    if not texto:
        return
    f = parse_fecha(texto)
    if f is None:
        res.rechazar(campo, f"{etiqueta} con formato no válido (use AAAA-MM-DD, DD-MM-AAAA o DD/MM/AAAA)")
        return
    res.datos[campo] = f.isoformat()
    if hasta and f > hasta:
        res.observar(campo, f"{etiqueta} posterior al corte del período")


def validar_ahorro(fila, campos, ctx):
    res = Resultado()
    _requeridos(res, fila, campos)
    _identificar(res, fila)
    _agencia(res, fila, ctx)
    corte = fin_de_periodo(ctx["periodo"])
    d = res.datos
    _importe(res, fila, "saldo", "Saldo")
    _importe(res, fila, "promedio_semestral", "Promedio semestral", admite_negativo=True)  # el sistema de origen lo exporta así en algunas cuentas
    _fecha(res, fila, "fecha_apertura", "Fecha de apertura", corte)
    _fecha(res, fila, "fecha_ultimo_movimiento", "Fecha del último movimiento", corte)
    d["estado_cuenta"] = _texto(fila, "estado_cuenta", 20).lower()
    d["producto"] = _texto(fila, "producto", 80).upper()
    d["provincia"] = _texto(fila, "provincia", 60).upper()
    d["nivel_instruccion"] = _texto(fila, "nivel_instruccion", 40).upper()
    genero = _texto(fila, "genero", 10).upper()
    d["genero"] = genero[:1] if genero[:1] in ("F", "M") else ""
    edad = (fila.get("edad") or "").strip().upper()
    if edad not in SIN_DATO:
        n = parse_entero(edad)
        if n is None or not 0 <= n <= 130:
            res.observar("edad", "Edad no válida")
        else:
            d["edad"] = n
    _extras(res, "ahorros", fila, campos)
    return res


def validar_dpf(fila, campos, ctx):
    res = Resultado()
    _requeridos(res, fila, campos)
    _identificar(res, fila)
    _agencia(res, fila, ctx)
    d = res.datos
    _importe(res, fila, "monto", "Monto")
    _importe(res, fila, "interes", "Interés")
    _importe(res, fila, "tasa", "Tasa", "0.0001", Decimal("100"))
    _fecha(res, fila, "fecha_apertura", "Fecha de apertura", fin_de_periodo(ctx["periodo"]))
    _fecha(res, fila, "fecha_vencimiento", "Fecha de vencimiento")
    if d.get("fecha_apertura") and d.get("fecha_vencimiento") and d["fecha_vencimiento"] < d["fecha_apertura"]:
        res.observar("fecha_vencimiento", "La fecha de vencimiento es anterior a la de apertura")
    plazo = (fila.get("plazo_meses") or "").strip()
    if plazo:
        n = parse_entero(plazo)
        if n is None or not 0 <= n <= 1200:
            res.rechazar("plazo_meses", "Plazo no válido (meses, número entero)")
        else:
            d["plazo_meses"] = n
    d["estado_deposito"] = _texto(fila, "estado_deposito", 20).lower()
    d["segmento"] = _texto(fila, "segmento", 30).upper()
    d["frecuencia"] = _texto(fila, "frecuencia", 30).upper()
    d["renovacion"] = _texto(fila, "renovacion", 5).upper() in ("SI", "SÍ", "TRUE", "1")
    _extras(res, "dpf", fila, campos)
    return res


VALIDADORES_CORTE = {"ahorros": validar_ahorro, "dpf": validar_dpf}


def acumulador():
    return {"monto": Decimal(0), "sin_socio": 0, "sin_provincia": 0, "fecha_max": ""}


def acumular(tot, tipo, datos):
    """Totales de las filas válidas."""
    tot["monto"] += Decimal(datos.get(CAMPO_MONTO[tipo]) or 0)
    tot["sin_socio"] += not datos.get("socio_hash")
    tot["sin_provincia"] += tipo == "ahorros" and not datos.get("provincia")
    tot["fecha_max"] = max(tot["fecha_max"], datos.get("fecha_apertura") or "", datos.get("fecha_ultimo_movimiento") or "")


def resumen_corte(tot, tipo, existentes):
    r = {"monto": str(tot["monto"]), "sin_socio": tot["sin_socio"], "fecha_max": tot["fecha_max"] or None, "reemplaza": existentes}
    if tipo == "ahorros":
        r["sin_provincia"] = tot["sin_provincia"]
    return r
