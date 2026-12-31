"""Criterios de clasificación (CU-11) y consulta de clasificación y prioridad de zonas (CU-12)."""

import datetime
from decimal import Decimal

from core.exceptions import DomainError, NoEncontrado
from core.repositories.base import EventoAuditoria
from core.utils.numeros import redondear
from core.utils.periodos import fin_de_periodo
from modules.cartera.services.mercado import mercado
from modules.clasificacion.services.matriz import INDICE, armar_categorias, calcular_indices, validar_matriz
from modules.clasificacion.services.reglas import INDICES, evaluar, validar_version

DIAS_CONVERSION = 90  # la conversión de una zona usa las visitas de los últimos 90 días


def _orden(item):
    """Atención requerida: prioridad de categoría; dentro de ella, mayor oportunidad (con matriz) y luego mayor morosidad y menor penetración."""
    oportunidad = (item.get("indices") or {}).get("oportunidad")
    ind = item.get("indicadores") or {}
    mora = float(ind["tasa_morosidad"]) if ind.get("tasa_morosidad") is not None else -1
    pen = float(ind["penetracion_pct"]) if ind.get("penetracion_pct") is not None else 1e9
    return (item["nivel_prioridad"] if item["nivel_prioridad"] is not None else 10**6,
            -oportunidad if oportunidad is not None else 0, -mora, pen, item["zona"]["nombre"])


def _indices(explicacion):
    m = explicacion.get("matriz")
    return {eje: m[eje]["valor"] for eje in INDICE} if m else None


