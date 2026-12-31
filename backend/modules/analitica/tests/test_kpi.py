import datetime
from decimal import Decimal

import pytest

from modules.analitica.models import MetaKPI, ValorKPI
from modules.analitica.services.kpi import crecimiento, evaluar_meta, meta_de
from modules.auditoria.models import HistorialCambios
from modules.cartera.models import CargaDatos, Credito, CuentaAhorro, DepositoPlazo, Pago

URL = "/api/v1/kpi/"


def tablero(cliente, **q):
    d = cliente.get(URL, q).json()["data"]
    return d, {i["codigo"]: i for i in d["items"]}


def guardar(cliente, codigo, periodo="2026-10", valor=None, metas=(), nota=""):
    return cliente.put(f"{URL}{codigo}/", {"periodo": periodo, "valor": valor, "nota": nota,
                                           "metas": [{"anio": a, "trimestre": t, "valor": v} for a, t, v in metas]}, format="json")


def test_crecimiento_sin_base_es_nulo():
    assert crecimiento(Decimal(120), Decimal(100)) == Decimal("20.00") and crecimiento(Decimal(80), Decimal(100)) == Decimal("-20.00")
    assert crecimiento(None, 100) is None and crecimiento(100, None) is None and crecimiento(100, 0) is None


def test_meta_del_trimestre_del_anio_y_proxima():
    metas = {(2027, 4): Decimal(35), (2028, 0): Decimal(40), (2029, 0): Decimal(45)}
    vig = lambda p: tuple(m and m["etiqueta"] for m in meta_de(metas, p))  # noqa: E731
    assert vig("2026-10") == (None, "T4 2027") and vig("2027-09") == (None, "T4 2027") and vig("2027-11") == ("T4 2027", "2028")
    assert vig("2028-02") == ("2028", "2029") and vig("2029-12") == ("2029", None) and vig("2030-01") == (None, None)


def test_estado_segun_sentido_y_cierre():
    t4, anual = {"trimestre": 4, "valor": "35"}, {"trimestre": 0, "valor": "5"}
    assert evaluar_meta(Decimal(36), t4, "mayor", "2027-10") == ("cumple", "1.00")
    assert evaluar_meta(Decimal(30), t4, "mayor", "2027-10") == ("en_curso", "-5.00")
    assert evaluar_meta(Decimal(30), t4, "mayor", "2027-12") == ("no_cumple", "-5.00")
    assert evaluar_meta(Decimal(4), anual, "menor", "2028-12") == ("cumple", "1.00")
    assert evaluar_meta(Decimal(6), anual, "menor", "2028-11")[0] == "en_curso" and evaluar_meta(Decimal(6), anual, "menor", "2028-12")[0] == "no_cumple"
    assert evaluar_meta(None, t4, "mayor", "2027-12") == (None, None)


@pytest.mark.django_db
class TestTablero:
    def test_calcula_par30_y_explica_lo_que_falta(self, api, datos):
        Pago.objects.filter(periodo="2026-10", dias_atraso=30).update(dias_atraso=31)
        d, k = tablero(api("gerencia"))
        assert d["periodo"] == "2026-10" and [i["codigo"] for i in d["items"]] == [f"3.{n}" for n in range(1, 10)]
        assert (k["3.4"]["valor"], k["3.4"]["origen"], k["3.4"]["demo"]) == ("33.33", "calculado", False)  # 3 de 9 créditos
        assert k["3.1"]["valor"] is None and "2025-10" in k["3.1"]["motivo"]
        assert k["3.8"]["valor"] is None and k["3.8"]["motivo"] and k["3.8"]["proxima_meta"]["valor"] == "35.00"
        assert d["resumen"] == {"con_valor": 1, "con_meta": 0, "cumplen": 0, "total": 9}

    def test_par30_sin_pagos_del_corte_es_nulo(self, api, datos):
        Pago.objects.filter(periodo="2026-10").delete()
        assert tablero(api("gerencia"))[1]["3.4"]["valor"] is None

    def test_cartera_incluye_creditos_sin_barrio_y_marca_demo(self, api, datos):
        carga = CargaDatos.objects.create(nombre_archivo="s", hash_archivo="s", tipo="creditos", periodo="2026-10", usuario=datos["usuarios"]["admin"], es_seed=True)
        c = Credito.objects.first()
        Credito.objects.create(codigo_credito="SZ", socio=c.socio, monto=1000, fecha_desembolso=datetime.date(2026, 10, 5), plazo_meses=6, estado="vigente", carga=carga)
        Pago.objects.filter(credito=c, periodo="2026-10").update(dias_atraso=40)
        k = tablero(api("gerencia"))[1]["3.4"]
        assert k["valor"] == "10.00" and k["demo"] is True

    def test_captaciones_crecen_solo_con_ambos_archivos(self, api, base):
        com = {"agencia": base["agencias"]["MATRIZ"], "fecha_apertura": datetime.date(2024, 1, 1), "socio_hash": "A",
               "carga": CargaDatos.objects.create(nombre_archivo="x", hash_archivo="x", tipo="ahorros", usuario=base["usuarios"]["admin"])}
        for p, saldo in (("2025-10", 60), ("2026-07", 100), ("2026-10", 100)):
            CuentaAhorro.objects.create(**com, periodo=p, saldo=saldo, estado_cuenta="activa")
        for p, monto, estado in (("2025-10", 40, "vigente"), ("2025-10", 999, "cancelado"), ("2026-10", 50, "vigente")):
            DepositoPlazo.objects.create(**com, periodo=p, monto=monto, estado_deposito=estado, fecha_vencimiento=datetime.date(2027, 1, 1))
        assert tablero(api("gerencia"))[1]["3.6"]["valor"] == "50.00"
        trimestral = tablero(api("gerencia"), comparar=3)[1]["3.6"]
        assert trimestral["valor"] is None and "2026-07" in trimestral["motivo"]

    def test_sin_datos_y_parametros_no_validos(self, api, base):
        d, k = tablero(api("gerencia"))
        assert all(i["valor"] is None for i in k.values()) and len(d["meses"]) == 13
        assert api("gerencia").get(URL, {"periodo": "2026-13"}).status_code == 400 and api("gerencia").get(URL, {"comparar": 5}).status_code == 400

    def test_permisos(self, api, base):
        assert [api(u).get(URL).status_code for u in ("admin", "gerencia", "supervisor", "metodologia", "jefe", "oficial")] == [200, 200, 200, 200, 403, 403]
        assert guardar(api("metodologia"), "3.9", valor="9").status_code == 403


