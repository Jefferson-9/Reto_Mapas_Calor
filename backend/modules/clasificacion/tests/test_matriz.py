import copy
import datetime

import pytest

from core.models import ParametroSistema
from modules.campo.models import AsignacionZonaOficial, PosibleSocio, Visita
from modules.clasificacion.models import PrioridadZona, VersionCriterio
from modules.clasificacion.services.matriz import COMPONENTES, CUADRANTES, armar_categorias, calcular_indices, puntos_atencion, validar_matriz
from modules.territorio.models import Ubicacion, Zona

MATRIZ = {"pesos": {eje: {c: 25 for c in comps} for eje, comps in COMPONENTES.items()}, "corte_oportunidad": 50, "corte_fortaleza": 50}
CATS = [{"cuadrante": q, "nombre": q, "color_hex": "#2E9E6B", "prioridad": i, "frecuencia_visita_dias": 7 * i} for i, q in enumerate(CUADRANTES, 1)]
HOY = datetime.date.today()


def crudo(**k):
    return {**{c: None for comps in COMPONENTES.values() for c in comps}, **k}


def test_validar_matriz():
    assert validar_matriz(MATRIZ)[1] == []
    mala = copy.deepcopy(MATRIZ)
    mala["pesos"]["oportunidad"]["brecha"] = 30
    mala["pesos"]["fortaleza"]["cuota"] = "x"
    mala["corte_fortaleza"] = 100
    assert {e["campo"] for e in validar_matriz(mala)[1]} == {"matriz.pesos.oportunidad", "matriz.pesos.fortaleza.cuota", "matriz.corte_fortaleza"}
    assert validar_matriz({"pesos": None})[1]
    assert validar_matriz({**MATRIZ, "corte_oportunidad": float("nan")})[1]


def test_cuadrantes_exactos_y_reglas_generadas():
    assert armar_categorias(CATS[:3], MATRIZ)[1] and armar_categorias([*CATS[:3], CATS[0]], MATRIZ)[1]
    cats, errores = armar_categorias([{**c, "reglas": [{"variable": "x"}]} for c in CATS], MATRIZ)
    assert not errores and [r["operador"] for r in cats[1]["reglas"]] == [">=", "<"]


def test_indices_a_mano():
    zonas = {
        "A": crudo(densidad=100, brecha=80, potencial=1000, morosidad=0, cuota=90, vinculacion=2, conversion=50, atencion=0),
        "B": crudo(densidad=50, brecha=40, potencial=0, morosidad=10, cuota=40, vinculacion=1, conversion=0, atencion=None),
        "C": crudo(densidad=75, brecha=60, morosidad=5, vinculacion=1),
    }
    r = calcular_indices(zonas, MATRIZ, True)
    assert (r["A"]["oportunidad"]["valor"], r["A"]["fortaleza"]["valor"]) == (100, 100)
    assert (r["B"]["oportunidad"]["valor"], r["B"]["fortaleza"]["valor"]) == (0, 0)  # nunca visitada = 0 puntos de atención
    # C: potencial sin datos no cuenta como cero: (50 + 50 + 50) / 3 y cobertura 75 %
    assert (r["C"]["oportunidad"]["valor"], r["C"]["oportunidad"]["cobertura"]) == (50, 75)
    assert (r["C"]["fortaleza"]["valor"], r["C"]["fortaleza"]["cobertura"]) == (0, 50)
    sin = calcular_indices(zonas, MATRIZ, False)
    assert sin["A"]["fortaleza"]["cobertura"] == 100 and not sin["A"]["fortaleza"]["componentes"][2]["aplica"]


def test_cobertura_minima_y_puntos_de_atencion():
    r = calcular_indices({"A": crudo(brecha=10), "B": crudo(brecha=20)}, MATRIZ, False)
    assert r["A"]["oportunidad"]["valor"] is None and r["A"]["fortaleza"]["valor"] is None
    assert [puntos_atencion(d) for d in (0, 45, 90, 400, None)] == [100, 50, 0, 0, 0]


@pytest.fixture
def matriz(datos, api):
    Zona.objects.filter(codigo__in=["B1", "B2"]).update(negocios_estimados=10)
    z, u = datos["zonas"], datos["usuarios"]
    AsignacionZonaOficial.objects.create(oficial=u["oficial"], zona=z["B1"], asignado_por=u["jefe"])
    AsignacionZonaOficial.objects.create(oficial=u["oficial"], zona=z["B2"], asignado_por=u["jefe"])
    met = api("metodologia")
    r = met.post("/api/v1/criterios/", {"categorias": CATS, "matriz": MATRIZ}, format="json")
    assert r.status_code == 201, r.json()
    v = r.json()["data"]
    assert met.post(f"/api/v1/criterios/{v['id']}/aprobar/").status_code == 200
    return {**datos, "version": v}


def indices(zona, periodo="2026-10"):
    return PrioridadZona.objects.get(zona=zona, periodo=periodo).motivo_explicacion["matriz"]


