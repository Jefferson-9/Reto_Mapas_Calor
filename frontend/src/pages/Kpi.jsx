import { CalendarClock, Pencil } from 'lucide-react'
import { useState } from 'react'
import { EditorKpi } from '../components/analisis/EditorKpi'
import { Aviso } from '../components/admin/Bloques'
import { KpiCard } from '../components/charts/Kpi'
import { ErrorState } from '../components/feedback/Estados'
import { Chip, GlassButton, GlassPanel } from '../components/glass/Glass'
import { Ensamblado, EncabezadoPagina, Grupo } from '../components/layout/Ensamblado'
import { PildoraSelect, Segmentado } from '../components/layout/Pildora'
import { DataTable } from '../components/tables/DataTable'
import { useAuth } from '../context/AuthContext'
import { useBarraSuperior } from '../context/FiltrosContext'
import { analiticaApi } from '../features/analitica/api'
import { chipKpi, fmtKpi, motivoLegible } from '../features/analitica/kpi'
import { useApi } from '../hooks/useApi'
import { periodoCorto, periodoLargo } from '../utils/format'

const COMPARAR = [
  { valor: 12, etiqueta: 'Anual' },
  { valor: 3, etiqueta: 'Trimestral' },
]
const VACIAS = Array.from({ length: 9 }, (_, i) => ({ codigo: `c${i}` }))

function pieDe(k) {
  const m = k.meta || k.proxima_meta
  return m ? [k.meta ? `Meta ${m.etiqueta}` : `Próxima meta: ${m.etiqueta}`, fmtKpi(k)(m.valor)] : ['Meta', 'Por definir']
}

export default function Kpi() {
  useBarraSuperior({}, [])
  const { puede } = useAuth()
  const [elegido, setElegido] = useState(null)
  const [comparar, setComparar] = useState(12)
  const [editando, setEditando] = useState(null)
  const { data: d, error, cargando, recargar } = useApi((s) => analiticaApi.kpi({ periodo: elegido || undefined, comparar }, s), [elegido, comparar])
  const listo = Boolean(d) && !cargando
  const items = d?.items || VACIAS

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
        titulo="KPI y metas"
        subtitulo={d ? `Perspectiva Cliente - Mercado, ${periodoLargo(d.periodo)}` : 'Perspectiva Cliente - Mercado'}
        extra={
          d && (
            <div className="flex flex-wrap items-center gap-2">
              <Segmentado etiqueta="Comparación del crecimiento" valor={comparar} alCambiar={setComparar} opciones={COMPARAR} />
              <PildoraSelect
                prefijo="Mes"
                icono={CalendarClock}
                etiquetaAccesible="Mes de los KPI"
                valor={d.periodo}
                opciones={d.meses.map((m) => ({ valor: m.periodo, etiqueta: periodoCorto(m.periodo), detalle: m.con_datos ? 'Con datos' : 'Sin datos' }))}
                alCambiar={setElegido}
                todos={null}
              />
            </div>
          )
        }
      />

      {error && (
        <GlassPanel>
          <ErrorState error={error} alReintentar={recargar} compacto />
        </GlassPanel>
      )}
      {listo && comparar === 3 && (
        <Aviso titulo={`Crecimientos frente a ${periodoLargo(d.periodo_base)}`}>Las metas de crecimiento son anuales, por eso no se evalúan en esta vista.</Aviso>
      )}

      <Grupo className="grid grid-cols-1 gap-[var(--gap)] sm:grid-cols-2 xl:grid-cols-3">
        {items.map((k) => {
          const [pie, pieValor] = listo ? pieDe(k) : []
          return (
            <KpiCard
              key={k.codigo}
              etiqueta={k.corto ? `${k.codigo} ${k.corto}` : ' '}
              valor={k.valor}
              formato={fmtKpi(k)}
              chip={listo ? chipKpi(k) : undefined}
              serie={k.serie?.length > 1 ? k.serie.map((s) => ({ v: Number(s.valor) })) : undefined}
              claveSerie="v"
              pie={pie}
              pieValor={pieValor}
              cargando={!listo}
            />
          )
        })}
      </Grupo>

      <GlassPanel className="min-w-0 p-4 md:p-5" aria-labelledby="titulo-metas-kpi">
        <div className="px-1 pb-3">
          <h2 id="titulo-metas-kpi" className="text-lg font-bold tracking-[-0.02em] text-ink">
            Metas por período
          </h2>
          {listo && (
            <p className="text-sm text-muted">
              {d.resumen.con_valor} de {d.resumen.total} KPI con valor. {d.resumen.con_meta ? `${d.resumen.cumplen} de ${d.resumen.con_meta} con meta vigente la cumplen.` : 'Ninguno tiene valor y meta vigente en este mes.'}
            </p>
          )}
        </div>
        <div className="glass-inset -mx-1 rounded-card p-1 md:p-2">
          <DataTable
            etiqueta="Metas de los KPI por período"
            idKey="codigo"
            filas={items}
            cargando={!listo}
            columnas={[
              {
                clave: 'nombre',
                titulo: 'Indicador',
                movil: 'titulo',
                render: (k) => (
                  <div className="min-w-52">
                    <p className="font-semibold text-ink">
                      {k.codigo} {k.nombre}
                    </p>
                    <p className="mt-0.5 text-xs font-normal text-muted">{k.valor === null ? motivoLegible(k.motivo) : k.registro?.nota && k.origen === 'registrado' ? k.registro.nota : k.formula}</p>
                    {k.valor === null && k.ultimo && (
                      <p className="mt-0.5 text-xs font-normal text-muted">
                        Último valor: {fmtKpi(k)(k.ultimo.valor)} en {periodoLargo(k.ultimo.periodo)}.
                      </p>
                    )}
                  </div>
                ),
              },
              { clave: 'valor', titulo: 'Valor', alinear: 'derecha', render: (k) => <span className="font-semibold whitespace-nowrap text-ink">{fmtKpi(k)(k.valor)}</span> },
              { clave: 'estado', titulo: 'Estado', render: (k) => <Chip tono={chipKpi(k).tono}>{chipKpi(k).texto}</Chip> },
              ...(d?.horizonte || []).map((h, i) => ({ clave: h.etiqueta, titulo: h.etiqueta, alinear: 'derecha', render: (k) => <span className="whitespace-nowrap">{k.metas?.[i]?.valor ? fmtKpi(k)(k.metas[i].valor) : '—'}</span> })),
            ]}
            acciones={
              puede('kpi.gestionar')
                ? (k) => (
                    <GlassButton tam="sm" icono={Pencil} onClick={() => setEditando(k)} aria-label={`Editar ${k.codigo} ${k.nombre}`}>
                      Editar
                    </GlassButton>
                  )
                : undefined
            }
          />
        </div>
        <p className="px-1 pt-3 text-xs text-muted">«Calculado» sale de los archivos cargados y «Registrado» lo ingresa la cooperativa. La cartera se mide con el monto original de los créditos activos, porque el archivo no trae el saldo.</p>
      </GlassPanel>

      {editando && (
        <EditorKpi
          kpi={editando}
          anual={comparar === 12}
          periodo={d.periodo}
          horizonte={d.horizonte}
          alCerrar={() => setEditando(null)}
          alGuardar={() => {
            setEditando(null)
            recargar()
          }}
        />
      )}
    </Ensamblado>
  )
}
