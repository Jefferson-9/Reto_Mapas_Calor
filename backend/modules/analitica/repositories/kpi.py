from abc import ABC, abstractmethod

from modules.analitica.models import MetaKPI, ValorKPI


class IKPIRepository(ABC):
    @abstractmethod
    def metas(self, codigo=None) -> list: ...

    @abstractmethod
    def valores(self, codigo=None) -> list: ...

    @abstractmethod
    def guardar_meta(self, codigo, anio, trimestre, valor, usuario_id) -> None: ...

    @abstractmethod
    def guardar_valor(self, codigo, periodo, valor, nota, usuario_id) -> None: ...


def _guardar(modelo, clave, datos):
    """Crea o actualiza; sin valor, borra."""
    if datos["valor"] is None:
        modelo.objects.filter(**clave).delete()
    else:
        modelo.objects.update_or_create(**clave, defaults=datos)


class PostgresKPIRepository(IKPIRepository):
    def metas(self, codigo=None):
        qs = MetaKPI.objects.filter(codigo=codigo) if codigo else MetaKPI.objects.all()
        return list(qs.values("codigo", "anio", "trimestre", "valor"))

    def valores(self, codigo=None):
        qs = ValorKPI.objects.filter(codigo=codigo) if codigo else ValorKPI.objects.all()
        return [{"codigo": v["codigo"], "periodo": v["periodo"], "valor": v["valor"], "nota": v["nota"], "registrado_por": v["registrado_por__username"],
                 "updated_at": v["updated_at"]} for v in qs.values("codigo", "periodo", "valor", "nota", "registrado_por__username", "updated_at")]

    def guardar_meta(self, codigo, anio, trimestre, valor, usuario_id):
        _guardar(MetaKPI, {"codigo": codigo, "anio": anio, "trimestre": trimestre}, {"valor": valor, "definida_por_id": usuario_id})

    def guardar_valor(self, codigo, periodo, valor, nota, usuario_id):
        _guardar(ValorKPI, {"codigo": codigo, "periodo": periodo}, {"valor": valor, "nota": nota, "registrado_por_id": usuario_id})
