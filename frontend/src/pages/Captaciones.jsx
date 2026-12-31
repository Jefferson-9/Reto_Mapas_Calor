import { CalendarClock, Database, Inbox, Users } from 'lucide-react'
import { useReducedMotion } from 'motion/react'
import { useState } from 'react'
import { Link } from 'react-router'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Aviso, Cifra } from '../components/admin/Bloques'
import { BarraProgreso, ChartCard, ChartLegend, ChartTooltip } from '../components/charts/ChartParts'
import { KpiCard } from '../components/charts/Kpi'
import { EmptyState, ErrorState, LoadingState } from '../components/feedback/Estados'
import { SiluetaGrafico } from '../components/feedback/Siluetas'
import { Chip, GlassPanel } from '../components/glass/Glass'
import { Ensamblado, EncabezadoPagina, Grupo } from '../components/layout/Ensamblado'
import { PildoraSelect, Segmentado } from '../components/layout/Pildora'
import { DataTable } from '../components/tables/DataTable'
import { useAuth } from '../context/AuthContext'
import { useBarraSuperior } from '../context/FiltrosContext'
import { analiticaApi } from '../features/analitica/api'
import { useApi } from '../hooks/useApi'
import { fmtDecimal, fmtEntero, fmtPct, fmtUSD, fmtUSDCompacto, fmtUSDEntero, periodoCorto, periodoLargo } from '../utils/format'

const AZUL = 'var(--grafico-azul)'
const ORO = 'var(--grafico-oro)'
const TIPOS = { ahorros: 'ahorros', dpf: 'depósitos a plazo' }
const AGRUPACIONES = [
  { valor: 'agencia', etiqueta: 'Agencias' },
  { valor: 'provincia', etiqueta: 'Provincias' },
]
const COLUMNAS = [
  ['saldo_ahorros', 'Ahorros', fmtUSDEntero],
  ['monto_dpf', 'A plazo', fmtUSDEntero],
  ['captaciones', 'Total', fmtUSDEntero],
  ['participacion_pct', '% del total', fmtPct],
  ['socios', 'Socios', fmtEntero],
  ['socios_ambos', 'Con ambos', fmtEntero],
  ['productos_por_socio', 'Prod. por socio', fmtDecimal],
]

// Las agencias sin nombre oficial se guardan como «Agencia 12 (nombre por confirmar)»; la aclaración va en el pie de la tabla
const PROVISIONAL = /\s*\(nombre por confirmar\)$/
const nombreDe = (f) => (f.nombre || f.clave || 'Sin provincia').replace(PROVISIONAL, '')
const nombreCorto = (n) => (n.length > 15 ? `${n.slice(0, 14)}…` : n)
const capitalizar = (t) => (t ? t.charAt(0).toUpperCase() + t.slice(1).toLowerCase() : 'Sin dato')

const capitalizarNombre = (n) => (n === n.toUpperCase() ? n.toLowerCase().replace(/(^|\s)(?!de |los )\S/g, (c) => c.toUpperCase()) : n)

