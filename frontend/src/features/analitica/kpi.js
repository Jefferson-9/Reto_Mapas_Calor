import { z } from 'zod'
import { fmtDecimal, fmtPct, periodoLargo } from '../../utils/format'

export const fmtPuntos = (v) => (v === null || v === undefined ? fmtDecimal(v) : `${fmtDecimal(v)} pts`)
export const fmtKpi = (k) => (k.unidad === 'pct' ? fmtPct : fmtPuntos)

const ESTADOS = { cumple: ['verde', 'Cumple'], no_cumple: ['rojo', 'No cumple'], en_curso: ['azul', 'En curso'] }

/** Etiqueta del KPI: estado frente a la meta u origen del dato. Lo calculado con datos de demostración siempre lo dice. */
export function chipKpi(k) {
  if (k.valor === null) return { tono: 'neutro', texto: 'Pendiente' }
  const [tono, texto] = ESTADOS[k.estado] || ['neutro', k.origen === 'registrado' ? 'Registrado' : 'Calculado']
  return k.demo ? { tono: 'ambar', texto: k.estado ? `${texto} · DEMO` : 'DEMO' } : { tono, texto }
}

/** Los motivos llegan con el período en formato AAAA-MM. */
export const motivoLegible = (t) => (t || '').replace(/\d{4}-\d{2}/g, periodoLargo)

const limpiar = (v) => String(v ?? '').trim().replace(',', '.')

/** Campos vacíos = sin valor o sin meta. */
export function esquemaKpi(k) {
  const numero = z
    .string()
    .transform(limpiar)
    .refine((v) => v === '' || (/^-?\d+(\.\d+)?$/.test(v) && Number(v) >= k.minimo && Number(v) <= k.maximo), `Use un número entre ${k.minimo} y ${k.maximo}.`)
  return z.object({ valor: numero, nota: z.string().max(300, 'Máximo 300 caracteres.'), metas: z.array(numero) })
}

export const inicialesKpi = (k) => ({ valor: k.registro?.valor ?? '', nota: k.registro?.nota ?? '', metas: k.metas.map((m) => m.valor ?? '') })

export const cuerpoKpi = (k, periodo, v) => ({
  periodo,
  valor: v.valor || null,
  nota: v.nota,
  metas: k.metas.map((m, i) => ({ anio: m.anio, trimestre: m.trimestre, valor: v.metas[i] || null })),
})
