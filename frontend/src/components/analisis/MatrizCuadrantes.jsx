import { useReducedMotion } from 'motion/react'
import { CartesianGrid, ReferenceArea, ReferenceLine, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from 'recharts'
import { cuadranteDe, fmtIndice } from '../../features/clasificacion/matriz'
import { ChartLegend } from '../charts/ChartParts'

function Detalle({ active, payload }) {
  const p = active && payload?.[0]?.payload
  if (!p) return null
  return (
    <div className="glass-strong rounded-xl px-3 py-2 text-xs shadow-lg">
      <p className="font-semibold text-ink">{p.nombre}</p>
      <p className="text-muted">{p.categoria}</p>
      <p className="tnum mt-1 text-ink-2">Oportunidad {fmtIndice(p.oportunidad)}</p>
      <p className="tnum text-ink-2">Fortaleza {fmtIndice(p.fortaleza)}</p>
    </div>
  )
}

/** Zonas ubicadas por fortaleza (x) y oportunidad (y); las líneas son los cortes aprobados. */
export function MatrizCuadrantes({ items, matriz, categorias, seleccion, alZona }) {
  const reducido = useReducedMotion()
  const datos = items
    .filter((i) => i.indices?.oportunidad != null && i.indices?.fortaleza != null)
    .map((i) => ({ id: i.zona.id, nombre: i.zona.nombre, categoria: i.categoria?.nombre, color: i.categoria?.color_hex || '#9aa5b5', ...i.indices }))
  const { corte_oportunidad: co, corte_fortaleza: cf } = matriz
  const colores = Object.fromEntries(categorias.map((c) => [cuadranteDe(c), c.color_hex]))
  const punto = ({ cx, cy, payload }) => (
    <g onClick={() => alZona(payload.id)} className="cursor-pointer">
      <circle cx={cx} cy={cy} r={14} fill="transparent" />
      <circle cx={cx} cy={cy} r={payload.id === seleccion ? 10 : 6} fill={payload.color} stroke="#fff" strokeWidth={payload.id === seleccion ? 4 : 2} />
    </g>
  )
  const area = (q, x1, x2, y1, y2) => <ReferenceArea x1={x1} x2={x2} y1={y1} y2={y2} fill={colores[q]} fillOpacity={0.22} stroke="none" />
  const eje = { type: 'number', domain: [0, 100], ticks: [0, 25, 50, 75, 100], tick: { fontSize: 12, fill: 'var(--color-muted)' }, tickLine: false, axisLine: false }
  return (
    <div className="flex flex-col gap-3">
      <div className="h-[320px]" role="img" aria-label={`Matriz de ${datos.length} zonas por oportunidad y fortaleza; la lista muestra los mismos valores.`}>
        <ResponsiveContainer width="100%" height="100%">
          <ScatterChart margin={{ top: 8, right: 12, bottom: 18, left: 0 }}>
            {area('alta_fuerte', cf, 100, co, 100)}
            {area('alta_debil', 0, cf, co, 100)}
            {area('baja_fuerte', cf, 100, 0, co)}
            {area('baja_debil', 0, cf, 0, co)}
            <CartesianGrid stroke="var(--grafico-rejilla)" />
            <XAxis {...eje} dataKey="fortaleza" name="Fortaleza" label={{ value: 'Fortaleza', position: 'insideBottom', offset: -10, fontSize: 12, fill: 'var(--color-muted)' }} />
            <YAxis {...eje} dataKey="oportunidad" name="Oportunidad" width={48} label={{ value: 'Oportunidad', angle: -90, position: 'insideLeft', offset: 12, fontSize: 12, fill: 'var(--color-muted)', style: { textAnchor: 'middle' } }} />
            <ReferenceLine x={cf} stroke="var(--color-muted)" strokeDasharray="4 4" />
            <ReferenceLine y={co} stroke="var(--color-muted)" strokeDasharray="4 4" />
            <Tooltip content={<Detalle />} cursor={false} />
            <Scatter data={datos} shape={punto} isAnimationActive={!reducido} />
          </ScatterChart>
        </ResponsiveContainer>
      </div>
      <ChartLegend items={categorias.map((c) => ({ etiqueta: c.nombre, color: c.color_hex }))} />
    </div>
  )
}
