"""Matriz oportunidad / fortaleza (4 cuadrantes). Funciones puras: sin base de datos ni HTTP.

Cada índice va de 0 a 100: Σ(peso × puntos) / Σ(pesos con datos). Los puntos comparan la zona con las demás del
mismo período (mín-máx); los días sin visita usan una escala fija. Los pesos y los cortes se guardan en la versión de criterios.
"""

from core.utils.numeros import normalizar

DIAS_SIN_ATENCION = 90  # con estos días sin visita (o si nunca se visitó) la atención vale 0 puntos
COBERTURA_MINIMA = 50  # % de los pesos aplicables que debe tener datos para calcular el índice

COMPONENTES = {
    "oportunidad": {
        "densidad": "Familias y negocios",
        "brecha": "Brecha de penetración",
        "potencial": "Potencial de colocación",
        "morosidad": "Morosidad (menos es mejor)",
    },
    "fortaleza": {
        "cuota": "Cuota de mercado",
        "vinculacion": "Vinculación (créditos activos por socio)",
        "conversion": "Conversión en visitas",
        "atencion": "Días desde la última visita (menos es mejor)",
    },
}
DE_VISITAS = {"conversion", "atencion"}
INDICE = {"oportunidad": "indice_oportunidad", "fortaleza": "indice_fortaleza"}

# cuadrante: (operador sobre oportunidad, operador sobre fortaleza)
CUADRANTES = {"alta_fuerte": (">=", ">="), "alta_debil": (">=", "<"), "baja_fuerte": ("<", ">="), "baja_debil": ("<", "<")}


def _numero(v):
    if isinstance(v, bool):
        raise ValueError
    n = float(v)
    if not 0 <= n <= 100:
        raise ValueError
    return round(n, 2)


def validar_matriz(matriz):
    """Devuelve (matriz limpia, errores)."""
    errores, limpia = [], {"pesos": {}}
    pesos = matriz.get("pesos") if isinstance(matriz.get("pesos"), dict) else {}
    for eje, componentes in COMPONENTES.items():
        recibidos = pesos.get(eje) if isinstance(pesos.get(eje), dict) else {}
        limpios = {}
        for clave in componentes:
            try:
                limpios[clave] = _numero(recibidos.get(clave))
            except (TypeError, ValueError):
                errores.append({"campo": f"matriz.pesos.{eje}.{clave}", "mensaje": "El peso debe estar entre 0 y 100."})
        if len(limpios) == len(componentes) and abs(sum(limpios.values()) - 100) > 0.01:
            errores.append({"campo": f"matriz.pesos.{eje}", "mensaje": f"Los pesos de {eje} deben sumar 100 (suman {sum(limpios.values()):g})."})
        limpia["pesos"][eje] = limpios
        campo = f"corte_{eje}"
        try:
            limpia[campo] = _numero(matriz.get(campo))
            if not 0 < limpia[campo] < 100:
                raise ValueError
        except (TypeError, ValueError):
            errores.append({"campo": f"matriz.{campo}", "mensaje": "El corte debe ser mayor que 0 y menor que 100."})
    return limpia, errores


def reglas_de(cuadrante, matriz):
    op_o, op_f = CUADRANTES[cuadrante]
    return [{"variable": INDICE["oportunidad"], "operador": op_o, "umbral": matriz["corte_oportunidad"]},
            {"variable": INDICE["fortaleza"], "operador": op_f, "umbral": matriz["corte_fortaleza"]}]


def armar_categorias(categorias, matriz):
    """Las reglas salen de los cortes, nunca de lo que envíe el cliente. Exige los cuatro cuadrantes, una vez cada uno."""
    recibidos = [c.get("cuadrante") for c in categorias]
    if sorted(map(str, recibidos)) != sorted(CUADRANTES):
        return None, [{"campo": "categorias", "mensaje": "La matriz necesita sus cuatro cuadrantes, una vez cada uno."}]
    return [{**c, "reglas": reglas_de(c["cuadrante"], matriz)} for c in categorias], []


def puntos_atencion(dias):
    """0 días → 100 puntos; DIAS_SIN_ATENCION o más, o nunca visitada (None) → 0."""
    return 0.0 if dias is None else 100 * (1 - min(dias, DIAS_SIN_ATENCION) / DIAS_SIN_ATENCION)


def calcular_indices(crudos, matriz, con_visitas):
    """crudos: {zona: {componente: valor | None}}. Devuelve {zona: {eje: {valor, corte, cobertura, componentes}}}.

    Sin registro de visitas habilitado, sus componentes no aplican: no cuentan como datos faltantes.
    """
    puntos = {}
    for eje in COMPONENTES.values():
        for clave in eje:
            valores = {z: None if c[clave] is None else float(c[clave]) for z, c in crudos.items()}
            if clave == "atencion":
                puntos[clave] = {z: puntos_atencion(v) for z, v in valores.items()}
            else:
                puntos[clave] = {z: None if v is None else 100 * (1 - v if clave == "morosidad" else v) for z, v in normalizar(valores).items()}
    out = {}
    for z, c in crudos.items():
        out[z] = {}
        for eje, etiquetas in COMPONENTES.items():
            detalle, suma, con_datos, aplicables = [], 0.0, 0.0, 0.0
            for clave, etiqueta in etiquetas.items():
                peso, aplica = matriz["pesos"][eje][clave], con_visitas or clave not in DE_VISITAS
                p = puntos[clave][z] if aplica else None
                if aplica:
                    aplicables += peso
                if p is not None:
                    con_datos += peso
                    suma += peso * p
                detalle.append({"clave": clave, "etiqueta": etiqueta, "peso": peso, "aplica": aplica, "valor": None if c[clave] is None else str(c[clave]),
                                "puntos": None if p is None else round(p, 2)})
            cobertura = round(100 * con_datos / aplicables, 2) if aplicables else 0.0
            valor = round(suma / con_datos, 2) if con_datos and cobertura >= COBERTURA_MINIMA else None
            out[z][eje] = {"valor": valor, "corte": matriz[f"corte_{eje}"], "cobertura": cobertura, "componentes": detalle}
    return out
