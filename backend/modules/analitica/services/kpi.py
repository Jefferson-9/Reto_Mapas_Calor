"""Tablero de KPI estratégicos del cliente (perspectiva Cliente - Mercado, 3.1 a 3.9).

Unos se calculan con lo cargado; los demás los registra la cooperativa. Un valor registrado manda sobre el calculado.
"""

from decimal import Decimal, InvalidOperation

from core.exceptions import DomainError
from core.repositories.base import EventoAuditoria
from core.utils.numeros import razon_pct, redondear
from core.utils.periodos import es_periodo, periodo_de_fecha, sumar_meses

PORCENTAJE = (0, 100)
CRECIMIENTO = (-100, 100000)
_F_CRECIMIENTO = "(saldo actual − saldo anterior) / saldo anterior"


def _kpi(codigo, corto, nombre, formula, frecuencia, rango, sentido="mayor", crece=False, unidad="pct", falta=None):
    return {"codigo": codigo, "corto": corto, "nombre": nombre, "formula": formula, "frecuencia": frecuencia, "rango": rango, "sentido": sentido,
            "crecimiento": crece, "unidad": unidad, "falta": falta}


KPIS = [
    _kpi("3.1", "Crecimiento de cartera", "Crecimiento anual de la cartera total", _F_CRECIMIENTO, "trimestral", CRECIMIENTO, crece=True),
    _kpi("3.2", "Crecimiento de microcrédito", "Crecimiento anual de la cartera de microcrédito", _F_CRECIMIENTO, "trimestral", CRECIMIENTO, crece=True,
         falta="El archivo de créditos no indica cuáles son microcrédito."),
    _kpi("3.3", "Participación de microcrédito", "Participación del microcrédito en la cartera total", "cartera de microcrédito / cartera total", "trimestral", PORCENTAJE,
         falta="El archivo de créditos no indica cuáles son microcrédito."),
    _kpi("3.4", "Morosidad PAR 30", "Morosidad al PAR 30", "(cartera vencida + cartera que no devenga intereses) / cartera total", "trimestral", PORCENTAJE, "menor"),
    _kpi("3.5", "Crecimiento de provisiones", "Crecimiento de provisiones de cartera", _F_CRECIMIENTO, "trimestral", CRECIMIENTO, crece=True,
         falta="Las provisiones no vienen en los archivos cargados."),
    _kpi("3.6", "Crecimiento de captaciones", "Crecimiento de captaciones", _F_CRECIMIENTO, "trimestral", CRECIMIENTO, crece=True),
    _kpi("3.7", "Participación de mercado", "Participación en el mercado donde la cooperativa tiene presencia", "cartera de la COAC PJL / cartera de la zona de influencia",
         "anual", PORCENTAJE, falta="Falta la cartera total de la zona de influencia."),
    _kpi("3.8", "Mujeres cabeza de hogar", "Mujeres cabezas de hogar con acceso a crédito y capacitación", "mujeres con crédito / socios con crédito", "anual", PORCENTAJE,
         falta="Los archivos de créditos y socios no traen género ni jefatura de hogar."),
    _kpi("3.9", "NPS", "Mantener el indicador de NPS", "puntos actuales frente a los puntos del mes base", "anual", (-100, 100), unidad="puntos",
         falta="Se obtiene de una encuesta a los socios."),
]
POR_CODIGO = {k["codigo"]: k for k in KPIS}
# Columnas de metas del archivo del cliente; trimestre 0 = meta de todo el año
HORIZONTE = [(2027, 1), (2027, 2), (2027, 3), (2027, 4), (2028, 0), (2029, 0)]
COMPARACIONES = (12, 3)


def crecimiento(actual, base):
    return None if actual is None or not base else redondear((Decimal(actual) - Decimal(base)) / Decimal(base) * 100)


def etiqueta_meta(anio, trimestre):
    return f"T{trimestre} {anio}" if trimestre else str(anio)


def meta_de(metas, periodo):
    """(meta que rige en el período, primera meta posterior). `metas`: {(año, trimestre): valor}."""
    anio, mes = map(int, periodo.split("-"))
    trimestre = (mes - 1) // 3 + 1
    clave = next((c for c in ((anio, trimestre), (anio, 0)) if c in metas), None)
    fin = [(a, t or 4, (a, t)) for a, t in metas]
    futuras = sorted(f for f in fin if f[:2] >= (anio, trimestre) and f[2] != clave)
    dto = lambda c: {"anio": c[0], "trimestre": c[1], "etiqueta": etiqueta_meta(*c), "valor": str(metas[c])}  # noqa: E731
    return dto(clave) if clave else None, dto(futuras[0][2]) if futuras else None


