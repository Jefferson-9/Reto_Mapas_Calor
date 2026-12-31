import datetime
from decimal import Decimal

import pytest

from core.models import ParametroSistema
from modules.campo.models import AsignacionZonaOficial, RutaVisita, RutaVisitaDetalle, Visita
from modules.campo.services.efectividad import cumplimiento, dias_desde, estado_frecuencia, resumir
from modules.clasificacion.models import CategoriaClasificacion, VersionCriterio

HOY = datetime.date.today()
hace = lambda n: HOY - datetime.timedelta(days=n)  # noqa: E731


def v(resultado, monto=None, realizada=True):
    return {"realizada": realizada, "resultado": resultado, "monto_colocado": None if monto is None else Decimal(monto)}


def test_resumir_usa_solo_visitas_realizadas():
    r = resumir([v("credito_colocado", "1000.50"), v("socio_captado"), v("interes"), v("", realizada=False)])
    assert (r["visitas"], r["creditos_colocados"], r["socios_captados"], r["monto_colocado"]) == (3, 1, 1, "1000.50")
    assert (r["conversion_pct"], r["exito_pct"]) == ("66.67", "33.33")
    vacio = resumir([v("", realizada=False)])
    assert vacio["conversion_pct"] is None and vacio["exito_pct"] is None and vacio["monto_colocado"] == "0.00"


def test_frecuencia():
    assert dias_desde(None, HOY) is None and dias_desde(hace(3), HOY) == 3
    assert [estado_frecuencia(*a) for a in ((7, 7), (8, 7), (None, 7), (3, None))] == ["al_dia", "atrasada", "sin_visitas", None]
    assert cumplimiento(["al_dia", "atrasada", "sin_visitas", None]) == {"zonas_al_dia": 1, "zonas_con_frecuencia": 3, "porcentaje": "33.33"}
    assert cumplimiento([None])["porcentaje"] is None


@pytest.fixture
def campo(datos):
    """oficial tiene B1 y B2 (matriz); oficialsur tiene B3. Todas las zonas deben visitarse cada 7 días."""
    from config.container import servicio_clasificacion

    u, z = datos["usuarios"], datos["zonas"]
    ParametroSistema.objects.update(habilitar_registro_visitas=True)
    for of, zona in (("oficial", "B1"), ("oficial", "B2"), ("oficialsur", "B3")):
        AsignacionZonaOficial.objects.create(oficial=u[of], zona=z[zona], asignado_por=u["jefe"])
    ver = VersionCriterio.objects.create(version=1, estado="vigente", creado_por=u["metodologia"])
    CategoriaClasificacion.objects.create(version=ver, nombre="Todas", color_hex="#1F70C4", prioridad=1, frecuencia_visita_dias=7,
                                          reglas=[{"variable": "total_socios", "operador": ">=", "umbral": 0.0}])
    servicio_clasificacion().recalcular_periodos(["2026-10"])
    ruta = RutaVisita.objects.create(nombre="R1", oficial=u["oficial"], fecha_prevista=hace(5), estado="aprobada")
    for i, zona in enumerate(("B1", "B2")):
        RutaVisitaDetalle.objects.create(ruta=ruta, orden=i + 1, zona=z[zona])
    comun = {"zona": z["B1"], "oficial": u["oficial"], "ruta": ruta, "fecha_visita": hace(5)}
    Visita.objects.create(resultado="credito_colocado", monto_colocado=Decimal("2500.00"), **comun)
    Visita.objects.create(resultado="sin_interes", **comun)
    Visita.objects.create(realizada=False, motivo_no_realizada="Cerrado", **{**comun, "zona": z["B2"], "fecha_visita": hace(1)})
    Visita.objects.create(resultado="interes", zona=z["B3"], oficial=u["oficialsur"], fecha_visita=hace(60))
    return datos


def seguimiento(cli, extra=""):
    return cli.get(f"/api/v1/seguimiento/?desde={hace(10)}&hasta={HOY}{extra}")


@pytest.mark.django_db
class TestSeguimientoDeResultados:
    def test_resultados_por_zona_ruta_y_frecuencia(self, api, campo):
        d = seguimiento(api("supervisor")).json()["data"]
        assert d["resultados"] == {"visitas": 2, "creditos_colocados": 1, "socios_captados": 0, "monto_colocado": "2500.00", "conversion_pct": "50.00", "exito_pct": "50.00"}
        # Primero la nunca visitada (una visita no realizada no cuenta), luego la más antigua aunque esté fuera del rango
        assert [(z["zona"], z["dias_sin_visita"], z["estado_frecuencia"]) for z in d["zonas"]] == [
            ("Barrio 2", None, "sin_visitas"), ("Barrio 3", 60, "atrasada"), ("Barrio 1", 5, "al_dia")]
        assert d["zonas"][2]["monto_colocado"] == "2500.00" and d["zonas"][1]["conversion_pct"] is None
        assert d["frecuencia"] == {"zonas_al_dia": 1, "zonas_con_frecuencia": 3, "porcentaje": "33.33"}
        r, = d["rutas"]
        assert (r["ruta"], r["zonas_visitadas"], r["zonas_previstas"], r["monto_colocado"], r["exito_pct"]) == ("R1", 1, 2, "2500.00", "50.00")

    def test_ambito_por_agencia_y_oficial(self, api, campo):
        sur = seguimiento(api("jefesur")).json()["data"]
        assert [z["zona"] for z in sur["zonas"]] == ["Barrio 3"] and sur["rutas"] == [] and sur["resultados"]["monto_colocado"] == "0.00"
        ajeno = campo["usuarios"]["oficial"].id
        assert seguimiento(api("jefesur"), f"&oficial={ajeno}").status_code == 404

    def test_mis_zonas_muestra_la_ultima_visita_solo_si_esta_habilitado(self, api, campo):
        cli = api("oficial")
        d = {i["zona"]["codigo"]: i["visitas"] for i in cli.get("/api/v1/mis-zonas/?periodo=2026-10").json()["data"]["items"]}
        assert d["B1"] == {"ultima_visita": str(hace(5)), "dias_sin_visita": 5, "estado_frecuencia": "al_dia"} and d["B2"]["estado_frecuencia"] == "sin_visitas"
        ParametroSistema.objects.update(habilitar_registro_visitas=False)
        assert cli.get("/api/v1/mis-zonas/?periodo=2026-10").json()["data"]["items"][0]["visitas"] is None

    @pytest.mark.parametrize("monto", [None, "0", "-5"])
    def test_credito_colocado_exige_monto(self, api, campo, monto):
        cuerpo = {"zona_id": campo["zonas"]["B1"].id, "fecha_visita": str(HOY), "resultado": "credito_colocado", "monto_colocado": monto}
        r = api("oficial").post("/api/v1/visitas/", cuerpo, format="json")
        assert r.status_code == 400 and [e["campo"] for e in r.json()["error"]["details"]] == ["monto_colocado"]

    def test_monto_se_guarda_solo_con_credito_colocado(self, api, campo):
        cuerpo = {"zona_id": campo["zonas"]["B1"].id, "fecha_visita": str(HOY), "resultado": "credito_colocado", "monto_colocado": "1200.50"}
        cli = api("oficial")
        assert cli.post("/api/v1/visitas/", cuerpo, format="json").json()["data"]["monto_colocado"] == "1200.50"
        assert cli.post("/api/v1/visitas/", {**cuerpo, "resultado": "interes"}, format="json").json()["data"]["monto_colocado"] is None