export default function Captaciones() {
  useBarraSuperior({}, [])
  const { puede } = useAuth()
  const reducido = useReducedMotion()
  const [elegido, setElegido] = useState(null)
  const [agrupar, setAgrupar] = useState('agencia')
  const [orden, setOrden] = useState({ campo: 'captaciones', desc: true })
  const { data: d, error, cargando, recargar } = useApi((s) => analiticaApi.captaciones({ periodo: elegido || undefined, agrupar }, s), [elegido, agrupar])

  const periodo = d?.periodo
  const r = d?.resumen
  const faltan = d ? Object.keys(TIPOS).filter((t) => !d.disponibles[t]) : []
  const completo = faltan.length === 0
  const listo = Boolean(d) && !cargando
  const etiquetaGrupo = agrupar === 'agencia' ? 'agencia' : 'provincia'
  const alOrdenar = (campo) => setOrden((o) => (o.campo === campo ? { campo, desc: !o.desc } : { campo, desc: campo !== 'nombre' }))

  const filas = (d?.filas || [])
    .map((f) => ({ ...f, id: f.clave || 'sin', nombre: nombreDe(f) }))
    .sort((a, b) => {
      const v = orden.campo === 'nombre' ? a.nombre.localeCompare(b.nombre, 'es', { numeric: true }) : Number(a[orden.campo] ?? -1) - Number(b[orden.campo] ?? -1)
      return orden.desc ? -v : v
    })
  const grafica = (d?.filas || []).slice(0, 10).map((f) => ({ nombre: capitalizarNombre(nombreDe(f)), ahorros: Number(f.saldo_ahorros ?? 0), dpf: Number(f.monto_dpf ?? 0) }))

  if (error && !d)
    return (
      <Ensamblado>
        <GlassPanel>
          <ErrorState error={error} alReintentar={recargar} />
        </GlassPanel>
      </Ensamblado>
    )

  return (
    <Ensamblado className="flex flex-col gap-[var(--gap)]">
      <EncabezadoPagina
        titulo="Captaciones y vinculación"
        subtitulo={periodo ? `Ahorros y depósitos a plazo al corte de ${periodoLargo(periodo)}` : 'Ahorros y depósitos a plazo por agencia y provincia'}
        insignias={d?.periodos?.length > 0 && <Chip tono="verde" icono={Database}>Datos de la cooperativa</Chip>}
        extra={
          d?.periodos?.length > 0 && (
            <PildoraSelect
              prefijo="Corte"
              icono={CalendarClock}
              etiquetaAccesible="Período del corte"
              valor={periodo}
              opciones={d.periodos.map((p) => ({ valor: p.periodo, etiqueta: periodoCorto(p.periodo), detalle: capitalizar(p.tipos.map((t) => TIPOS[t]).join(' y ')) }))}
              alCambiar={setElegido}
              todos={null}
            />
          )
        }
      />

      {error && (
        <GlassPanel>
          <ErrorState error={error} alReintentar={recargar} compacto />
        </GlassPanel>
      )}

      {listo && !r ? (
        <GlassPanel>
          <EmptyState
            icono={Inbox}
            titulo="Sin saldos para mostrar"
            texto={d.periodos.length ? 'No hay ahorros ni depósitos a plazo de su ámbito en este corte.' : 'Cargue los archivos de ahorros y de depósitos a plazo para ver las captaciones.'}
            accion={
              !d.periodos.length && puede('datos.cargar') ? (
                <Link to="/datos/cargas" className="font-semibold text-enlace underline">
                  Ir a la carga de datos
                </Link>
              ) : null
            }
          />
        </GlassPanel>
      ) : (
        <>
          {listo && !completo && (
            <Aviso tono="aviso" titulo={`Corte incompleto: faltan los ${faltan.map((t) => TIPOS[t]).join(' y ')} de ${periodoLargo(periodo)}`}>
              El total solo incluye lo cargado y la vinculación no se puede calcular. Ambos archivos deben cargarse con el mismo período.
            </Aviso>
          )}

          <Grupo className="grid grid-cols-1 gap-[var(--gap)] sm:grid-cols-2 xl:grid-cols-4">
            <KpiCard etiqueta="Captaciones totales" valor={r?.captaciones} formato={fmtUSDEntero} pie="Socios identificados" pieValor={fmtEntero(r?.socios)} cargando={!listo} />
            <KpiCard etiqueta="Saldo en ahorros" valor={r?.saldo_ahorros} formato={fmtUSDEntero} pie="Cuentas" pieValor={fmtEntero(r?.cuentas)} cargando={!listo} />
            <KpiCard etiqueta="Depósitos a plazo" valor={r?.monto_dpf} formato={fmtUSDEntero} pie="Depósitos vigentes" pieValor={fmtEntero(r?.depositos)} cargando={!listo} />
            <KpiCard etiqueta="Productos por socio" valor={r?.productos_por_socio} formato={fmtDecimal} chip={{ tono: 'ambar', texto: 'Sin crédito' }} pie="Con ahorros y DPF" pieValor={fmtPct(r?.vinculados_pct)} cargando={!listo} />
          </Grupo>

          <div className="grid grid-cols-1 gap-[var(--gap)] xl:grid-cols-12">
            <ChartCard
              className="min-w-0 xl:col-span-8"
              titulo={`Captaciones por ${etiquetaGrupo}`}
              subtitulo={d?.filas?.length > 10 ? `Las 10 con mayor saldo, de ${d.filas.length}` : 'Ordenadas por saldo'}
              controles={<Segmentado etiqueta="Agrupar por" valor={agrupar} alCambiar={setAgrupar} opciones={AGRUPACIONES} />}
            >
              <ChartLegend items={[{ etiqueta: 'Ahorros', color: AZUL }, { etiqueta: 'Depósitos a plazo', color: ORO }]} />
              <div className="mt-3 h-[380px]">
                {!listo ? (
                  <SiluetaGrafico />
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={grafica} layout="vertical" margin={{ top: 4, right: 12, left: 0, bottom: 0 }}>
                      <CartesianGrid horizontal={false} stroke="var(--grafico-rejilla)" />
                      <XAxis type="number" tick={{ fontSize: 11, fill: 'var(--color-muted)' }} tickLine={false} axisLine={false} tickFormatter={fmtUSDCompacto} />
                      <YAxis type="category" dataKey="nombre" interval={0} width={104} tick={{ fontSize: 12, fill: 'var(--color-ink-2)' }} tickLine={false} axisLine={false} tickFormatter={nombreCorto} />
                      <Tooltip content={<ChartTooltip formatos={{ ahorros: fmtUSD, dpf: fmtUSD }} />} cursor={{ fill: 'var(--color-velo)' }} />
                      <Bar dataKey="ahorros" name="Ahorros" stackId="c" fill={AZUL} stroke="var(--color-brand-900)" maxBarSize={24} isAnimationActive={!reducido} />
                      <Bar dataKey="dpf" name="Depósitos a plazo" stackId="c" fill={ORO} stroke="var(--color-brand-900)" radius={[0, 8, 8, 0]} maxBarSize={24} isAnimationActive={!reducido} />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </div>
            </ChartCard>

            <GlassPanel className="flex min-w-0 flex-col gap-4 p-5 md:p-6 xl:col-span-4" aria-labelledby="titulo-vinculacion">
              <div>
                <h2 id="titulo-vinculacion" className="text-lg font-bold tracking-[-0.02em] text-ink">
                  Vinculación de socios
                </h2>
                <p className="text-sm text-muted">Qué productos tiene cada socio identificado</p>
              </div>
              {!listo ? (
                <LoadingState filas={4} />
              ) : !completo ? (
                <EmptyState icono={Users} titulo="No disponible" texto="Se necesitan los ahorros y los depósitos a plazo del mismo corte." />
              ) : (
                <>
                  {[
                    ['Solo ahorros', r.solo_ahorros, AZUL],
                    ['Ahorros y depósitos a plazo', r.socios_ambos, 'var(--grafico-verde)'],
                    ['Solo depósitos a plazo', r.solo_dpf, ORO],
                  ].map(([t, n, color]) => {
                    const pct = r.socios ? (n / r.socios) * 100 : 0
                    return (
                      <div key={t}>
                        <div className="mb-1.5 flex items-baseline justify-between gap-2 text-sm">
                          <span className="text-ink-2">{t}</span>
                          <span className="tnum font-semibold text-ink">
                            {fmtEntero(n)} <span className="font-normal text-muted">· {fmtPct(pct)}</span>
                          </span>
                        </div>
                        <BarraProgreso valor={pct} color={color} etiqueta={t} />
                      </div>
                    )
                  })}
                </>
              )}
              <p className="mt-auto border-t border-linea pt-3 text-xs text-muted">
                El crédito se sumará al índice cuando la cooperativa entregue ese archivo con el mismo número de socio.
                {listo && r?.sin_socio > 0 && ` ${fmtEntero(r.sin_socio)} cuentas o depósitos no traen número de socio: suman al saldo, pero no a la vinculación.`}
              </p>
            </GlassPanel>
          </div>

          <GlassPanel className="min-w-0 p-4 md:p-5" aria-labelledby="titulo-detalle-captaciones">
            <h2 id="titulo-detalle-captaciones" className="px-1 pb-3 text-lg font-bold tracking-[-0.02em] text-ink">
              Detalle por {etiquetaGrupo}
            </h2>
            <div className="glass-inset -mx-1 rounded-card p-1 md:p-2">
              <DataTable
                etiqueta={`Captaciones por ${etiquetaGrupo}`}
                filas={filas}
                cargando={!listo}
                orden={orden}
                alOrdenar={alOrdenar}
                columnas={[
                  { clave: 'nombre', titulo: capitalizar(etiquetaGrupo), movil: 'titulo', ordenable: true, render: (f) => <span className="font-semibold whitespace-nowrap text-ink">{capitalizarNombre(f.nombre)}</span> },
                  ...COLUMNAS.map(([clave, titulo, fmt]) => ({ clave, titulo, alinear: 'derecha', ordenable: true, render: (f) => fmt(f[clave]) })),
                ]}
              />
            </div>
            <p className="px-1 pt-3 text-xs text-muted">
              {agrupar === 'agencia'
                ? 'Un socio con productos en varias agencias cuenta en cada una; por eso la suma puede superar el total de socios. «Con ambos» y «Prod. por socio» consideran lo que tiene en toda la cooperativa.'
                : 'El archivo de depósitos no trae provincia: se usa la registrada en las cuentas de ahorro del mismo socio.'}
              {agrupar === 'agencia' && d?.filas?.some((f) => PROVISIONAL.test(f.nombre || '')) && ' Las agencias figuran por código hasta recibir sus nombres oficiales.'}
            </p>
          </GlassPanel>

          {listo && d.productos.length > 0 && (
            <GlassPanel className="min-w-0 p-4 md:p-5" aria-labelledby="titulo-productos-ahorro">
              <h2 id="titulo-productos-ahorro" className="px-1 pb-3 text-lg font-bold tracking-[-0.02em] text-ink">
                Cuentas de ahorro
              </h2>
              <div className="mb-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
                {d.cuentas_por_estado.map((e) => (
                  <Cifra key={e.nombre} etiqueta={`Cuentas en estado ${e.nombre || 'sin dato'}`} valor={fmtEntero(e.cuentas)} detalle={`${fmtUSD(e.saldo)} en saldo`} />
                ))}
              </div>
              <div className="glass-inset -mx-1 rounded-card p-1 md:p-2">
                <DataTable
                  etiqueta="Cuentas de ahorro por producto"
                  idKey="nombre"
                  filas={d.productos}
                  columnas={[
                    { clave: 'nombre', titulo: 'Producto', movil: 'titulo', render: (f) => <span className="font-semibold text-ink">{capitalizar(f.nombre)}</span> },
                    { clave: 'cuentas', titulo: 'Cuentas', alinear: 'derecha', render: (f) => fmtEntero(f.cuentas) },
                    { clave: 'saldo', titulo: 'Saldo', alinear: 'derecha', render: (f) => fmtUSD(f.saldo) },
                  ]}
                />
              </div>
            </GlassPanel>
          )}
        </>
      )}
    </Ensamblado>
  )
}