def evaluar_meta(valor, meta, sentido, periodo):
    """(estado, diferencia en puntos); positiva = mejor que la meta. Solo se incumple al cerrar el trimestre o el año de la meta."""
    if valor is None or meta is None:
        return None, None
    dif = Decimal(valor) - Decimal(meta["valor"])
    if sentido == "menor":
        dif = -dif
    cierre = (meta["trimestre"] or 4) * 3
    estado = "cumple" if dif >= 0 else "no_cumple" if int(periodo[-2:]) >= cierre else "en_curso"
    return estado, str(redondear(dif))


class ServicioKPI:
    def __init__(self, repo, indicadores, saldos, auditoria, uow, reloj):
        self.repo = repo
        self.indicadores = indicadores
        self.saldos = saldos
        self.auditoria = auditoria
        self.uow = uow
        self.reloj = reloj

    @staticmethod
    def _calcular(codigo, periodo, meses, cartera, captaciones):
        """(valor, motivo si no se puede, demo)."""
        base = sumar_meses(periodo, -meses)
        if codigo == "3.4":
            c = cartera.get(periodo)
            if not c or not c["con_pagos"]:
                return None, "Faltan los créditos o los pagos de este corte.", False
            return razon_pct(c["par30"], c["total"]), None, c["demo"]
        if codigo == "3.1":
            a, b, que = cartera.get(periodo), cartera.get(base), "la cartera"
            valor = crecimiento(a and a["total"], b and b["total"])
            demo = bool(a and b and (a["demo"] or b["demo"]))
        elif codigo == "3.6":
            a, b, que = captaciones.get(periodo), captaciones.get(base), "los ahorros y depósitos a plazo"
            valor, demo = crecimiento(a, b), False
        else:
            return None, POR_CODIGO[codigo]["falta"], False
        if valor is None:
            return None, f"Falta {que} de {periodo if a is None else base}." if que == "la cartera" else f"Faltan {que} de {periodo if a is None else base}.", False
        return valor, None, demo

    def tablero(self, ambito, periodo, meses):
        if not ambito.es_cooperativa:
            raise DomainError("SIN_PERMISO", "Los KPI son de toda la cooperativa.", status=403)
        if periodo and not es_periodo(periodo):
            raise DomainError("VALIDACION", "Período no válido (AAAA-MM).")
        if meses not in COMPARACIONES:
            raise DomainError("VALIDACION", "Comparación no válida (12 o 3 meses).")
        cartera = self.indicadores.cartera_por_periodo(self.indicadores.periodos())
        captaciones = self.saldos.captaciones_por_periodo()
        manuales = {}
        for v in self.repo.valores():
            manuales.setdefault(v["codigo"], {})[v["periodo"]] = v
        periodos = sorted({*cartera, *captaciones, *(p for vs in manuales.values() for p in vs)})
        actual = periodo_de_fecha(self.reloj().date())
        periodo = periodo or (periodos[-1] if periodos else actual)
        metas = {}
        for m in self.repo.metas():
            metas.setdefault(m["codigo"], {})[(m["anio"], m["trimestre"])] = m["valor"]
        items = [self._item(k, periodo, meses, cartera, captaciones, manuales.get(k["codigo"], {}), metas.get(k["codigo"], {}), periodos) for k in KPIS]
        return {
            "periodo": periodo, "meses": self._meses(periodos, actual), "comparar": meses, "periodo_base": sumar_meses(periodo, -meses),
            "horizonte": [{"anio": a, "trimestre": t, "etiqueta": etiqueta_meta(a, t)} for a, t in HORIZONTE], "items": items,
            "resumen": {"con_valor": sum(i["valor"] is not None for i in items), "con_meta": sum(i["estado"] is not None for i in items),
                        "cumplen": sum(i["estado"] == "cumple" for i in items), "total": len(items)},
        }

    @staticmethod
    def _meses(periodos, actual):
        """Meses que se pueden elegir, del más reciente al más antiguo: también los que no tienen archivos, para registrar valores."""
        p, primero = max([*periodos, actual]), min([*periodos, sumar_meses(actual, -12)])
        out = []
        while p >= primero:
            out.append({"periodo": p, "con_datos": p in periodos})
            p = sumar_meses(p, -1)
        return out

    def _item(self, k, periodo, meses, cartera, captaciones, manuales, metas, periodos):
        codigo = k["codigo"]
        anual = not k["crecimiento"] or meses == 12  # los valores registrados y las metas de crecimiento son anuales
        calculado, motivo, demo = self._calcular(codigo, periodo, meses, cartera, captaciones)
        manual = manuales.get(periodo)
        valor, origen = calculado, "calculado" if calculado is not None else None
        if manual and anual:
            valor, origen, motivo, demo = manual["valor"], "registrado", None, False
        elif manual and valor is None:
            motivo = "El valor registrado compara con el año anterior."
        serie = []
        for p in periodos:
            v = manuales[p]["valor"] if anual and p in manuales else self._calcular(codigo, p, meses, cartera, captaciones)[0]
            if v is not None and p <= periodo:
                serie.append({"periodo": p, "valor": str(v)})
        meta, proxima = meta_de(metas, periodo)
        estado, diferencia = evaluar_meta(valor, meta, k["sentido"], periodo) if anual else (None, None)
        previo = next((s for s in reversed(serie) if s["periodo"] < periodo), None)
        return {
            **{c: k[c] for c in ("codigo", "corto", "nombre", "formula", "frecuencia", "sentido", "unidad", "crecimiento")},
            "minimo": k["rango"][0], "maximo": k["rango"][1],
            "valor": None if valor is None else str(valor), "origen": origen, "demo": demo, "motivo": motivo,
            "calculado": None if calculado is None else str(calculado),
            "registro": {**manual, "valor": str(manual["valor"])} if manual else None, "ultimo": previo, "serie": serie,
            "meta": meta, "proxima_meta": proxima, "estado": estado, "diferencia": diferencia,
            "metas": [{"anio": a, "trimestre": t, "valor": str(metas[(a, t)]) if (a, t) in metas else None} for a, t in HORIZONTE],
        }

    # ---------- Edición ----------
    @staticmethod
    def _numero(valor, k, campo, errores):
        """Decimal dentro del rango del KPI, o None para borrar."""
        if valor in (None, ""):
            return None
        try:
            n = Decimal(str(valor))
            if not n.is_finite() or not k["rango"][0] <= n <= k["rango"][1]:
                raise ValueError
            return redondear(n)
        except (InvalidOperation, ValueError):
            errores.append({"campo": campo, "mensaje": f"Use un número entre {k['rango'][0]} y {k['rango'][1]}."})
            return None

    def _kpi(self, codigo):
        if codigo not in POR_CODIGO:
            raise DomainError("VALIDACION", "KPI no válido.", [{"campo": "codigo", "mensaje": "No existe."}])
        return POR_CODIGO[codigo]

    def guardar(self, codigo, periodo, valor, nota, metas, actor):
        """Guarda en un solo paso el valor registrado del corte y las metas del KPI. Un valor vacío borra el anterior."""
        k, errores = self._kpi(codigo), []
        if not es_periodo(periodo) or periodo > periodo_de_fecha(self.reloj().date()):
            errores.append({"campo": "periodo", "mensaje": "Elija un mes que no sea futuro."})
        nuevo = self._numero(valor, k, "valor", errores)
        nuevas = {}
        for m in metas:
            clave = (m["anio"], m["trimestre"])
            if clave not in HORIZONTE:
                errores.append({"campo": "metas", "mensaje": "Período de meta no válido."})
                continue
            nuevas[clave] = self._numero(m["valor"], k, f"metas.{HORIZONTE.index(clave)}", errores)
        if errores:
            raise DomainError("VALIDACION", "Revise los valores del KPI.", errores)
        with self.uow.atomic():
            antes = {(m["anio"], m["trimestre"]): m["valor"] for m in self.repo.metas(codigo)}
            previo = next((v for v in self.repo.valores(codigo) if v["periodo"] == periodo), None)
            cambios = {c: v for c, v in nuevas.items() if antes.get(c) != v}
            for (a, t), v in cambios.items():
                self.repo.guardar_meta(codigo, a, t, v, actor.id)
            if cambios:
                self._auditar(actor, "kpi_metas_actualizadas", codigo, f"Metas del KPI {codigo} actualizadas",
                              {etiqueta_meta(*c): None if v is None else str(v) for c, v in cambios.items()},
                              {etiqueta_meta(*c): str(antes[c]) if c in antes else None for c in cambios})
            nota = (nota or "").strip()[:300]
            if (previo and (previo["valor"], previo["nota"])) != (None if nuevo is None else (nuevo, nota)):
                self.repo.guardar_valor(codigo, periodo, nuevo, nota, actor.id)
                self._auditar(actor, "kpi_valor_registrado", codigo, f"KPI {codigo} de {periodo}: valor {'borrado' if nuevo is None else 'registrado'}",
                              {"periodo": periodo, "valor": None if nuevo is None else str(nuevo), "nota": nota}, {"valor": str(previo["valor"]), "nota": previo["nota"]} if previo else None)

    def _auditar(self, actor, accion, codigo, detalle, nuevo, anterior):
        self.auditoria.registrar(EventoAuditoria(categoria="analisis", accion=accion, entidad_afectada=f"KPI#{codigo}", detalle=detalle,
                                                 usuario_id=actor.id, username=actor.username, valor_nuevo=nuevo, valor_anterior=anterior))
