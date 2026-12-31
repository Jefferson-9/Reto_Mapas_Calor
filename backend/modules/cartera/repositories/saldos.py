"""Persistencia de los saldos por corte (cuentas de ahorro y depósitos a plazo). Cada período guarda una sola foto."""

from abc import ABC, abstractmethod

from django.db import connection

from modules.cartera.models import CuentaAhorro, DepositoPlazo, RegistroObservado

MODELOS = {"ahorros": CuentaAhorro, "dpf": DepositoPlazo}


class ISaldosRepository(ABC):
    @abstractmethod
    def contar(self, tipo, periodo) -> int: ...

    @abstractmethod
    def retirar_corte(self, tipo, periodo, usuario_id, nota, ahora) -> int: ...

    @abstractmethod
    def insertar(self, tipo, periodo, filas, carga_id) -> int: ...


class PostgresSaldosRepository(ISaldosRepository):
    def contar(self, tipo, periodo):
        return MODELOS[tipo].objects.filter(periodo=periodo).count()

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
