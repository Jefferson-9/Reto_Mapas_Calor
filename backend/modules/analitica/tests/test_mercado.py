from decimal import Decimal

import pytest
from django.contrib.gis.geos import Point

from modules.analitica.services.calculos import mercado
from modules.campo.models import PosibleSocio
from modules.cartera.models import IndicadorZonaPeriodo, Pago
from modules.territorio.models import Ubicacion, Zona

URL = "/api/v1/indicadores/"


def fila(zona, socios, cartera):
    return {"zona_id": zona, "total_socios": socios, "monto_cartera": Decimal(cartera)}


ZONAS = {1: {"hogares_estimados": 100, "negocios_estimados": 20}, 2: {"hogares_estimados": 50, "negocios_estimados": 5},
         3: {"hogares_estimados": None, "negocios_estimados": None}}


def test_mercado_suma_el_potencial_por_zona_y_recalcula_las_razones():
    m = mercado([fila(1, 10, "5000"), fila(2, 40, "4000")], ZONAS, {1: 10})
    assert (m["hogares"], m["negocios"]) == (150, 25)
    assert m["brecha_penetracion_pct"] == Decimal("66.67")  # 100 − 50/150
    assert m["cuota_mercado_pct"] == Decimal("83.33")  # 50 / (50 + 10)
    assert m["potencial_colocacion"] == Decimal("46000.00")  # 90 × 500 + 10 × 100


def test_mercado_no_convierte_faltantes_en_cero():
    m = mercado([fila(1, 10, "5000"), fila(3, 4, "100")], ZONAS, {})
    assert set(m.values()) == {None}
    assert mercado([fila(1, 0, "0")], ZONAS, {})["potencial_colocacion"] is None  # sin socios no hay promedio
    lleno = mercado([fila(2, 60, "6000")], ZONAS, {})
    assert lleno["brecha_penetracion_pct"] == 0 and lleno["potencial_colocacion"] == 0  # más socios que hogares


@pytest.mark.django_db
class TestMercadoPorZona:
    def _posibles(self, datos, n):
        z = datos["zonas"]["B1"]
        for i in range(n):
            u = Ubicacion.objects.create(punto=Point(-79.21, -3.99, srid=4326), latitud=Decimal("-3.99"), longitud=Decimal("-79.21"), zona=z)
            PosibleSocio.objects.create(nombre_negocio=f"N{i}", ubicacion=u, zona=z, registrado_por=datos["usuarios"]["oficial"])

    def test_par30_cuenta_el_credito_completo_solo_con_mas_de_30_dias(self, datos):
        from config.container import servicio_indicadores

        b1 = {"zona": datos["zonas"]["B1"], "periodo": "2026-10"}
        assert IndicadorZonaPeriodo.objects.get(**b1).par30_pct == 0  # los datos de prueba tienen 30 días exactos
        Pago.objects.filter(credito__zona=b1["zona"], periodo="2026-10", dias_atraso=30).update(dias_atraso=31)
        servicio_indicadores().recalcular(["2026-10"], None)
        i = IndicadorZonaPeriodo.objects.get(**b1)
        assert (i.monto_par30, i.par30_pct, i.tasa_morosidad) == (Decimal("1000.00"), Decimal("25.00"), Decimal("6.25"))

    def test_tabla_mapa_detalle_y_reporte_dan_lo_mismo(self, api, datos):
        self._posibles(datos, 1)
        b1 = datos["zonas"]["B1"]
        Zona.objects.filter(id=b1.id).update(negocios_estimados=12)
        esperado = {"hogares": 100, "negocios": 12, "brecha_penetracion_pct": "96.00", "cuota_mercado_pct": "80.00", "potencial_colocacion": "96000.00"}
        d = api("gerencia").get(f"{URL}?nivel=barrio&orden=potencial_colocacion&desc=1").json()["data"]["items"]
        assert [i["zona"]["codigo"] for i in d] == ["B2", "B1", "B3"]  # B3 sin hogares, al final
        assert {k: d[1]["indicadores"][k] for k in esperado} == esperado and d[2]["indicadores"]["potencial_colocacion"] is None
        assert d[0]["indicadores"]["cuota_mercado_pct"] is None  # B2 sin posibles socios registrados
        det = api("gerencia").get(f"/api/v1/mapa/zonas/{b1.id}/").json()["data"]["indicadores"]
        assert {k: det[k] for k in esperado} == esperado
        for variable, valor in (("cuota_mercado_pct", 80.0), ("potencial_colocacion", 96000.0), ("negocios", 12.0), ("par30_pct", 0.0)):
            m = api("gerencia").get(f"/api/v1/mapa/zonas/?nivel=barrio&variable={variable}").json()["data"]
            assert {f["properties"]["codigo"]: f["properties"]["valor"] for f in m["zonas"]["features"]}["B1"] == valor
        r = api("gerencia").post("/api/v1/reportes/", {"tipo": "mercado", "nivel": "barrio", "periodo": "2026-10", "formato": "csv"}, format="json")
        assert r.status_code == 200 and b"96000.00" in r.content

    def test_nivel_superior_suma_solo_el_ambito(self, api, datos):
        jefe = api("jefe").get(f"{URL}?nivel=canton").json()["data"]["items"][0]["indicadores"]
        assert jefe["hogares"] == 300 and jefe["potencial_colocacion"] == "294000.00"  # 96 × 1000 + 198 × 1000
        coop = api("gerencia").get(f"{URL}?nivel=canton").json()["data"]["items"][0]["indicadores"]
        assert coop["hogares"] is None and coop["potencial_colocacion"] is None

    def test_comparar_no_ofrece_valores_sin_historia(self, api, datos):
        q = f"zonas={datos['zonas']['B1'].id}&periodos=2026-09,2026-10&indicadores=cuota_mercado_pct,potencial_colocacion,par30_pct"
        r = api("gerencia").get(f"/api/v1/comparar/?{q}")
        assert r.status_code == 200, r.content
        assert r.json()["data"]["indicadores"] == ["potencial_colocacion", "par30_pct"]
