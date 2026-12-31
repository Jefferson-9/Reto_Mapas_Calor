"""Ahorros y DPF por corte, con los encabezados reales de la cooperativa y datos inventados."""

import datetime
import io
import json
import zipfile
from decimal import Decimal
from xml.sax.saxutils import escape

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from core.exceptions import DomainError
from core.security.privacy import identificador_hash, identificador_mascara
from modules.auditoria.models import HistorialCambios
from modules.cartera.models import CuentaAhorro, DepositoPlazo, FilaStaging, IndicadorZonaPeriodo, RegistroObservado, Socio
from modules.cartera.services import lector
from modules.cartera.services.validacion import parse_fecha
from modules.territorio.models import Agencia

URL = "/api/v1/cargas/"
CAB_AHORROS = ["CSUCURSAL", "NOMBRE_DE_AGENCIA", "NUMEROSOCIO", "GENERO", "EDAD", "SALDOCONTABLE", "FAPERTURA", "PROMEDIOSEMESTRAL", "ESTATUSCUENTA",
               "DESCRIPCIONPRODUCTO", "FNACIMIENTO", "NIVELINSTRUCCION", "PROVINCIA_DOMICILIO", "ULTIMO_MOVIMIENTO"]
CAB_DPF = ["NUMEROSOCIO", "CSUCURSAL", "USUARIO", "SEGMENTO", "FAPERTURA", "FVENCIMIENTO", "PLAZO", "MONTO", "ESTATUSPLAZO", "ESTADOCUENTA",
           "INTERESVENCIMIENTO", "TASA", "RENOVACION", "FRECUENCIA"]
CEDULA = "1100000001"


def ahorro(socio="100001", agencia="1", saldo="100.50", apertura="15-01-2020", provincia="LOJA", edad="35", mov="31/10/2026"):
    return [agencia, "", socio, "F", edad, saldo, apertura, "90.00", "ACTIVA", "AHORRO SOCIO", "1985-03-04 00:00:00", "PRIMARIA", provincia, mov]


def dpf(socio="100001", agencia="27", monto="5000.00", estado="VIGENTE"):
    return [socio, agencia, "usuariox", "SOCIO", "2026-04-15 00:00:00", "2026-10-15 00:00:00", "6", monto, "POR VENCER", estado, "181.25", "7.25", "SI", "ALVENCIMIENTO"]


def xlsx(filas, nombre="datos.xlsx"):
    """Excel mínimo: textos en línea y números como números."""
    def celda(v):
        if v is None or v == "":
            return "<c/>"
        return f"<c><v>{v}</v></c>" if isinstance(v, (int, float)) else f'<c t="inlineStr"><is><t>{escape(v)}</t></is></c>'

    hoja = "".join(f'<row r="{i}">' + "".join(celda(v) for v in f) + "</row>" for i, f in enumerate(filas, 1))
    ns = "http://schemas.openxmlformats.org"
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("[Content_Types].xml", f'<Types xmlns="{ns}/package/2006/content-types"/>')
        z.writestr("_rels/.rels", f'<Relationships xmlns="{ns}/package/2006/relationships"><Relationship Id="r1" '
                   f'Type="{ns}/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr("xl/workbook.xml", f'<workbook xmlns="{ns}/spreadsheetml/2006/main" xmlns:r="{ns}/officeDocument/2006/relationships">'
                   '<sheets><sheet name="Sheet1" sheetId="1" r:id="r1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", f'<Relationships xmlns="{ns}/package/2006/relationships"><Relationship Id="r1" '
                   f'Type="{ns}/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="{ns}/spreadsheetml/2006/main"><sheetData>{hoja}</sheetData></worksheet>')
    return SimpleUploadedFile(nombre, b.getvalue())


def subir(cli, filas, tipo="ahorros", periodo="2026-10", **extra):
    cab = CAB_AHORROS if tipo == "ahorros" else CAB_DPF
    return cli.post(URL, {"archivo": xlsx([cab, *filas]), "tipo": tipo, "periodo": periodo, **extra}, format="multipart")


