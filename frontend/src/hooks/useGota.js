import { useReducedMotion } from 'motion/react'
import { useEffect, useLayoutEffect, useRef } from 'react'
import { crearGota } from '../utils/gota'

const VERTICAL = { vertical: true, reposo: [48, 48], alzada: [80, 90], aumento: 1.34 }
const HORIZONTAL = { vertical: false, reposo: [64, 56], alzada: [90, 82], aumento: 1.18 }

/** Conecta la gota de vidrio a una barra. `claves` identifica las secciones: si cambian, se vuelve a medir desde cero. */
export function useGota({ vertical, activo, claves, eventos }) {
  const barra = useRef(null)
  const lista = useRef(null)
  const gota = useRef(null)
  const fondo = useRef(null)
  const lente = useRef(null)
  const motor = useRef(null)
  const ultimos = useRef(eventos)
  const reducido = useReducedMotion()
  useLayoutEffect(() => {
    ultimos.current = eventos
  })
  useLayoutEffect(() => {
    const m = crearGota({ barra: barra.current, lista: lista.current, gota: gota.current, fondo: fondo.current, lente: lente.current, reducido, eventos: () => ultimos.current, ...(vertical ? VERTICAL : HORIZONTAL) })
    motor.current = m
    return () => m.destruir()
  }, [vertical, reducido, claves])
  useEffect(() => motor.current.fijar(activo), [activo, vertical, reducido, claves])
  return { barra, lista, gota, fondo, lente }
}
