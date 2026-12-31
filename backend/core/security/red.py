"""Dirección IP de quien hace la solicitud, para el bloqueo por intentos, los límites de tasa y las sesiones."""

import ipaddress

from rest_framework.throttling import BaseThrottle


def ip_cliente(request):
    """Toma solo la dirección que agrega el proxy propio (NUM_PROXIES): el resto de X-Forwarded-For lo puede inventar el cliente."""
    try:
        return str(ipaddress.ip_address(BaseThrottle().get_ident(request).strip()))
    except ValueError:
        return request.META.get("REMOTE_ADDR")