def cargar(cli, filas, **kw):
    r = subir(cli, filas, **kw)
    assert r.status_code == 201, r.content
    c = cli.post(f"{URL}{r.json()['data']['id']}/confirmar/", {"aceptar_periodo": kw.get("tipo") == "dpf"}, format="json")
    assert c.status_code == 200, c.content
    return c.json()["data"]


@pytest.mark.django_db
class TestAhorros:
    def test_excel_de_la_cooperativa_se_reconoce_sin_mapeo_y_totaliza(self, api):
        cli = api("admin")
        d = subir(cli, [ahorro(), ahorro(socio="", saldo="0.10", provincia=""), ahorro(socio=CEDULA, agencia="26", saldo="9.40", edad="N")]).json()["data"]
        assert d["estado"] == "requiere_revision" and d["faltantes"] == []
        assert d["resumen"]["validos"] == 3
        assert d["resumen"]["corte"] == {"monto": "110.00", "sin_socio": 1, "sin_provincia": 1, "fecha_max": "2026-10-31", "reemplaza": 0}
        assert {"FNACIMIENTO", "NOMBRE_DE_AGENCIA"} <= set(d["resumen"]["no_reconocidas"])
        assert CuentaAhorro.objects.count() == 0
        r = cli.post(f"{URL}{d['id']}/confirmar/").json()["data"]
        assert r["cargados"] == 3 and r["periodos_recalculados"] == []
        c = CuentaAhorro.objects.get(socio_hash=identificador_hash("100001"))
        assert (c.saldo, c.fecha_apertura, c.estado_cuenta, c.genero, c.edad) == (Decimal("100.50"), datetime.date(2020, 1, 15), "activa", "F", 35)
        assert c.agencia.codigo == "1" and c.provincia == "LOJA" and c.fecha_ultimo_movimiento == datetime.date(2026, 10, 31)
        assert Socio.objects.count() == 0 and IndicadorZonaPeriodo.objects.count() == 0

    def test_numero_de_socio_y_datos_no_usados_nunca_se_guardan(self, api):
        cli = api("admin")
        r = subir(cli, [ahorro(socio=CEDULA), ahorro(socio="123456", agencia="99"), ahorro(socio="PA123456", saldo="x")])
        d = r.json()["data"]
        guardado = json.dumps(list(FilaStaging.objects.values("datos", "fila_raw"))) + r.content.decode()
        for dato in (CEDULA, "123456", "1985-03-04"):
            assert dato not in guardado
        cli.post(f"{URL}{d['id']}/confirmar/")
        obs = cli.get("/api/v1/observados/?tipo=ahorros").content.decode()
        assert "123456" not in obs and identificador_hash("123456") not in obs and "****456" in obs
        assert "socio" not in json.dumps([e.valor_nuevo["cambios"] for e in HistorialCambios.objects.filter(accion="carga_confirmada") if "cambios" in e.valor_nuevo])

    def test_vista_previa_sin_columnas_obligatorias_enmascara_el_numero(self, api):
        cab = ["OFICINA", "NRO", "SALDO"]
        r = api("admin").post(URL, {"archivo": xlsx([cab, ["1", "100001", "5.5"]]), "tipo": "ahorros", "periodo": "2026-10"}, format="multipart")
        d = r.json()["data"]
        assert "agencia_codigo" in d["faltantes"] and "100001" not in r.content.decode()

    def test_un_corte_nuevo_reemplaza_solo_su_periodo(self, api):
        cli = api("admin")
        cargar(cli, [ahorro(mov="30/09/2026", saldo="1")], periodo="2026-09")
        cargar(cli, [ahorro(), ahorro(), ahorro(agencia="99")])
        viejo = RegistroObservado.objects.get()
        d = subir(cli, [ahorro(saldo="7")]).json()["data"]
        assert d["resumen"]["corte"]["reemplaza"] == 2
        r = cli.post(f"{URL}{d['id']}/confirmar/").json()["data"]
        assert r["resumen"]["corte"]["reemplaza"] == 2
        assert [c.saldo for c in CuentaAhorro.objects.filter(periodo="2026-10")] == [Decimal("7.00")]
        assert CuentaAhorro.objects.filter(periodo="2026-09").count() == 1
        viejo.refresh_from_db()
        assert viejo.estado == "descartado"  # corregirlo ahora duplicaría una cuenta del corte nuevo

    def test_archivo_sin_filas_validas_no_borra_el_corte(self, api):
        cli = api("admin")
        cargar(cli, [ahorro()])
        d = subir(cli, [ahorro(agencia="99")]).json()["data"]
        r = cli.post(f"{URL}{d['id']}/confirmar/")
        assert r.status_code == 400 and r.json()["error"]["code"] == "SIN_REGISTROS_VALIDOS"
        assert CuentaAhorro.objects.count() == 1

    def test_periodo_distinto_al_del_archivo_exige_confirmacion_expresa(self, api):
        cli = api("admin")
        d = subir(cli, [ahorro()], periodo="2026-12").json()["data"]
        r = cli.post(f"{URL}{d['id']}/confirmar/")
        assert r.status_code == 400 and r.json()["error"]["code"] == "PERIODO_NO_COINCIDE" and CuentaAhorro.objects.count() == 0
        r = cli.post(f"{URL}{d['id']}/confirmar/", {"aceptar_periodo": True}, format="json")
        assert r.status_code == 200 and CuentaAhorro.objects.get().periodo == "2026-12"

    def test_validaciones_de_fila(self, api):
        filas = [ahorro(saldo="1,5"), ahorro(apertura="31-02-2020"), ahorro(apertura="01-11-2026"), ahorro(agencia=""), ahorro(edad="200"), ahorro(saldo="-3")]
        d = subir(api("admin"), filas).json()["data"]
        assert [m["clasificacion"] for m in d["muestra"]] == ["rechazado", "rechazado", "observado", "observado", "observado", "observado"]

    def test_promedio_semestral_negativo_no_descarta_la_cuenta(self, api):
        fila = ahorro()
        fila[CAB_AHORROS.index("PROMEDIOSEMESTRAL")] = "-4.20"
        cargar(api("admin"), [fila])
        assert CuentaAhorro.objects.get().promedio_semestral == Decimal("-4.20")

    def test_corregir_un_observado_lo_agrega_al_corte(self, api):
        cli = api("admin")
        cargar(cli, [ahorro(), ahorro(socio="200002", agencia="99", saldo="33")])
        o = RegistroObservado.objects.get()
        assert cli.post(f"/api/v1/observados/{o.id}/corregir/", {"datos": {}}, format="json").status_code == 400
        r = cli.post(f"/api/v1/observados/{o.id}/corregir/", {"datos": {"agencia_codigo": "02"}, "nota": "Código corregido"}, format="json")
        assert r.status_code == 200, r.content
        c = CuentaAhorro.objects.get(saldo=33)
        assert c.agencia.codigo == "2" and c.socio_hash == identificador_hash("200002")
        otro = cargar(cli, [ahorro(), ahorro(agencia="99", saldo="44")])
        o = RegistroObservado.objects.get(carga_id=otro["id"])
        cli.post(f"/api/v1/observados/{o.id}/corregir/", {"datos": {"agencia_codigo": "3", "numero_socio": "300003"}}, format="json")
        assert CuentaAhorro.objects.get(saldo=44).socio_hash == identificador_hash("300003")
        assert "300003" not in json.dumps(HistorialCambios.objects.filter(accion="observado_corregido").latest("secuencia").valor_nuevo)

    def test_plantilla_en_csv_se_puede_cargar(self, api):
        cli = api("admin")
        for tipo in ("ahorros", "dpf"):
            contenido = cli.get(f"/api/v1/esquemas/{tipo}/plantilla.csv").content
            r = cli.post(URL, {"archivo": SimpleUploadedFile("p.csv", contenido), "tipo": tipo, "periodo": "2026-10"}, format="multipart")
            assert r.json()["data"]["resumen"]["validos"] == 1, r.content


