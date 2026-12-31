import { describe, expect, it } from 'vitest'
import { aPayload, desdeVersion, esquemaCriterios, lugarError, sumaPesos, versionMatriz, versionVacia } from '../components/analisis/criteriosForm'
import { cuadranteDe } from '../features/clasificacion/matriz'

describe('matriz de cuadrantes en el editor de criterios', () => {
  it('la versión inicial es válida y se envía con números', () => {
    const v = versionMatriz()
    expect(esquemaCriterios.safeParse(v).success).toBe(true)
    const p = aPayload(v)
    expect(p.matriz.pesos.fortaleza.cuota).toBe(25)
    expect(p.categorias.map((c) => c.cuadrante)).toEqual(['alta_fuerte', 'alta_debil', 'baja_fuerte', 'baja_debil'])
  })
  it('los pesos aceptan coma decimal y deben sumar 100', () => {
    expect(sumaPesos({ a: '33,3', b: '33,3', c: '33,4' })).toBe(100)
    const v = versionMatriz()
    v.matriz.pesos.oportunidad.brecha = '30'
    v.matriz.corte_fortaleza = '100'
    const rutas = esquemaCriterios.safeParse(v).error.issues.map((i) => i.path.join('.'))
    expect(rutas).toEqual(expect.arrayContaining(['matriz.pesos.oportunidad', 'matriz.corte_fortaleza']))
    expect(lugarError('matriz.pesos.fortaleza')).toBe('Fortaleza')
  })
  it('usar una versión como plantilla conserva cuadrantes, pesos y cortes', () => {
    const r = (o, f) => [{ variable: 'indice_oportunidad', operador: o, umbral: 40 }, { variable: 'indice_fortaleza', operador: f, umbral: 60 }]
    const base = aPayload(versionMatriz())
    const v = { ...base, version: 3, matriz: { ...base.matriz, corte_oportunidad: 40 }, categorias: base.categorias.map((c, i) => ({ ...c, reglas: r(i < 2 ? '>=' : '<', i % 2 ? '<' : '>=') })) }
    expect(v.categorias.map(cuadranteDe)).toEqual(base.categorias.map((c) => c.cuadrante))
    expect(aPayload(desdeVersion(v)).matriz.corte_oportunidad).toBe(40)
  })
  it('una versión por reglas sigue exigiendo al menos una regla', () => {
    const v = versionVacia()
    v.categorias[0] = { ...v.categorias[0], nombre: 'X', reglas: [] }
    expect(esquemaCriterios.safeParse(v).error.issues[0].path).toEqual(['categorias', 0, 'reglas'])
  })
})