@pytest.mark.django_db
class TestMatriz:
    def test_se_guarda_se_aprueba_y_clasifica(self, api, matriz):
        d = api("jefe").get("/api/v1/clasificacion/?periodo=2026-10").json()["data"]
        assert d["matriz"]["corte_oportunidad"] == 50 and {i["zona"]["codigo"] for i in d["items"]} == {"B1", "B2"}
        for i in d["items"]:
            o, f = i["indices"]["oportunidad"], i["indices"]["fortaleza"]
            esperado = None if o is None or f is None else f"{'alta' if o >= 50 else 'baja'}_{'fuerte' if f >= 50 else 'debil'}"
            assert (i["categoria"] and i["categoria"]["nombre"]) == esperado
        assert any(i["categoria"] for i in d["items"])
        exp = api("jefe").get(f"/api/v1/clasificacion/zonas/{matriz['zonas']['B2'].id}/?periodo=2026-10").json()["data"]
        assert len(exp["explicacion"]["matriz"]["oportunidad"]["componentes"]) == 4

    def test_errores_de_la_matriz(self, api, datos):
        met = api("metodologia")
        mala = copy.deepcopy(MATRIZ)
        mala["pesos"]["oportunidad"]["brecha"] = 0
        r = met.post("/api/v1/criterios/validar/", {"categorias": CATS, "matriz": mala}, format="json").json()["data"]
        assert not r["valida"] and r["errores"][0]["campo"] == "matriz.pesos.oportunidad"
        assert met.post("/api/v1/criterios/", {"categorias": CATS[:3], "matriz": MATRIZ}, format="json").status_code == 400
        # Los índices no se pueden usar en una versión por reglas: allí nadie los calcula
        suelta = [{**CATS[0], "reglas": [{"variable": "indice_oportunidad", "operador": ">=", "umbral": 1}]}]
        assert met.post("/api/v1/criterios/", {"categorias": suelta}, format="json").status_code == 400
        assert not VersionCriterio.objects.exists()

    def test_visitas_no_cuentan_si_estan_apagadas_y_encenderlas_recalcula(self, api, matriz):
        z = matriz["zonas"]["B1"]
        comp = {c["clave"]: c for c in indices(z)["fortaleza"]["componentes"]}
        assert not comp["atencion"]["aplica"] and comp["atencion"]["puntos"] is None
        r = api("admin").patch("/api/v1/parametros/", {"habilitar_registro_visitas": True}, format="json")
        assert r.status_code == 200, r.json()
        comp = {c["clave"]: c for c in indices(z)["fortaleza"]["componentes"]}
        assert comp["atencion"]["aplica"] and comp["atencion"]["puntos"] == 0

    def test_registrar_una_visita_actualiza_la_fortaleza(self, api, matriz):
        ParametroSistema.objects.update(habilitar_registro_visitas=True)
        z = matriz["zonas"]["B1"]
        cuerpo = {"zona_id": z.id, "fecha_visita": str(HOY), "resultado": "socio_captado"}
        assert api("oficial").post("/api/v1/visitas/", cuerpo, format="json").status_code == 201
        comp = {c["clave"]: c for c in indices(z)["fortaleza"]["componentes"]}
        assert (comp["atencion"]["valor"], comp["atencion"]["puntos"], comp["conversion"]["valor"]) == ("0", 100, "100.00")
        # El período anterior se mide a su fin de mes: esta visita es posterior y no cuenta
        anterior = {c["clave"]: c for c in indices(z, "2026-09")["fortaleza"]["componentes"]}
        assert anterior["conversion"]["valor"] is None

    def test_conversion_ignora_no_realizadas_y_visitas_antiguas(self, matriz):
        from config.container import _repo_campo

        z, of = matriz["zonas"]["B1"], matriz["usuarios"]["oficial"]
        for dias, resultado, hecha in ((1, "credito_colocado", True), (2, "interes", True), (3, "", False), (200, "socio_captado", True)):
            Visita.objects.create(zona=z, oficial=of, fecha_visita=HOY - datetime.timedelta(days=dias), resultado=resultado, realizada=hecha,
                                  motivo_no_realizada="" if hecha else "Cerrado")
        assert str(_repo_campo().conversion_por_zona([z.id], HOY - datetime.timedelta(days=89), HOY)[z.id]) == "50.00"

    def test_cuota_usa_posibles_socios(self, api, matriz):
        from config.container import servicio_clasificacion

        z = matriz["zonas"]["B1"]
        ub = Ubicacion.objects.create(punto=z.centroide, latitud=z.centroide.y, longitud=z.centroide.x)
        PosibleSocio.objects.create(nombre_negocio="X", ubicacion=ub, zona=z, registrado_por=matriz["usuarios"]["oficial"])
        servicio_clasificacion().recalcular_ultimo()
        comp = {c["clave"]: c for c in indices(z)["fortaleza"]["componentes"]}
        assert comp["cuota"]["valor"] == "80.00"  # 4 socios de 5

    def test_mapa_y_mis_zonas(self, api, matriz):
        d = api("jefe").get("/api/v1/mapa/zonas/?periodo=2026-10&nivel=barrio&variable=total_socios").json()["data"]
        assert [c["nombre"] for c in d["categorias"]] == list(CUADRANTES)
        items = api("oficial").get("/api/v1/mis-zonas/?periodo=2026-10").json()["data"]["items"]
        assert all("indices" in i for i in items) and [i["orden"] for i in items] == [1, 2]
