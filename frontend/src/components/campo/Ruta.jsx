import { MessageSquareWarning } from 'lucide-react'
import { ESTADOS_RUTA } from '../../features/campo/api'
import { fmtFecha } from '../../utils/format'
import { Chip } from '../glass/Glass'
import { CategoriaChip } from './Campos'

/** Estado de aprobación de la ruta (las que siguen en la cola sin conexión aún no tienen uno). */
export function EstadoRuta({ estado, className }) {
  const e = ESTADOS_RUTA[estado]
  return e ? (
    <Chip tono={e.tono} className={className}>
      {e.texto}
    </Chip>
  ) : null
}

/** Quién revisó la ruta y, si la devolvió, qué debe corregirse. */
export function RevisionRuta({ ruta }) {
  if (!ruta.revisada_por) return null
  const quien = `${ruta.revisada_por} · ${fmtFecha(ruta.revisada_en)}`
  if (ruta.estado !== 'devuelta') return <p className="text-xs text-muted">Aprobada por {quien}</p>
  return (
    <div className="flex items-start gap-2 rounded-card bg-[#fbe9e5] px-4 py-3 text-sm text-danger-ink">
      <MessageSquareWarning className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div className="min-w-0">
        <p className="font-semibold break-words">{ruta.motivo_devolucion}</p>
        <p className="mt-0.5 text-xs">Devuelta por {quien}</p>
      </div>
    </div>
  )
}

/** Paradas numeradas. `porZona` trae la prioridad vigente de las zonas del oficial; si falta, no se afirma nada sobre la asignación. */
export function ParadasRuta({ detalles, porZona, accion }) {
  return (
    <ol className="flex flex-col gap-2" aria-label="Paradas de la ruta en orden">
      {detalles.map((d) => (
        <li key={d.zona_id} className="glass-inset flex items-center gap-3 rounded-card p-3">
          <span className="grid size-8 shrink-0 place-items-center rounded-full bg-sun-300 text-sm font-bold text-brand-900">
            <span className="sr-only">Parada </span>
            {d.orden}
          </span>
          <span className="min-w-0 flex-1">
            <span className="block truncate font-semibold text-ink">{d.zona}</span>
            <span className="mt-0.5 flex flex-wrap items-center gap-1.5 text-xs text-muted">
              {d.zona_codigo}
              {porZona && (porZona.get(d.zona_id) ? <CategoriaChip categoria={porZona.get(d.zona_id).categoria} /> : <Chip tono="ambar">Ya no asignada</Chip>)}
            </span>
          </span>
          {accion?.(d)}
        </li>
      ))}
    </ol>
  )
}
