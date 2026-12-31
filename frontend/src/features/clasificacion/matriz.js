// Matriz oportunidad / fortaleza (backend: modules/clasificacion/services/matriz.py)
import { fmtDecimal, fmtEntero, fmtPct, fmtUSDEntero } from '../../utils/format'

export const EJES = [
  {
    valor: 'oportunidad',
    etiqueta: 'Oportunidad',
    componentes: [
      { clave: 'densidad', etiqueta: 'Familias y negocios' },
      { clave: 'brecha', etiqueta: 'Brecha de penetración' },
      { clave: 'potencial', etiqueta: 'Potencial de colocación' },
      { clave: 'morosidad', etiqueta: 'Morosidad (menos es mejor)' },
    ],
  },
  {
    valor: 'fortaleza',
    etiqueta: 'Fortaleza',
    componentes: [
      { clave: 'cuota', etiqueta: 'Cuota de mercado' },
      { clave: 'vinculacion', etiqueta: 'Vinculación (créditos por socio)' },
      { clave: 'conversion', etiqueta: 'Conversión en visitas' },
      { clave: 'atencion', etiqueta: 'Días desde la última visita' },
    ],
  },
]

export const CUADRANTES = [
  { valor: 'alta_fuerte', etiqueta: 'Alta oportunidad / Fuerte', color: '#2E9E6B', frecuencia: 7, descripcion: 'Zona con mercado y buena presencia: sostener visitas semanales o quincenales.' },
  { valor: 'alta_debil', etiqueta: 'Alta oportunidad / Débil', color: '#E8920C', frecuencia: 15, descripcion: 'Hay mercado y poca presencia: prospectar y vincular nuevos socios.' },
  { valor: 'baja_fuerte', etiqueta: 'Baja oportunidad / Fuerte', color: '#1F70C4', frecuencia: 30, descripcion: 'Presencia consolidada con poco mercado nuevo: retener a los socios.' },
  { valor: 'baja_debil', etiqueta: 'Baja oportunidad / Débil', color: '#4B5563', frecuencia: 60, descripcion: 'Poco mercado y poca presencia: ahorrar tiempo y combustible en visitas.' },
]
export const etiquetaCuadrante = (q) => CUADRANTES.find((c) => c.valor === q)?.etiqueta || ''

/** Cuadrante de una categoría guardada: se lee de sus dos reglas, generadas a partir de los cortes. */
export const cuadranteDe = (categoria) => {
  const alto = (variable) => categoria.reglas?.find((r) => r.variable === variable)?.operador === '>='
  return `${alto('indice_oportunidad') ? 'alta' : 'baja'}_${alto('indice_fortaleza') ? 'fuerte' : 'debil'}`
}

const VALORES = {
  densidad: fmtEntero,
  brecha: fmtPct,
  potencial: fmtUSDEntero,
  morosidad: fmtPct,
  cuota: fmtPct,
  vinculacion: fmtDecimal,
  conversion: fmtPct,
  atencion: (v) => (v == null ? 'Nunca visitada' : `${v} ${Number(v) === 1 ? 'día' : 'días'}`),
}
export const fmtComponente = (c) => (c.aplica ? VALORES[c.clave](c.valor) : 'No aplica: visitas apagadas')

export const fmtIndice = (v) => (v == null ? 'Sin datos' : Number(v).toLocaleString('es-EC', { maximumFractionDigits: 1 }))
