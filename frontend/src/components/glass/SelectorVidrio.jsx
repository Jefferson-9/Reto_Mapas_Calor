import { Check } from 'lucide-react'
import { useState } from 'react'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { GlassCard } from './Glass'

// Los valores de cada nivel están en `styles/glass.css` (atributo data-vidrio)
const NIVELES = [
  { valor: 'transparente', nombre: 'Muy transparente', detalle: 'Deja ver más el fondo' },
  { valor: 'equilibrado', nombre: 'Equilibrado', detalle: 'El recomendado' },
  { valor: 'blanco', nombre: 'Más blanco', detalle: 'Cristal esmerilado' },
]

/** Nivel de vidrio de toda la interfaz. Cada muestra usa el mismo material que la aplicación; la elección se guarda en la cuenta. */
export function SelectorVidrio() {
  const { usuario, guardarVidrio } = useAuth()
  const toast = useToast()
  const [guardando, setGuardando] = useState(false)
  const elegir = async (valor) => {
    if (guardando) return
    setGuardando(true)
    try {
      await guardarVidrio(valor)
    } catch (e) {
      toast.error(`No se guardó el estilo del vidrio. ${e.message}`)
    } finally {
      setGuardando(false)
    }
  }
  return (
    <fieldset aria-busy={guardando}>
      <legend className="text-lg font-bold">Estilo del vidrio</legend>
      <p className="mt-1 text-sm text-muted">Se aplica a tarjetas, barras, menús y ventanas. Se guarda en su cuenta y lo acompaña en cualquier equipo.</p>
      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
        {NIVELES.map(({ valor, nombre, detalle }) => {
          const activo = (usuario.vidrio || 'equilibrado') === valor
          return (
            <label key={valor} className={`press glass-inset block cursor-pointer rounded-card p-2 has-focus-visible:outline-3 has-focus-visible:outline-acento ${activo ? 'ring-2 ring-white' : 'hover:bg-velo-2'}`}>
              <input type="radio" name="vidrio" value={valor} checked={activo} onChange={() => elegir(valor)} className="sr-only" />
              <span data-vidrio={valor} className="muestra-vidrio relative grid h-32 place-items-center overflow-hidden rounded-[18px]" aria-hidden>
                <GlassCard as="span" pieza={false} specular={false} className="flex h-20 w-4/5 flex-col justify-center gap-1 px-4">
                  <span className="text-xs text-ink-2">Cartera vigente</span>
                  <span className="tnum text-xl font-bold">$6.012.500</span>
                </GlassCard>
              </span>
              <span className="flex items-center gap-2 px-2 pt-3 pb-1.5">
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-semibold text-ink">{nombre}</span>
                  <span className="block text-xs text-muted">{detalle}</span>
                </span>
                <span className={`grid size-6 shrink-0 place-items-center rounded-full ${activo ? 'bg-white text-acento' : 'ring-1 ring-linea'}`} aria-hidden>
                  {activo && <Check className="size-4" />}
                </span>
              </span>
            </label>
          )
        })}
      </div>
    </fieldset>
  )
}