class ServicioClasificacion:
    """`campo` es un puerto de lectura (posibles socios, últimas visitas y conversión): el módulo no depende de `campo`."""

    def __init__(self, repo, indicadores_repo, territorio, auditoria, uow, reloj, campo, parametros):
        self.campo = campo
        self.parametros = parametros
        self.repo = repo
        self.indicadores = indicadores_repo
        self.territorio = territorio
        self.auditoria = auditoria
        self.uow = uow
        self.reloj = reloj

    def _auditar(self, actor, accion, detalle, version, nuevo=None, anterior=None):
        self.auditoria.registrar(EventoAuditoria(
            categoria="criterios", accion=accion, entidad_afectada=f"VersionCriterio#{version['id']}", detalle=detalle,
            usuario_id=actor.id, username=actor.username, valor_anterior=anterior, valor_nuevo=nuevo,
        ))

    def versiones(self):
        return self.repo.versiones()

    def vigente(self):
        return self.repo.vigente()

    @staticmethod
    def _preparar(categorias, matriz):
        """(categorías con sus reglas, matriz limpia, errores, advertencias)."""
        cats = [dict(c, reglas=[dict(r) for r in c.get("reglas", [])]) for c in categorias]
        if matriz is None:
            return cats, None, *validar_version(cats)
        matriz, errores = validar_matriz(matriz)
        if errores:
            return cats, matriz, errores, []
        armadas, errores = armar_categorias(cats, matriz)
        if errores:
            return cats, matriz, errores, []
        return armadas, matriz, *validar_version(armadas, INDICES)

    def validar(self, categorias, matriz=None):
        _, _, errores, advertencias = self._preparar(categorias, matriz)
        return {"valida": not errores, "errores": errores, "advertencias": advertencias}

    def crear_version(self, nota, categorias, actor, matriz=None):
        """RF-011.01/02: se guarda como pendiente de aprobación solo si pasa la validación de consistencia."""
        cats, matriz, errores, advertencias = self._preparar(categorias, matriz)
        if errores:
            raise DomainError("CRITERIOS_INCONSISTENTES", "La versión tiene errores que deben corregirse antes de guardarla.", errores)
        with self.uow.atomic():
            v = self.repo.crear_version(nota or "", cats, actor.id, matriz)
            self._auditar(actor, "criterios_definidos", f"Versión {v['version']} de criterios definida (pendiente de aprobación)", v,
                          {"categorias": v["categorias"], "nota": v["nota"], "matriz": v["matriz"]})
        return {**v, "advertencias": advertencias}

    def aprobar(self, version_id, actor):
        """RF-011.03/04/05: única versión vigente, recálculo de la clasificación y conservación de las anteriores."""
        with self.uow.atomic():
            v = self.repo.version(version_id, bloquear=True)
            if not v:
                raise NoEncontrado()
            if v["estado"] != "pendiente":
                raise DomainError("ESTADO_INVALIDO", "Solo se pueden aprobar versiones pendientes.")
            anterior = self.repo.vigente()
            if anterior:
                self.repo.cambiar_estado(anterior["id"], "anterior")
            self.repo.cambiar_estado(version_id, "vigente", aprobado_por_id=actor.id, aprobado_en=self.reloj())
            periodos = self.indicadores.periodos()
            self._recalcular(self.repo.version(version_id), periodos)
            self._auditar(actor, "criterios_aprobados", f"Versión {v['version']} aprobada y vigente; clasificación recalculada en {len(periodos)} períodos",
                          v, {"estado": "vigente"}, {"vigente_anterior": anterior["version"] if anterior else None})
        return self.repo.version(version_id)

    def rechazar(self, version_id, motivo, actor):
        if not (motivo or "").strip():
            raise DomainError("VALIDACION", "Indique el motivo del rechazo.", [{"campo": "motivo", "mensaje": "Obligatorio."}])
        with self.uow.atomic():
            v = self.repo.version(version_id, bloquear=True)
            if not v:
                raise NoEncontrado()
            if v["estado"] != "pendiente":
                raise DomainError("ESTADO_INVALIDO", "Solo se pueden rechazar versiones pendientes.")
            self.repo.cambiar_estado(version_id, "rechazada", motivo_rechazo=motivo.strip()[:300])
            self._auditar(actor, "criterios_rechazados", f"Versión {v['version']} rechazada", v, {"motivo": motivo.strip()[:300]})
        return self.repo.version(version_id)

    def recalcular_periodos(self, periodos):
        with self.uow.atomic():
            v = self.repo.vigente()
            if not v:
                return
            v = self.repo.version(v["id"], bloquear=True)  # dos recálculos simultáneos se hacen uno tras otro
            todos = self.indicadores.periodos()
            if v["matriz"] and len(todos) > 1 and todos[-1] in periodos:
                periodos = {*periodos, todos[-2]}  # dejó de ser el último: su referencia pasa a ser el fin del mes
            self._recalcular(v, sorted(periodos))

    def recalcular_ultimo(self):
        """Pone al día la matriz del último período (cambia con las visitas y con el paso de los días)."""
        v = self.repo.vigente()
        periodos = self.indicadores.periodos()
        if v and v["matriz"] and periodos:
            self.recalcular_periodos([periodos[-1]])
            return periodos[-1]
        return None

    def _referencia(self, periodo):
        """Fecha a la que se miden las visitas: hoy en el último período con datos; fin de mes en los anteriores."""
        periodos = self.indicadores.periodos()
        hoy = self.reloj().date()
        return hoy if periodos and periodo >= periodos[-1] else min(hoy, fin_de_periodo(periodo))

    def _matriz(self, matriz, periodo, filas):
        zonas = self.territorio.jerarquia().por_id
        filas = [f for f in filas if f["zona_id"] in zonas]
        ids = [f["zona_id"] for f in filas]
        prospectos = self.campo.contar_prospectos(ids)
        con_visitas = self.parametros.valor("habilitar_registro_visitas")
        ref = self._referencia(periodo)
        ultimas = self.campo.ultimas_visitas(ids, ref) if con_visitas else {}
        conversion = self.campo.conversion_por_zona(ids, ref - datetime.timedelta(days=DIAS_CONVERSION - 1), ref) if con_visitas else {}
        crudos = {}
        for f in filas:
            z = f["zona_id"]
            m = mercado([f], zonas, prospectos)
            crudos[z] = {
                "densidad": None if m["hogares"] is None or m["negocios"] is None else m["hogares"] + m["negocios"],
                "brecha": m["brecha_penetracion_pct"], "potencial": m["potencial_colocacion"], "morosidad": f["tasa_morosidad"],
                "cuota": m["cuota_mercado_pct"], "vinculacion": redondear(Decimal(f["total_creditos"]) / f["total_socios"]) if f["total_socios"] else None,
                "conversion": conversion.get(z), "atencion": max(0, (ref - ultimas[z]).days) if z in ultimas else None,
            }
        return {z: {**r, "referencia": ref.isoformat()} for z, r in calcular_indices(crudos, matriz, con_visitas).items()}

    def _recalcular(self, version, periodos):
        cats = version["categorias"]
        for periodo in periodos:
            filas = []
            leidas = self.indicadores.leer([periodo], None)
            indices = self._matriz(version["matriz"], periodo, leidas) if version["matriz"] else {}
            for ind in leidas:
                m = indices.get(ind["zona_id"])
                cat, explicacion = evaluar({**ind, **{INDICE[e]: m[e]["valor"] for e in INDICE}} if m else ind, cats)
                if m:
                    explicacion["matriz"] = m
                explicacion["indicadores"] = {k: (None if ind[k] is None else str(ind[k])) for k in
                                              ("total_socios", "total_creditos", "monto_cartera", "creditos_atrasados", "saldo_vencido", "tasa_morosidad", "penetracion_pct")}
                filas.append({"zona_id": ind["zona_id"], "categoria_id": cat["id"] if cat else None,
                              "nivel_prioridad": cat["prioridad"] if cat else None, "motivo_explicacion": explicacion})
            self.repo.reemplazar_prioridades(version["id"], periodo, filas)

    def clasificacion(self, periodo, ambito, categoria_id=None, tipo_zona=None):
        """RF-012.01/03/04/05 — zonas del ámbito con su categoría, ordenadas por atención requerida."""
        v = self.repo.vigente()
        if not v:
            return {"version": None, "mensaje": "No existe una versión de criterios aprobada: no es posible clasificar las zonas.", "items": []}
        jer = self.territorio.jerarquia()
        hojas = self.territorio.hojas_en_ambito(ambito, jer)
        cats = {c["id"]: c for c in v["categorias"]}
        items = []
        for p in self.repo.prioridades(v["id"], periodo, hojas):
            if categoria_id is not None and p["categoria_id"] != categoria_id:
                continue
            z = jer.por_id.get(p["zona_id"])
            if not z:
                continue
            cat = cats.get(p["categoria_id"])
            items.append({
                "zona": {"id": z["id"], "codigo": z["codigo"], "nombre": z["nombre"], "tipo_zona": z["tipo_zona"],
                         "ruta": " › ".join(x["nombre"] for x in jer.ruta(z["id"])[1:-1])},
                "categoria": {"id": cat["id"], "nombre": cat["nombre"], "color_hex": cat["color_hex"], "prioridad": cat["prioridad"],
                              "frecuencia_visita_dias": cat["frecuencia_visita_dias"]} if cat else None,
                "nivel_prioridad": p["nivel_prioridad"],
                "indicadores": p["motivo_explicacion"].get("indicadores"), "indices": _indices(p["motivo_explicacion"]),
            })
        items.sort(key=_orden)
        for i, it in enumerate(items, 1):
            it["orden_atencion"] = i
        sin_clasificar = sum(1 for i in items if i["categoria"] is None)
        return {"version": {"id": v["id"], "version": v["version"], "aprobado_en": v["aprobado_en"], "aprobado_por": v["aprobado_por"]},
                "categorias": v["categorias"], "matriz": v["matriz"], "periodo": periodo, "items": items, "sin_clasificar": sin_clasificar}

    def explicacion(self, zona_id, periodo, ambito):
        """RF-012.02 / RF-015.03 — indicadores y reglas que explican la categoría de la zona."""
        v = self.repo.vigente()
        if not v:
            raise DomainError("SIN_CRITERIOS_VIGENTES", "No existe una versión de criterios aprobada.", status=409)
        if zona_id not in self.territorio.hojas_en_ambito(ambito):
            raise NoEncontrado()
        filas = self.repo.prioridades(v["id"], periodo, [zona_id])
        if not filas:
            return {"zona_id": zona_id, "periodo": periodo, "sin_datos": True, "mensaje": "Sin datos para el período seleccionado."}
        p = filas[0]
        cat = next((c for c in v["categorias"] if c["id"] == p["categoria_id"]), None)
        return {"zona_id": zona_id, "periodo": periodo, "sin_datos": False, "version": v["version"], "categoria": cat,
                "explicacion": p["motivo_explicacion"], "calculado_en": p["calculado_en"]}

    def categorias_de(self, periodo, zona_ids):
        """Mapa zona → categoría vigente (para mapas, rutas y reportes)."""
        v = self.repo.vigente()
        if not v:
            return {}
        cats = {c["id"]: c for c in v["categorias"]}
        out = {}
        for p in self.repo.prioridades(v["id"], periodo, zona_ids):
            cat = cats.get(p["categoria_id"])
            out[p["zona_id"]] = {**cat, "indices": _indices(p["motivo_explicacion"])} if cat else None
        return out

    def matriz_de(self, periodo, zona_id):
        """Índices y componentes de una zona, o None si la versión vigente no usa la matriz."""
        v = self.repo.vigente()
        filas = self.repo.prioridades(v["id"], periodo, [zona_id]) if v and v["matriz"] else []
        return filas[0]["motivo_explicacion"].get("matriz") if filas else None

    def categorias_vigentes(self):
        v = self.repo.vigente()
        return [{"nombre": c["nombre"], "color_hex": c["color_hex"]} for c in v["categorias"]] if v else []
