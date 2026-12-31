"""Aprobación del rutero: el oficial crea la ruta y su jefe de agencia la aprueba o la devuelve con un motivo."""

import pytest

from core.models import ParametroSistema
from modules.auditoria.models import HistorialCambios
from modules.campo.models import AsignacionZonaOficial, RutaVisita

REVISION = "/api/v1/rutas/revision/"
pytestmark = pytest.mark.django_db


@pytest.fixture
def ruta(datos, api):
    u, z = datos["usuarios"], datos["zonas"]
    for cod in ("B1", "B2"):
        AsignacionZonaOficial.objects.create(oficial=u["oficial"], zona=z[cod], asignado_por=u["jefe"])
    r = api("oficial").post("/api/v1/rutas/", {"nombre": "Lunes", "fecha_prevista": "2026-11-10", "zona_ids": [z["B1"].id]}, format="json")
    return {**r.json()["data"], "zonas": z}


def decidir(cli, r, decision="aprobar", version=1, **extra):
    return cli.post(f"/api/v1/rutas/{r['id']}/decision/", {"decision": decision, "version": version, **extra}, format="json")


def estado(r):
    return RutaVisita.objects.get(id=r["id"]).estado


def ids(cli, filtro="pendiente"):
    return [r["id"] for r in cli.get(f"{REVISION}?estado={filtro}").json()["data"]["items"]]


def test_nace_pendiente_y_el_jefe_la_aprueba(api, ruta):
    assert ruta["estado"] == "pendiente" and ids(api("jefe")) == [ruta["id"]]
    d = decidir(api("jefe"), ruta).json()["data"]
    assert d["estado"] == "aprobada" and d["revisada_por"] and d["revisada_en"]
    assert ids(api("jefe")) == [] and ids(api("jefe"), "aprobada") == [ruta["id"]]
    assert HistorialCambios.objects.filter(accion="ruta_aprobada", entidad_afectada=f"RutaVisita#{ruta['id']}").count() == 1


def test_devolver_exige_motivo_y_al_corregirla_vuelve_a_revision(api, ruta):
    r = decidir(api("jefe"), ruta, "devolver", motivo="  no ")
    assert r.status_code == 400 and r.json()["error"]["details"][0]["campo"] == "motivo" and estado(ruta) == "pendiente"
    assert decidir(api("jefe"), ruta, "devolver", motivo="Falta el barrio 2").status_code == 200
    d = api("oficial").get(f"/api/v1/rutas/{ruta['id']}/").json()["data"]
    assert (d["estado"], d["motivo_devolucion"]) == ("devuelta", "Falta el barrio 2")
    z = ruta["zonas"]
    d = api("oficial").patch(f"/api/v1/rutas/{ruta['id']}/", {"zona_ids": [z["B1"].id, z["B2"].id]}, format="json").json()["data"]
    assert (d["estado"], d["motivo_devolucion"], d["revisada_por"], d["version"]) == ("pendiente", "", None, 2)


def test_editar_una_aprobada_exige_nueva_aprobacion_pero_desactivarla_no_cambia_su_estado(api, ruta):
    decidir(api("jefe"), ruta)
    api("oficial").patch(f"/api/v1/rutas/{ruta['id']}/", {"fecha_prevista": "2026-11-12"}, format="json")
    assert estado(ruta) == "pendiente"
    decidir(api("jefe"), ruta, version=2)
    api("oficial").patch(f"/api/v1/rutas/{ruta['id']}/", {"activa": False}, format="json")
    assert estado(ruta) == "aprobada" and ids(api("jefe"), "aprobada") == []


def test_no_se_aprueba_un_contenido_distinto_al_revisado_ni_dos_veces(api, ruta):
    api("oficial").patch(f"/api/v1/rutas/{ruta['id']}/", {"nombre": "Otra"}, format="json")
    r = decidir(api("jefe"), ruta, version=1)
    assert r.status_code == 409 and r.json()["error"]["code"] == "RUTA_MODIFICADA" and estado(ruta) == "pendiente"
    assert decidir(api("jefe"), ruta, version=2).status_code == 200
    assert decidir(api("jefe"), ruta, "devolver", version=2, motivo="Cambié de idea").status_code == 409


def test_solo_decide_el_jefe_de_su_agencia(api, ruta):
    for quien, codigo in (("oficial", 403), ("supervisor", 403), ("gerencia", 403), ("jefesur", 404)):
        assert decidir(api(quien), ruta).status_code == codigo, quien
    assert api("oficial").get(REVISION).status_code == 403 and ids(api("jefesur")) == []
    assert estado(ruta) == "pendiente"
    assert api("jefe").get(f"{REVISION}?estado=x").status_code == 400


def test_nadie_aprueba_su_propia_ruta(api, ruta, datos):
    from modules.usuarios.models import Permiso

    p, _ = Permiso.objects.get_or_create(codigo="rutas.aprobar", defaults={"descripcion": "x", "grupo": "x"})
    datos["usuarios"]["oficial"].rol.permisos.add(p)
    cli = api("oficial")
    assert decidir(cli, ruta).status_code == 403 and ids(cli) == [] and estado(ruta) == "pendiente"


def test_solo_la_ruta_aprobada_cuenta_en_seguimiento_y_admite_visitas(api, ruta):
    ParametroSistema.objects.update(habilitar_registro_visitas=True)
    visita = {"zona_id": ruta["zonas"]["B1"].id, "ruta_id": ruta["id"], "fecha_visita": "2026-11-10", "resultado": "interes"}

    def previstas():
        return api("supervisor").get("/api/v1/seguimiento/?desde=2026-11-01&hasta=2026-11-30").json()["data"]["previstas"]

    r = api("oficial").post("/api/v1/visitas/", visita, format="json")
    assert r.status_code == 400 and r.json()["error"]["code"] == "RUTA_NO_APROBADA" and previstas() == 0
    decidir(api("jefe"), ruta)
    assert previstas() == 1 and api("oficial").post("/api/v1/visitas/", visita, format="json").status_code == 201
