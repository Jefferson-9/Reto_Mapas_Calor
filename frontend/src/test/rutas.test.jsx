import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { destinosVisibles } from '../app/navegacion'
import { ParadasRuta, RevisionRuta } from '../components/campo/Ruta'
import { capaRuta } from '../features/campo/api'

const detalles = [
  { orden: 1, zona_id: 7, zona: 'Centro', zona_codigo: 'LOJ-1', centroide: [-79.2, -4], geometria: { type: 'Polygon', coordinates: [] } },
  { orden: 2, zona_id: 8, zona: 'Sur', zona_codigo: 'LOJ-2', centroide: [-79.3, -4.1], geometria: null },
]
const porZona = new Map([[7, { categoria: { nombre: 'Alta', color_hex: '#123456' } }]])

describe('aprobación de rutas', () => {
  it('el menú separa al jefe que aprueba del oficial que crea', () => {
    const visibles = (permiso) => destinosVisibles((...p) => p.includes(permiso)).flatMap((g) => g.items.map((i) => i.to))
    expect(visibles('rutas.aprobar')).toEqual(['/aprobar-rutas'])
    expect(visibles('rutas.gestionar')).toEqual(['/rutas'])
  })
  it('una ruta devuelta muestra el motivo y quién la revisó; sin revisión no muestra nada', () => {
    const { container, rerender } = render(<RevisionRuta ruta={{ estado: 'pendiente', revisada_por: null }} />)
    expect(container).toBeEmptyDOMElement()
    rerender(<RevisionRuta ruta={{ estado: 'devuelta', revisada_por: 'Ana P.', revisada_en: '2026-11-10T10:00:00Z', motivo_devolucion: 'Falta el barrio Sur' }} />)
    expect(screen.getByText('Falta el barrio Sur')).toBeInTheDocument()
    expect(screen.getByText(/Devuelta por Ana P\./)).toBeInTheDocument()
  })
  it('solo marca «Ya no asignada» cuando se conocen las zonas del oficial', () => {
    const { rerender } = render(<ParadasRuta detalles={detalles} porZona={null} />)
    expect(screen.queryByText('Ya no asignada')).toBeNull()
    rerender(<ParadasRuta detalles={detalles} porZona={porZona} />)
    expect(screen.getAllByText('Ya no asignada')).toHaveLength(1)
  })
  it('la capa del mapa une las paradas y colorea solo las zonas con geometría', () => {
    const c = capaRuta({ detalles }, porZona)
    expect(c.zonas.features.map((f) => f.properties.categoria_color)).toEqual(['#123456'])
    expect(c.ruta.features.map((f) => f.geometry.type)).toEqual(['LineString', 'Point', 'Point'])
  })
})
