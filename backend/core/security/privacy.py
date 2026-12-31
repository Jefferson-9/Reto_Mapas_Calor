"""Privacidad de la cédula: solo se guarda una huella HMAC (para duplicados y búsqueda) y una máscara."""

import hashlib
import hmac
import re

from django.conf import settings


def normalizar_cedula(valor):
    return re.sub(r"\D", "", str(valor or ""))


def cedula_hash(valor):
    ced = normalizar_cedula(valor)
    if not ced:
        return ""
    return hmac.new(settings.CEDULA_HMAC_KEY.encode(), ced.encode(), hashlib.sha256).hexdigest()


def cedula_mascara(valor):
    ced = normalizar_cedula(valor)
    if not ced:
        return ""
    visibles = ced[-4:]
    return "*" * max(len(ced) - 4, 2) + visibles


def normalizar_identificador(valor):
    """Número de socio: puede ser un código interno, una cédula o un pasaporte. Sin espacios, en mayúsculas y sin ceros a la izquierda."""
    s = re.sub(r"[^0-9A-Z]", "", re.sub(r"\.0+$", "", str(valor or "").strip().upper()))
    return s.lstrip("0")


def identificador_hash(valor):
    ident = normalizar_identificador(valor)
    if not ident:
        return ""
    return hmac.new(settings.CEDULA_HMAC_KEY.encode(), f"socio:{ident}".encode(), hashlib.sha256).hexdigest()


def identificador_mascara(valor):
    """Los códigos son cortos: se muestran como mucho los tres últimos caracteres y nunca más de la mitad."""
    ident = normalizar_identificador(valor)
    n = min(3, len(ident) // 2)
    return "****" + (ident[-n:] if n else "") if ident else ""


def cedula_valida_formato(valor):
    ced = normalizar_cedula(valor)
    return 10 <= len(ced) <= 13