@pytest.mark.django_db
class TestDepositos:
    def test_carga_de_dpf(self, api):
        cli = api("admin")
        r = cargar(cli, [dpf(), dpf(socio="", monto="10.25", estado="CANCELADO")], tipo="dpf")
        assert r["resumen"]["corte"]["monto"] == "5010.25" and "sin_provincia" not in r["resumen"]["corte"]
        p = DepositoPlazo.objects.get(monto=5000)
        assert p.fecha_vencimiento == datetime.date(2026, 10, 15) and p.plazo_meses == 6 and p.tasa == Decimal("7.25") and p.renovacion
        assert p.agencia.codigo == "27" and p.estado_deposito == "vigente"

    def test_mismo_socio_coincide_entre_ahorros_y_dpf(self, api):
        cli = api("admin")
        cargar(cli, [ahorro(socio="0" + CEDULA[2:])])
        cargar(cli, [dpf(socio=CEDULA[2:])], tipo="dpf")
        assert CuentaAhorro.objects.get().socio_hash == DepositoPlazo.objects.get().socio_hash != ""


@pytest.mark.django_db
def test_agencias_de_la_cooperativa_registradas():
    assert Agencia.objects.filter(codigo__in=["1", "26", "27"]).count() == 3 and Agencia.objects.count() == 22


