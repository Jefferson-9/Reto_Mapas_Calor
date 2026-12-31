"""Regresiones de la revisión de seguridad: límites de acceso, exportaciones, parámetros malformados y configuración de producción."""

import os
import subprocess
import sys

import pytest
from rest_framework.test import APIClient

from conftest import PASSWORD
from modules.cartera.models import CargaDatos
from modules.reportes.exportadores import ExportadorCSV, ExportadorPDF
from modules.usuarios.models import IntentoAcceso

LOGIN = "/api/v1/auth/login/"


def _login(ip_enviada, password="mala", username="jefe"):
    return APIClient().post(LOGIN, {"username": username, "password": password}, format="json", HTTP_X_FORWARDED_FOR=ip_enviada)


@pytest.mark.django_db
class TestLimitesDeAcceso:
    def test_inventar_direcciones_no_evita_el_bloqueo(self, base):
        # El proxy agrega al final la dirección real; lo anterior lo escribe el cliente
        for i in range(5):
            _login(f"10.0.0.{i}, 203.0.113.7")
        assert _login("10.9.9.9, 203.0.113.7", PASSWORD).status_code == 401
        assert set(IntentoAcceso.objects.values_list("ip", flat=True)) == {"203.0.113.7"}

    def test_el_bloqueo_no_afecta_a_quien_entra_desde_otro_equipo(self, base):
        for _ in range(5):
            _login("203.0.113.7")
        assert _login("203.0.113.8", PASSWORD).status_code == 200

    def test_limite_de_tasa_por_direccion_real(self, base, monkeypatch):
        from core.security.throttles import LoginRateThrottle

        monkeypatch.setattr(LoginRateThrottle, "THROTTLE_RATES", {"login": "3/min"})
        codigos = [_login(f"10.0.0.{i}, 203.0.113.7", username=f"u{i}").status_code for i in range(4)]
        assert codigos == [401, 401, 401, 429]

    def test_direccion_mal_formada_no_rompe_el_acceso(self, base):
        assert _login("no-es-una-ip", PASSWORD).status_code == 200


class TestExportaciones:
    REPORTE = {"titulo": "T", "metadatos": [("Filtros", "dentro de: <img src='file:///etc/hostname'/> & <b>x")], "notas": [],
               "columnas": ["Zona", "Valor"], "filas": [["=HYPERLINK(\"http://x\")", "-5.20"], ["@SUM(A1)", None]]}

    def test_csv_no_entrega_formulas(self):
        texto = ExportadorCSV().generar(self.REPORTE).decode("utf-8-sig")
        assert "'=HYPERLINK" in texto and "'@SUM" in texto
        assert ",-5.20" in texto  # un número negativo sigue siendo un número

    def test_pdf_trata_los_nombres_como_texto(self):
        assert ExportadorPDF().generar(self.REPORTE)[:4] == b"%PDF"


@pytest.mark.django_db
@pytest.mark.parametrize("ruta", [
    "usuarios/?page_size=abc", "usuarios/?agencia=abc", "usuarios/?cursor=WyJhIiwiYiJd", "historial/?desde=abc", "historial/?cursor=WyJhIiwiYiJd",
    "cargas/?desde=abc", "cargas/?usuario=abc", "observados/?carga=abc", "indicadores/?page_size=abc", "mapa/zonas/?padre=²",
])
def test_parametros_malformados_no_causan_error_interno(api, datos, ruta):
    assert api("admin").get(f"/api/v1/{ruta}").status_code in (200, 400)


@pytest.mark.django_db
def test_la_documentacion_de_la_api_no_se_publica(base):
    assert APIClient().get("/api/v1/schema/").status_code == 404
    assert APIClient().get("/api/v1/docs/").status_code == 404


@pytest.mark.django_db
def test_una_carga_fallida_no_deja_el_archivo_en_el_servidor(api, base, monkeypatch, settings, tmp_path):
    from django.core.files.uploadedfile import SimpleUploadedFile

    from modules.cartera.services.cargas import ServicioCargas

    settings.PRIVATE_UPLOAD_ROOT = tmp_path
    csv = ("codigo_socio,cedula,nombre,agencia_codigo,fecha_ingreso,latitud,longitud\n"
           "S900,1100000001,Persona,MATRIZ,2026-01-10,-3.990123,-79.210123\n").encode()
    r = api("admin").post("/api/v1/cargas/", {"archivo": SimpleUploadedFile("s.csv", csv), "tipo": "socios", "periodo": "2026-10"}, format="multipart")
    assert r.status_code == 201 and r.json()["data"]["estado"] == "requiere_revision", r.content
    monkeypatch.setattr(ServicioCargas, "_persistir", lambda *a: 1 / 0)
    carga = CargaDatos.objects.get()
    ruta = _raiz() / carga.ruta_archivo
    assert ruta.exists()
    assert api("admin").post(f"/api/v1/cargas/{carga.id}/confirmar/").status_code == 500
    assert not ruta.exists()


def _raiz():
    from config.container import servicio_cargas

    return servicio_cargas().almacen.raiz


class TestArranqueEnProduccion:
    BUENO = {"DJANGO_SECRET_KEY": "k" * 60, "CEDULA_HMAC_KEY": "h" * 60, "POSTGRES_PASSWORD": "c" * 24,
             "DJANGO_ALLOWED_HOSTS": "mapas.example", "DJANGO_TRUSTED_ORIGINS": "https://mapas.example"}

    def _arranca(self, **cambios):
        entorno = {**os.environ, **self.BUENO, **cambios, "DJANGO_SETTINGS_MODULE": "config.settings.production"}
        return subprocess.run([sys.executable, "-c", "import config.settings.production"], env=entorno, capture_output=True).returncode == 0

    def test_acepta_una_configuracion_segura(self):
        assert self._arranca()

    @pytest.mark.parametrize("cambio", [
        {"CEDULA_HMAC_KEY": "corta"}, {"CEDULA_HMAC_KEY": "reemplaza-con-otra-clave-larga-y-aleatoria-000"}, {"CEDULA_HMAC_KEY": "k" * 60},
        {"POSTGRES_PASSWORD": "reemplaza-esta-contrasena"}, {"DJANGO_TRUSTED_ORIGINS": "http://mapas.example"},
    ])
    def test_se_niega_con_valores_inseguros(self, cambio):
        assert not self._arranca(**cambio)
