import { describe, expect, it } from 'vitest'
import { chipKpi, cuerpoKpi, esquemaKpi, inicialesKpi, motivoLegible } from '../features/analitica/kpi'

const KPI = {
  unidad: 'pct', minimo: 0, maximo: 100, registro: { valor: '12.50', nota: 'Acta' },
  metas: [{ anio: 2027, trimestre: 4, valor: '35.00' }, { anio: 2028, trimestre: 0, valor: null }],
}

describe('KPI', () => {
  it('acepta coma decimal y deja en nulo lo vacío', () => {
    const v = esquemaKpi(KPI).parse({ ...inicialesKpi(KPI), valor: ' 9,5 ' })
    expect(cuerpoKpi(KPI, '2026-12', v)).toEqual({
      periodo: '2026-12', valor: '9.5', nota: 'Acta',
      metas: [{ anio: 2027, trimestre: 4, valor: '35.00' }, { anio: 2028, trimestre: 0, valor: null }],
    })
  })

  it('rechaza textos y valores fuera del rango', () => {
    for (const valor of ['abc', '101', '-1', '1e1']) expect(esquemaKpi(KPI).safeParse({ valor, nota: '', metas: ['', ''] }).success).toBe(false)
  })

  it('lo calculado con datos de demostración siempre lo indica', () => {
    expect(chipKpi({ valor: '1', demo: true, estado: 'cumple' }).texto).toBe('Cumple · DEMO')
    expect(chipKpi({ valor: '1', demo: true, estado: null }).texto).toBe('DEMO')
    expect(chipKpi({ valor: null }).texto).toBe('Pendiente')
    expect(motivoLegible('Falta la cartera de 2025-10.')).toBe('Falta la cartera de octubre de 2025.')
  })
})
