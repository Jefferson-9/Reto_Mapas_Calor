import datetime

import pytest

from modules.cartera.models import CargaDatos, CuentaAhorro, DepositoPlazo
from modules.territorio.models import Agencia

URL = "/api/v1/captaciones/"
F = datetime.date(2026, 1, 1)


@pytest.fixture
def saldos(base):
    """MATRIZ: A (ahorro+DPF en SUR), B (dos ahorros), sin número. SUR: C (solo DPF), depósito de A y uno cancelado de B."""
    ag = base["agencias"]
    carga = CargaDatos.objects.create(nombre_archivo="x", hash_archivo="x", tipo="ahorros", periodo="2026-10", usuario=base["usuarios"]["admin"], estado="completada")
    com = {"periodo": "2026-10", "carga": carga, "fecha_apertura": F}
    for h, saldo, prov, estado in (("A", 100, "LOJA", "activa"), ("B", 50, "LOJA", "activa"), ("B", 25, "", "inmovilizada"), ("", 25, "", "activa")):
        CuentaAhorro.objects.create(**com, agencia=ag["MATRIZ"], socio_hash=h, saldo=saldo, provincia=prov, estado_cuenta=estado, producto="AHORRO SOCIO")
    for h, monto, estado in (("A", 600, "vigente"), ("C", 200, "vigente"), ("B", 9999, "cancelado")):
        DepositoPlazo.objects.create(**com, agencia=ag["SUR"], socio_hash=h, monto=monto, fecha_vencimiento=F, estado_deposito=estado)
    return base


@pytest.mark.django_db
class TestCaptaciones:
    def test_resumen_excluye_cancelados_y_calcula_vinculacion(self, api, saldos):
        d = api("gerencia").get(URL).json()["data"]
        r = d["resumen"]
        assert d["periodo"] == "2026-10" and d["disponibles"] == {"ahorros": True, "dpf": True}
        assert (r["saldo_ahorros"], r["monto_dpf"], r["captaciones"]) == ("200.00", "800.00", "1000.00")
        assert (r["socios"], r["socios_ambos"], r["solo_ahorros"], r["solo_dpf"], r["sin_socio"]) == (3, 1, 1, 1, 1)
        assert r["productos_por_socio"] == "1.33" and r["vinculados_pct"] == "33.33"  # (2+1+1)/3
        assert [(e["nombre"], e["cuentas"]) for e in d["cuentas_por_estado"]] == [("activa", 3), ("inmovilizada", 1)]
        assert "socio_hash" not in str(d)

    def test_por_agencia_cuenta_los_productos_de_toda_la_cooperativa(self, api, saldos):
        filas = {f["nombre"]: f for f in api("admin").get(URL).json()["data"]["filas"]}
        assert (filas["Matriz"]["socios"], filas["Matriz"]["socios_ambos"], filas["Matriz"]["productos_por_socio"]) == (2, 1, "1.50")
        assert (filas["Sur"]["captaciones"], filas["Sur"]["depositos"], filas["Sur"]["participacion_pct"]) == ("800.00", 2, "80.00")

    def test_por_provincia_el_deposito_toma_la_del_socio(self, api, saldos):
        filas = {f["clave"]: f for f in api("admin").get(URL, {"agrupar": "provincia"}).json()["data"]["filas"]}
        assert filas["LOJA"]["captaciones"] == "775.00" and filas["LOJA"]["socios"] == 2
        assert filas[""]["captaciones"] == "225.00" and filas[""]["socios"] == 1

    def test_jefe_y_oficial_solo_ven_su_agencia(self, api, saldos):
        for u in ("jefe", "oficial"):
            d = api(u).get(URL).json()["data"]
            assert [f["nombre"] for f in d["filas"]] == ["Matriz"] and d["resumen"]["captaciones"] == "200.00"
            assert sum(p["cuentas"] for p in d["productos"]) == 4

    def test_archivo_no_cargado_es_nulo_y_no_cero(self, api, saldos):
        CuentaAhorro.objects.update(periodo="2026-12")
        d = api("admin").get(URL).json()["data"]
        assert d["periodo"] == "2026-12" and d["disponibles"] == {"ahorros": True, "dpf": False}
        assert d["resumen"]["monto_dpf"] is None and d["resumen"]["productos_por_socio"] is None and d["filas"][0]["socios_ambos"] is None
        assert [p["periodo"] for p in d["periodos"]] == ["2026-12", "2026-10"]

    def test_sin_datos_y_parametros_no_validos(self, api, base):
        cli = api("admin")
        assert cli.get(URL).json()["data"]["resumen"] is None and Agencia.objects.exists()
        assert cli.get(URL, {"periodo": "2026-13"}).status_code == 400
        assert cli.get(URL, {"agrupar": "saldo; drop"}).status_code == 400