@pytest.mark.django_db
class TestEdicion:
    def test_valor_registrado_manda_sobre_el_calculado_y_se_audita(self, api, datos):
        g = api("gerencia")
        assert guardar(g, "3.4", valor="4.5", nota="Balance oficial", metas=[(2027, 1, "5")]).status_code == 200
        k = tablero(g)[1]["3.4"]
        assert (k["valor"], k["origen"], k["calculado"], k["registro"]["registrado_por"]) == ("4.50", "registrado", "0.00", "gerencia")
        assert k["metas"][0]["valor"] == "5.00" and k["proxima_meta"]["etiqueta"] == "T1 2027"
        assert set(HistorialCambios.objects.filter(entidad_afectada="KPI#3.4").values_list("accion", flat=True)) == {"kpi_metas_actualizadas", "kpi_valor_registrado"}

    def test_guardar_sin_cambios_no_audita_y_vacio_borra(self, api, base):
        g = api("gerencia")
        guardar(g, "3.9", valor="9", metas=[(2028, 0, "9.5")])
        n = HistorialCambios.objects.filter(entidad_afectada="KPI#3.9").count()
        guardar(g, "3.9", valor="9.00", metas=[(2028, 0, "9.50")])
        assert HistorialCambios.objects.filter(entidad_afectada="KPI#3.9").count() == n == 1  # la meta 2028 ya venía del cliente
        guardar(g, "3.9", valor="", metas=[(2028, 0, None)])
        assert not ValorKPI.objects.exists() and not MetaKPI.objects.filter(codigo="3.9", anio=2028).exists()

    def test_crecimiento_registrado_es_anual(self, api, base):
        guardar(api("gerencia"), "3.5", valor="12")
        assert tablero(api("gerencia"))[1]["3.5"]["valor"] == "12.00"
        k = tablero(api("gerencia"), comparar=3)[1]["3.5"]
        assert k["valor"] is None and "año anterior" in k["motivo"]

    def test_valores_no_validos_no_guardan_nada(self, api, base):
        g, antes = api("gerencia"), MetaKPI.objects.count()
        for cod, extra in (("3.3", {"valor": "101"}), ("3.3", {"valor": "abc"}), ("3.3", {"valor": "NaN"}), ("3.3", {"periodo": "2099-01"}),
                           ("3.3", {"valor": "5", "metas": [(2027, 1, "-1")]}), ("3.3", {"metas": [(2035, 1, "5")]}), ("9.9", {"valor": "5"})):
            r = guardar(g, cod, **extra)
            assert r.status_code == 400, (cod, extra, r.content)
        assert not ValorKPI.objects.exists() and MetaKPI.objects.count() == antes
        assert guardar(g, "3.3", metas=[(2027, 2, "200")]).json()["error"]["details"][0]["campo"] == "metas.1"
