import { useWatch } from 'react-hook-form'
import { EJES } from '../../features/clasificacion/matriz'
import { Campo } from './Partes'
import { sumaPesos } from './criteriosForm'
import { CLASE_CONTROL } from './formatos'

/** Pesos de cada componente y corte de cada eje. Los cuadrantes se forman solos a partir de los dos cortes. */
export function EditorMatriz({ control, register, error }) {
  const pesos = useWatch({ control, name: 'matriz.pesos' })
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      {EJES.map(({ valor: eje, etiqueta, componentes }) => {
        const suma = sumaPesos(pesos?.[eje])
        const err = error(`matriz.pesos.${eje}`)
        return (
          <fieldset key={eje} className="glass-inset flex min-w-0 flex-col gap-3 rounded-card p-4 md:p-5">
            <legend className="sr-only">{etiqueta}</legend>
            <div className="flex items-baseline justify-between gap-2">
              <h3 className="text-base font-bold text-ink">{etiqueta}</h3>
              <p className={`tnum text-sm font-semibold ${suma === 100 ? 'text-ok-ink' : 'text-danger-ink'}`} aria-live="polite">
                Pesos: {suma == null ? '—' : suma.toLocaleString('es-EC')} de 100
              </p>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {componentes.map((c) => (
                <Campo key={c.clave} etiqueta={c.etiqueta} error={error(`matriz.pesos.${eje}.${c.clave}`)}>
                  {(a11y) => <input {...a11y} {...register(`matriz.pesos.${eje}.${c.clave}`)} type="text" inputMode="decimal" autoComplete="off" className={CLASE_CONTROL} />}
                </Campo>
              ))}
            </div>
            {err && (
              <p role="alert" className="text-xs font-medium text-danger-ink">
                {err}
              </p>
            )}
            <Campo
              etiqueta={eje === 'oportunidad' ? 'Corte entre baja y alta' : 'Corte entre débil y fuerte'}
              error={error(`matriz.corte_${eje}`)}
              ayuda={`Desde este índice (de 0 a 100) la zona es ${eje === 'oportunidad' ? 'de alta oportunidad' : 'fuerte'}.`}
            >
              {(a11y) => <input {...a11y} {...register(`matriz.corte_${eje}`)} type="text" inputMode="decimal" autoComplete="off" className={CLASE_CONTROL} />}
            </Campo>
          </fieldset>
        )
      })}
    </div>
  )
}
