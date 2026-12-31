"""Captaciones (ahorros + depósitos a plazo) y vinculación (productos distintos por socio) de un corte.

El producto «crédito» todavía no interviene: los créditos cargados no comparten el número de socio de estos archivos.
"""

from decimal import Decimal

from core.exceptions import DomainError
from core.utils.numeros import redondear
from core.utils.periodos import es_periodo

DIMENSIONES = ("agencia", "provincia")
PRODUCTOS_CONSIDERADOS = ["ahorros", "dpf"]
PRODUCTOS_PENDIENTES = ["credito"]


def _razon(a, b, factor=1):
    return str(redondear(Decimal(a) / Decimal(b) * factor)) if b else None


def _medidas(f, tiene, total):
    """Un tipo de archivo que no se ha cargado para el período se informa como nulo, nunca como cero."""
    ah, dp = tiene["ahorros"], tiene["dpf"]
    completo = ah and dp
    return {
        "saldo_ahorros": str(f["saldo_ahorros"]) if ah else None, "cuentas": f["cuentas"] if ah else None,
        "monto_dpf": str(f["monto_dpf"]) if dp else None, "depositos": f["depositos"] if dp else None,
        "captaciones": str(f["saldo_ahorros"] + f["monto_dpf"]), "participacion_pct": _razon(f["saldo_ahorros"] + f["monto_dpf"], total, 100),
        "socios": f["socios"], "socios_ambos": f["socios_ambos"] if completo else None,
        "productos_por_socio": _razon(f["productos"], f["socios"]) if completo else None,
        "vinculados_pct": _razon(f["socios_ambos"], f["socios"], 100) if completo else None,
    }


class ServicioCaptaciones:
    def __init__(self, saldos):
        self.saldos = saldos

    def consultar(self, ambito, periodo, dimension):
        if periodo and not es_periodo(periodo):
            raise DomainError("VALIDACION", "Período no válido (AAAA-MM).")
        if dimension not in DIMENSIONES:
            raise DomainError("VALIDACION", "Agrupación no válida (agencia o provincia).")
        cortes = self.saldos.periodos()
        periodo = periodo or (max(cortes) if cortes else None)
        base = {"periodo": periodo, "periodos": [{"periodo": p, "tipos": cortes[p]} for p in sorted(cortes, reverse=True)],
                "agrupar": dimension, "productos_considerados": PRODUCTOS_CONSIDERADOS, "productos_pendientes": PRODUCTOS_PENDIENTES}
        tiene = {t: t in cortes.get(periodo, ()) for t in PRODUCTOS_CONSIDERADOS}
        # Los saldos no tienen barrio: el ámbito de jefes y oficiales es su agencia completa
        agencia = ambito.agencia_id
        if not agencia and not ambito.es_cooperativa:
            raise DomainError("SIN_AGENCIA", "Su usuario no tiene una agencia asignada.", status=403)
        resumen = self.saldos.agrupar(periodo, "total", agencia) if any(tiene.values()) else []
        if not resumen:
            return {**base, "disponibles": tiene, "resumen": None, "filas": [], "cuentas_por_estado": [], "productos": []}
        r = resumen[0]
        total = r["saldo_ahorros"] + r["monto_dpf"]
        filas = [{"clave": f["clave"], "nombre": f["nombre"], **_medidas(f, tiene, total)} for f in self.saldos.agrupar(periodo, dimension, agencia)]
        filas.sort(key=lambda f: Decimal(f["captaciones"]), reverse=True)
        return {
            **base, "disponibles": tiene,
            "resumen": {**_medidas(r, tiene, total), "solo_ahorros": r["solo_ahorros"] if all(tiene.values()) else None,
                        "solo_dpf": r["solo_dpf"] if all(tiene.values()) else None, "sin_socio": r["sin_socio"]},
            "filas": filas,
            "cuentas_por_estado": self._json(self.saldos.detalle_ahorros(periodo, "estado_cuenta", agencia)),
            "productos": self._json(self.saldos.detalle_ahorros(periodo, "producto", agencia)),
        }

    @staticmethod
    def _json(filas):
        return [{**f, "saldo": str(f["saldo"])} for f in filas]
