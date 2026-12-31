"""Cálculos puros de analítica: rangos de leyenda, agregación por nivel y puntaje de potencial (sección 6.4)."""

from decimal import Decimal

from core.utils.numeros import razon_pct, redondear
from modules.cartera.services.indicadores import agregar, tendencia

PALETA_SECUENCIAL = ["#fde7b0", "#f8c46a", "#ef9a3a", "#d9631f", "#a8351a"]
VARIABLES_POTENCIAL = ["penetracion_baja", "hogares", "crecimiento", "prospectos", "mora_baja"]
INDICADORES = ["total_socios", "total_creditos", "monto_cartera", "creditos_atrasados", "saldo_vencido", "tasa_morosidad", "par30_pct", "penetracion_pct"]
# Oportunidad y mercado: usan datos de la zona y los posibles socios registrados, no solo la cartera
MERCADO = ["hogares", "negocios", "brecha_penetracion_pct", "cuota_mercado_pct", "potencial_colocacion"]
INDICADORES_ZONA = INDICADORES + MERCADO
# La cuota de mercado, los hogares y los negocios no tienen historia: solo se conoce su valor actual
COMPARABLES = [*INDICADORES, "brecha_penetracion_pct", "potencial_colocacion"]
RAZONES = {"tasa_morosidad", "par30_pct", "penetracion_pct"}