@pytest.mark.django_db
def test_excel_tambien_sirve_para_socios(api, base):
    cab = ["codigo_socio", "cedula", "nombre", "agencia_codigo", "fecha_ingreso", "latitud", "longitud"]
    archivo = xlsx([cab, ["N1", 1100000001, "Ana Uno", "MATRIZ", "2026-10-01", -3.990012, -79.210012]])
    d = api("admin").post(URL, {"archivo": archivo, "tipo": "socios", "periodo": "2026-10"}, format="multipart").json()["data"]
    assert d["resumen"]["validos"] == 1, d


class TestLector:
    def _abrir(self, tmp_path, contenido, nombre="a.xlsx"):
        p = tmp_path / nombre
        p.write_bytes(contenido)
        return p, lector.abrir(p)

    def test_filas_en_blanco_y_celdas_numericas(self, tmp_path):
        p, f = self._abrir(tmp_path, xlsx([["a", "b", ""], [1, 0.5], [], ["x", 2.0, "sobra"], [], []]).read())
        assert f["encabezados"] == ["a", "b"]
        filas = [fila for b in lector.leer_bloques(p, f, 10) for fila in b]
        assert filas == [{"a": "1", "b": "0.5"}, {"a": "", "b": ""}, {"a": "x", "b": "2"}]

    def test_limite_de_filas(self, tmp_path):
        p, f = self._abrir(tmp_path, xlsx([["a", "b"], *[["1", "2"]] * 5]).read())
        with pytest.raises(DomainError) as e:
            list(lector.leer_bloques(p, f, 4))
        assert e.value.code == "ARCHIVO_DEMASIADO_GRANDE"

    @pytest.mark.parametrize("contenido,codigo", [
        (b"a,b\n1,2\n", "ARCHIVO_INVALIDO"), (xlsx([]).read(), "ARCHIVO_VACIO"), (xlsx([["a", "a"], ["1", "2"]]).read(), "ARCHIVO_INVALIDO"),
        (xlsx([["a", "", "b"], ["1", "", "2"]]).read(), "ARCHIVO_INVALIDO"),
    ])
    def test_rechaza_contenido_no_valido(self, tmp_path, contenido, codigo):
        with pytest.raises(DomainError) as e:
            self._abrir(tmp_path, contenido)
        assert e.value.code == codigo

    def test_rechaza_excel_que_se_infla(self, tmp_path, monkeypatch):
        monkeypatch.setattr(lector, "MAX_XLSX_DESCOMPRIMIDO", 100)
        with pytest.raises(DomainError) as e:
            self._abrir(tmp_path, xlsx([["a", "b"]]).read())
        assert e.value.code == "ARCHIVO_DEMASIADO_GRANDE"


@pytest.mark.parametrize("texto", ["2020-01-15", "2020-01-15 00:00:00", "15-01-2020", "15/01/2020"])
def test_formatos_de_fecha(texto):
    assert parse_fecha(texto) == datetime.date(2020, 1, 15)


def test_huella_y_mascara_del_numero_de_socio():
    assert identificador_hash("0102") == identificador_hash(" 102 ") == identificador_hash("102.0") != identificador_hash("103")
    assert identificador_hash("PA102") != identificador_hash("102") and identificador_hash("") == ""
    assert [identificador_mascara(v) for v in ("", "7", "42", "123456", CEDULA)] == ["", "****", "****2", "****456", "****001"]
