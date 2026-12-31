import { Check } from 'lucide-react'
import { useState } from 'react'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { Cintas } from '../layout/Cintas'
import { GlassCard } from './Glass'

// Los valores de cada opción están en `styles/fondos.css` (data-fondo) y `styles/glass.css` (data-vidrio)
const GRUPOS = [
  {
    clave: 'fondo',
    titulo: 'Fondo',
    detalle: 'Los textos, íconos y gráficos cambian de color con él.',
    opciones: [
      { valor: 'oscuro', nombre: 'Oscuro', detalle: 'Azul noche con luces' },
      { valor: 'equilibrado', nombre: 'Equilibrado', detalle: 'Azul de la cooperativa' },
      { valor: 'claro', nombre: 'Claro', detalle: 'Celeste, turquesa y sol' },
    ],
  },
  {
    clave: 'vidrio',
    titulo: 'Vidrio',
    detalle: 'Se aplica a tarjetas, barras, menús y ventanas.',
    opciones: [
      { valor: 'transparente', nombre: 'Muy transparente', detalle: 'Deja ver más el fondo' },
      { valor: 'equilibrado', nombre: 'Equilibrado', detalle: 'El recomendado' },
      { valor: 'blanco', nombre: 'Más blanco', detalle: 'Cristal esmerilado' },
    ],
  },
]

/** Muestra en vivo: la misma pintura y el mismo material de la aplicación, en pequeño. */
function Muestra({ fondo, vidrio }) {
  return (
    <span data-fondo={fondo} data-vidrio={vidrio} className="pintura-fondo relative isolate grid h-32 place-items-center overflow-hidden rounded-[18px]" aria-hidden>
      <Cintas />
      <GlassCard as="span" pieza={false} specular={false} className="flex h-20 w-4/5 flex-col justify-center gap-1 px-4">
        <span className="text-xs text-muted">Cartera vigente</span>
        <span className="tnum text-xl font-bold text-ink">$6.012.500</span>
      </GlassCard>
    </span>
  )
}

/** Fondo y vidrio de toda la interfaz, combinables. La elección se ve al instante y se guarda en la cuenta. */
export function SelectorApariencia() {
  const { apariencia, guardarApariencia } = useAuth()
  const toast = useToast()
  const [guardando, setGuardando] = useState(false)
  const elegir = async (cambio) => {
    if (guardando) return
    setGuardando(true)
    try {
      await guardarApariencia(cambio)
    } catch (e) {
      toast.error(`No se guardó la apariencia. ${e.message}`)
    } finally {
      setGuardando(false)
    }
  }
  return (
    <div aria-busy={guardando}>
      <h2 className="text-lg font-bold">Apariencia</h2>
      <p className="mt-1 text-sm text-muted">Combine un fondo con un vidrio. Se guarda en su cuenta y lo acompaña en cualquier equipo.</p>
      {GRUPOS.map(({ clave, titulo, detalle: ayuda, opciones }) => (
        <fieldset key={clave} className="mt-5">
          <legend className="font-semibold">{titulo}</legend>
          <p className="text-sm text-muted">{ayuda}</p>
          <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
            {opciones.map(({ valor, nombre, detalle }) => {
              const activo = apariencia[clave] === valor
              return (
                <label key={valor} className={`press glass-inset block cursor-pointer rounded-card p-2 has-focus-visible:outline-3 has-focus-visible:outline-acento ${activo ? 'ring-2 ring-activo' : 'hover:bg-velo-2'}`}>
                  <input type="radio" name={clave} value={valor} checked={activo} onChange={() => elegir({ [clave]: valor })} className="sr-only" />
                  <Muestra {...apariencia} {...{ [clave]: valor }} />
                  <span className="flex items-center gap-2 px-2 pt-3 pb-1.5">
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-semibold text-ink">{nombre}</span>
                      <span className="block text-xs text-muted">{detalle}</span>
                    </span>
                    <span className={`grid size-6 shrink-0 place-items-center rounded-full ${activo ? 'bg-activo text-acento' : 'ring-1 ring-linea'}`} aria-hidden>
                      {activo && <Check className="size-4" />}
                    </span>
                  </span>
                </label>
              )
            })}
          </div>
        </fieldset>
      ))}
    </div>
  )
}
