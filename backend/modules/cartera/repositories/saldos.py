"""Persistencia de los saldos por corte (cuentas de ahorro y depósitos a plazo). Cada período guarda una sola foto."""

from abc import ABC, abstractmethod

from django.db import connection
from django.db.models import Count, Sum

from modules.cartera.models import CuentaAhorro, DepositoPlazo, RegistroObservado

MODELOS = {"ahorros": CuentaAhorro, "dpf": DepositoPlazo}

# Expresiones de agrupación permitidas (nunca se interpola texto del usuario en el SQL)
_CLAVES = {"total": "''", "agencia": "m.agencia_id::text", "provincia": "COALESCE(s.provincia, m.provincia)"}

# `m`: movimientos vigentes del corte. `s`: un socio por fila con los productos que tiene en toda la cooperativa y su provincia.
# Los depósitos no traen provincia: se toma la de las cuentas de ahorro del mismo socio.
_SQL_AGRUPAR = """
WITH todos AS MATERIALIZED (
    SELECT socio_hash, agencia_id, provincia, saldo AS ahorro, 0::numeric AS dpf, 1 AS es_ahorro, 0 AS es_dpf
    FROM cuenta_ahorro WHERE periodo = %(periodo)s
    UNION ALL
    SELECT socio_hash, agencia_id, '', 0, monto, 0, 1
    FROM deposito_plazo WHERE periodo = %(periodo)s AND estado_deposito <> 'cancelado'
), s AS (
    SELECT socio_hash, MAX(es_ahorro) AS ahorros, MAX(es_dpf) AS dpf, MAX(provincia) AS provincia
    FROM todos WHERE socio_hash <> '' GROUP BY socio_hash
), m AS (
    SELECT * FROM todos WHERE %(agencia)s::bigint IS NULL OR agencia_id = %(agencia)s::bigint
), saldos AS (
    SELECT {clave} AS clave, SUM(m.ahorro) AS saldo_ahorros, SUM(m.dpf) AS monto_dpf, SUM(m.es_ahorro) AS cuentas, SUM(m.es_dpf) AS depositos,
           COUNT(*) FILTER (WHERE m.socio_hash = '') AS sin_socio
    FROM m LEFT JOIN s USING (socio_hash) GROUP BY 1
), pares AS (
    SELECT DISTINCT {clave} AS clave, m.socio_hash, s.ahorros, s.dpf FROM m JOIN s USING (socio_hash)
), socios AS (
    SELECT clave, COUNT(*) AS socios, SUM(ahorros + dpf) AS productos, COUNT(*) FILTER (WHERE ahorros + dpf = 2) AS socios_ambos,
           COUNT(*) FILTER (WHERE dpf = 0) AS solo_ahorros, COUNT(*) FILTER (WHERE ahorros = 0) AS solo_dpf
    FROM pares GROUP BY clave
)
SELECT saldos.clave, a.nombre, saldo_ahorros, monto_dpf, cuentas, depositos, sin_socio, COALESCE(socios, 0) AS socios,
       COALESCE(productos, 0) AS productos, COALESCE(socios_ambos, 0) AS socios_ambos, COALESCE(solo_ahorros, 0) AS solo_ahorros,
       COALESCE(solo_dpf, 0) AS solo_dpf
FROM saldos LEFT JOIN socios USING (clave) LEFT JOIN agencia a ON {con_agencia} AND a.id::text = saldos.clave
"""


class ISaldosRepository(ABC):
    @abstractmethod
    def contar(self, tipo, periodo) -> int: ...

    @abstractmethod
    def retirar_corte(self, tipo, periodo, usuario_id, nota, ahora) -> int: ...

    @abstractmethod
    def periodos(self) -> dict: ...

    @abstractmethod
    def agrupar(self, periodo, dimension, agencia_id=None) -> list: ...

    @abstractmethod
    def captaciones_por_periodo(self) -> dict: ...

    @abstractmethod
    def detalle_ahorros(self, periodo, campo, agencia_id=None) -> list: ...

    @abstractmethod
    def insertar(self, tipo, periodo, filas, carga_id) -> int: ...


class PostgresSaldosRepository(ISaldosRepository):
    def contar(self, tipo, periodo):
        return MODELOS[tipo].objects.filter(periodo=periodo).count()

    def periodos(self):
        """{período: [tipos cargados]}"""
        out = {}
        for tipo, modelo in MODELOS.items():
            for p in modelo.objects.order_by().values_list("periodo", flat=True).distinct():
                out.setdefault(p, []).append(tipo)
        return out

    def agrupar(self, periodo, dimension, agencia_id=None):
        sql = _SQL_AGRUPAR.format(clave=_CLAVES[dimension], con_agencia="TRUE" if dimension == "agencia" else "FALSE")
        with connection.cursor() as cur:
            cur.execute(sql, {"periodo": periodo, "agencia": agencia_id})
            columnas = [c.name for c in cur.description]
            return [dict(zip(columnas, f)) for f in cur.fetchall()]

    def captaciones_por_periodo(self):
        """{período: ahorros + depósitos no cancelados}, solo de los cortes que tienen ambos archivos."""
        ahorros = dict(CuentaAhorro.objects.order_by().values_list("periodo").annotate(t=Sum("saldo")))
        dpf = dict(DepositoPlazo.objects.order_by().exclude(estado_deposito="cancelado").values_list("periodo").annotate(t=Sum("monto")))
        return {p: ahorros[p] + dpf[p] for p in ahorros.keys() & dpf.keys()}

    def detalle_ahorros(self, periodo, campo, agencia_id=None):
        qs = CuentaAhorro.objects.filter(periodo=periodo)
        if agencia_id:
            qs = qs.filter(agencia_id=agencia_id)
        return [{"nombre": f[campo], "cuentas": f["cuentas"], "saldo": f["total"]}
                for f in qs.values(campo).annotate(cuentas=Count("id"), total=Sum("saldo")).order_by("-total")]

    def retirar_corte(self, tipo, periodo, usuario_id, nota, ahora):
        """Borra la foto anterior del período. Debe llamarse dentro de la transacción que inserta la nueva."""
        with connection.cursor() as cur:  # dos confirmaciones simultáneas del mismo corte se ejecutan una tras otra
            cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", [f"saldos:{tipo}:{periodo}"])
        # Los observados de la foto anterior ya no aplican: corregirlos después duplicaría cuentas en la nueva
        RegistroObservado.objects.filter(tipo=tipo, periodo=periodo, estado__in=["pendiente", "conservado"]).update(
            estado="descartado", nota=nota[:300], resuelto_por_id=usuario_id, resolved_at=ahora)
        qs = MODELOS[tipo].objects.filter(periodo=periodo)
        n = qs.count()
        qs._raw_delete(qs.db)
        return n

    def insertar(self, tipo, periodo, filas, carga_id):
        modelo = MODELOS[tipo]
        campos = {f.attname for f in modelo._meta.concrete_fields} - {"id", "periodo", "carga_id"}
        modelo.objects.bulk_create(
            [modelo(periodo=periodo, carga_id=carga_id, **{k: v for k, v in f.items() if k in campos}) for f in filas], batch_size=2000)
        return len(filas)