def rangos_leyenda(valores, clases=5, paleta=PALETA_SECUENCIAL):
    """Cortes por cuantiles (únicos y crecientes). La misma lista alimenta la expresión `step` del mapa y la leyenda."""
    vals = sorted(float(v) for v in valores if v is not None)
    if not vals:
        return []
    if vals[0] == vals[-1]:
        return [{"desde": vals[0], "hasta": vals[-1], "color": paleta[len(paleta) // 2]}]
    cortes = []
    for i in range(1, clases):
        q = vals[min(len(vals) - 1, int(round(i * (len(vals) - 1) / clases)))]
        if not cortes or q > cortes[-1]:
            cortes.append(q)
    limites = [vals[0], *[c for c in cortes if vals[0] < c < vals[-1]], vals[-1]]
    paso = len(paleta) / max(1, len(limites) - 1)
    return [{"desde": limites[i], "hasta": limites[i + 1], "color": paleta[min(len(paleta) - 1, int(i * paso))]} for i in range(len(limites) - 1)]


def _suma(valores):
    """Suma completa o None: un dato faltante no se trata como cero."""
    return None if not valores or any(v is None for v in valores) else sum(valores)


def potencial_colocacion(fila, hogares):
    """Demanda estimada de crédito de una zona hoja: hogares que aún no son socios × cartera promedio por socio de la zona."""
    if hogares is None or not fila["total_socios"]:
        return None
    return Decimal(max(0, hogares - fila["total_socios"])) * Decimal(fila["monto_cartera"]) / fila["total_socios"]


def mercado(filas, zonas, prospectos):
    """Indicadores de oportunidad y mercado de un grupo de zonas hoja con datos.

    brecha = 100 − penetración (mínimo 0); cuota = socios / (socios + posibles socios registrados) × 100.
    Sin posibles socios registrados la cuota es None: un 100 % solo diría que nadie ha levantado el mercado.
    """
    socios = sum(f["total_socios"] for f in filas)
    hogares = _suma([zonas[f["zona_id"]]["hogares_estimados"] for f in filas])
    negocios = _suma([zonas[f["zona_id"]]["negocios_estimados"] for f in filas])
    posibles = sum(prospectos.get(f["zona_id"], 0) for f in filas)
    potencial = _suma([potencial_colocacion(f, zonas[f["zona_id"]]["hogares_estimados"]) for f in filas])
    return {
        "hogares": hogares, "negocios": negocios,
        "brecha_penetracion_pct": max(Decimal("0.00"), 100 - razon_pct(socios, hogares)) if hogares else None,
        "cuota_mercado_pct": razon_pct(socios, socios + posibles) if posibles else None,
        "potencial_colocacion": None if potencial is None else redondear(potencial),
    }


def agregar_por_nivel(jer, hojas, filas_por_zona, nivel, padre_id=None, prospectos=None):
    """Zonas del nivel pedido (en ámbito) con indicadores sumando sus hojas en ámbito. Sin hojas con datos → None.

    Con `prospectos` ({zona: cantidad}) añade los indicadores de mercado.
    """
    hogares = {z: jer.por_id[z]["hogares_estimados"] for z in hojas if z in jer.por_id}
    destino = {}
    for h in hojas:
        cadena = [h, *jer.ancestros(h)]
        objetivo = next((z for z in cadena if jer.por_id[z]["tipo_zona"] == nivel), None)
        if objetivo is None:
            continue
        if padre_id is not None and padre_id not in cadena:
            continue
        destino.setdefault(objetivo, []).append(h)
    out = []
    for zid, hs in destino.items():
        filas = [filas_por_zona[h] for h in hs if h in filas_por_zona]
        ind = agregar(filas, hogares) if filas else None
        if ind and prospectos is not None:
            ind.update(mercado(filas, jer.por_id, prospectos))
        out.append({"zona_id": zid, "hojas": hs, "indicadores": ind})
    return out


def comparar_valores(serie):
    """serie: lista [(periodo, valor|None)] ordenada. Diferencias y tendencia entre períodos consecutivos (RF-010.02/03/04)."""
    pasos = []
    for (p0, v0), (p1, v1) in zip(serie, serie[1:]):
        dif = None if v0 is None or v1 is None else Decimal(str(v1)) - Decimal(str(v0))
        pasos.append({"desde": p0, "hasta": p1, "diferencia": None if dif is None else str(dif), "tendencia": tendencia(v0, v1),
                      "falta_informacion": v0 is None or v1 is None})
    return pasos


def normalizar(valores):
    """Min-máx a [0, 1] entre las zonas del mismo nivel y ámbito. Valores iguales → 0.5 (sin diferenciación)."""
    presentes = [v for v in valores.values() if v is not None]
    if not presentes:
        return {k: None for k in valores}
    lo, hi = min(presentes), max(presentes)
    return {k: (None if v is None else (0.5 if hi == lo else (v - lo) / (hi - lo))) for k, v in valores.items()}


def puntajes(crudos, pesos, bandas):
    """crudos: {zona: {penetracion, hogares, crecimiento, prospectos, mora}}. Devuelve {zona: {puntaje, banda, variables}}.

    puntaje = Σ(peso × variable) / Σ(pesos de las variables disponibles). No es un modelo predictivo entrenado.
    """
    zonas = list(crudos)
    norm = {
        "penetracion_baja": {z: (None if v is None else 1 - v) for z, v in normalizar({z: crudos[z]["penetracion"] for z in zonas}).items()},
        "hogares": normalizar({z: crudos[z]["hogares"] for z in zonas}),
        "crecimiento": normalizar({z: crudos[z]["crecimiento"] for z in zonas}),
        "prospectos": normalizar({z: crudos[z]["prospectos"] for z in zonas}),
        "mora_baja": {z: (None if v is None else 1 - v) for z, v in normalizar({z: crudos[z]["mora"] for z in zonas}).items()},
    }
    alto, medio = float(bandas["alto"]), float(bandas["medio"])
    out = {}
    for z in zonas:
        num = den = 0.0
        variables = {}
        for var, w in pesos.items():
            w = float(w)
            v = norm[var][z]
            variables[var] = {"normalizado": None if v is None else round(v, 4), "peso": w, "sin_datos": v is None}
            if v is not None and w > 0:
                num += w * v
                den += w
        if den == 0:
            out[z] = {"puntaje": None, "banda": "sin_datos", "variables": variables}
            continue
        s = num / den
        out[z] = {"puntaje": round(s, 4), "banda": "alto" if s >= alto else ("medio" if s >= medio else "bajo"), "variables": variables}
    return out
