import { EJES, fmtComponente, fmtIndice } from '../../features/clasificacion/matriz'

/** Por qué la zona cae en su cuadrante: índice de cada eje frente a su corte y puntos de cada componente. */
export function ExplicacionMatriz({ matriz }) {
  if (!matriz) return null
  return (
    <div className="flex flex-col gap-2">
      {EJES.map(({ valor: eje, etiqueta }) => {
        const d = matriz[eje]
        const alto = d.valor != null && d.valor >= d.corte
        const nivel = eje === 'oportunidad' ? (alto ? 'Alta' : 'Baja') : alto ? 'Fuerte' : 'Débil'
        return (
          <section key={eje} aria-label={`Índice de ${etiqueta.toLowerCase()}`} className="rounded-card bg-white/60 p-3">
            <div className="flex items-baseline justify-between gap-2">
              <h4 className="text-sm font-bold text-ink">
                {etiqueta}: {d.valor == null ? 'sin datos' : nivel.toLowerCase()}
              </h4>
              <p className="tnum text-xs text-muted">
                <span className="text-base font-bold text-ink">{fmtIndice(d.valor)}</span> de 100 · corte {fmtIndice(d.corte)}
              </p>
            </div>
            <ul className="mt-2 flex flex-col gap-2">
              {d.componentes.map((c) => (
                <li key={c.clave} className="text-xs">
                  <div className="flex items-baseline justify-between gap-2">
                    <span className="min-w-0 text-ink-2">
                      {c.etiqueta} <span className="text-muted">· peso {fmtIndice(c.peso)}</span>
                    </span>
                    <span className="tnum shrink-0 font-semibold text-ink">{fmtComponente(c)}</span>
                  </div>
                  <div className="mt-1 flex items-center gap-2">
                    <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-ink/10" aria-hidden>
                      {c.puntos != null && <div className="h-full rounded-full bg-brand-600" style={{ width: `${c.puntos}%` }} />}
                    </div>
                    <span className="tnum w-20 shrink-0 text-right text-muted">{c.puntos == null ? 'No cuenta' : `${fmtIndice(c.puntos)} puntos`}</span>
                  </div>
                </li>
              ))}
            </ul>
            {d.cobertura < 100 && (
              <p className="mt-2 text-xs text-warn-ink">
                {d.valor == null ? 'Faltan datos: se necesita al menos la mitad de los pesos.' : `Calculado con el ${fmtIndice(d.cobertura)} % de los pesos; el resto no tiene datos.`}
              </p>
            )}
          </section>
        )
      })}
      <p className="text-xs text-muted">Los puntos (0 a 100) comparan la zona con las demás del mismo período; los días sin visita llegan a 0 puntos a los 90 días.</p>
    </div>
  )
}
