import { useCallback, useRef } from 'react'
import { instalarVidrio } from '../utils/vidrio'
import { instalarBrillo } from './useSpecularHover'

/** Ref callback de las piezas de vidrio: refracción en los bordes (donde el navegador la admite) y, si `brillo`, reflejo que sigue al puntero. */
export function useVidrio(brillo = false) {
  return useCallback(
    (el) => {
      if (!el) return undefined
      const quitar = [instalarVidrio(el), brillo && instalarBrillo(el)]
      return () => quitar.forEach((f) => f && f())
    },
    [brillo],
  )
}

/** Igual que `useVidrio`, para quien además necesita el elemento: devuelve [ref, refCallback]. */
export function useVidrioConRef() {
  const ref = useRef(null)
  const vidrio = useVidrio()
  const poner = useCallback(
    (el) => {
      ref.current = el
      return vidrio(el)
    },
    [vidrio],
  )
  return [ref, poner]
}
