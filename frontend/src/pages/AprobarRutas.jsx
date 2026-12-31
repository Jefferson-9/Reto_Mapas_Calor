import { ArrowLeft, CalendarDays, Check, ListChecks, Map as MapIcon, Route as RouteIcon, Undo2 } from 'lucide-react'
import { useCallback, useMemo, useState } from 'react'
import { DialogoJustificacion } from '../components/admin/DialogoJustificacion'
import { AvisoMapa } from '../components/campo/Mapas'
import { EstadoRuta, ParadasRuta, RevisionRuta } from '../components/campo/Ruta'
import { ConfirmDialog, EmptyState, ErrorState, LoadingState } from '../components/feedback/Estados'
import { Chip, GlassButton, GlassPanel } from '../components/glass/Glass'
import { Ensamblado, EncabezadoPagina, Grupo, Pieza } from '../components/layout/Ensamblado'
import { Segmentado } from '../components/layout/Pildora'
import { GeoMap } from '../components/maps/GeoMap'
import { useAuth } from '../context/AuthContext'
import { useBarraSuperior, useFiltros } from '../context/FiltrosContext'
import { useToast } from '../context/ToastContext'
import { campoApi, capaRuta, fmtDia, VACIO_FC } from '../features/campo/api'
import { useApi, useMediaQuery } from '../hooks/useApi'
import { periodoLargo } from '../utils/format'

const FILTROS = [
  { valor: 'pendiente', etiqueta: 'Por aprobar' },
  { valor: 'aprobada', etiqueta: 'Aprobadas' },
  { valor: 'devuelta', etiqueta: 'Devueltas' },
]
const VACIOS = {
  pendiente: ['No hay rutas por aprobar', 'Cuando un oficial de su agencia cree o cambie una ruta, aparecerá aquí.'],
  aprobada: ['Sin rutas aprobadas', 'Las rutas que apruebe quedarán en esta lista.'],
  devuelta: ['Sin rutas devueltas', 'Las rutas devueltas salen de esta lista cuando el oficial las corrige.'],
}

/** Aprobación del rutero: el jefe de agencia revisa las rutas de sus oficiales, las aprueba o las devuelve con un motivo. */
export default function AprobarRutas() {
  const { periodo } = useFiltros()
  const { puede } = useAuth()
  const toast = useToast()
  const angosto = useMediaQuery('(max-width: 1023px)')
  const [filtro, setFiltro] = useState('pendiente')
  const [rutaSel, setRutaSel] = useState(null)
  const [vista, setVista] = useState('panel')
  const [dialogo, setDialogo] = useState(null)
  const [aprobando, setAprobando] = useState(false)
  useBarraSuperior({ periodo: true }, [])

  const lista = useApi((s) => campoApi.rutasRevision(filtro, s), [filtro])
  const detalle = useApi((s) => (rutaSel ? campoApi.ruta(rutaSel, s) : Promise.resolve(null)), [rutaSel])
  const ruta = rutaSel && detalle.data?.id === rutaSel ? detalle.data : null
  const oficialId = ruta?.oficial_id
  const verPrioridad = puede('zonas.asignar', 'seguimiento.ver')
  const zonas = useApi(
    (s) => (oficialId && periodo && verPrioridad ? campoApi.listaOficial(oficialId, periodo, s).then((r) => ({ ...r, oficialId })) : Promise.resolve(null)),
    [oficialId, periodo, verPrioridad],
  )
  const porZona = useMemo(() => (zonas.data && zonas.data.oficialId === oficialId ? new Map(zonas.data.items.map((i) => [i.zona.id, i])) : null), [zonas.data, oficialId])
  const capa = useMemo(() => (ruta ? capaRuta(ruta, porZona) : { zonas: VACIO_FC, ruta: VACIO_FC }), [ruta, porZona])

  const elegir = (id) => {
    setRutaSel(id)
    setVista('panel')
  }
  const cambiarFiltro = (v) => {
    setFiltro(v)
    elegir(null)
  }
  const cerrar = useCallback(() => setDialogo(null), [])
  const decidir = async (decision, motivo) => {
    try {
      await campoApi.decidirRuta(ruta.id, { decision, motivo, version: ruta.version })
    } catch (e) {
      if (e.code === 'RUTA_MODIFICADA') {
        toast.error(e.message)
        cerrar()
        elegir(null)
        return lista.recargar()
      }
      throw e
    }
    toast.exito(decision === 'aprobar' ? `Ruta «${ruta.nombre}» aprobada.` : `Ruta «${ruta.nombre}» devuelta a ${ruta.oficial}.`)
    cerrar()
    elegir(null)
    lista.recargar()
  }
  const aprobar = async () => {
    setAprobando(true)
    try {
      await decidir('aprobar')
    } catch (e) {
      toast.error(e.message)
    } finally {
      setAprobando(false)
    }
  }

  const items = lista.data?.items || []
  return (
    <Ensamblado className="flex flex-col gap-[var(--gap)]">
      <EncabezadoPagina
        titulo="Aprobación de rutas"
        subtitulo={ruta ? `${ruta.nombre} · ${ruta.oficial}` : `Rutas de los oficiales de su agencia · prioridades de ${periodoLargo(periodo)}`}
        extra={angosto && ruta && <Segmentado etiqueta="Vista" valor={vista} alCambiar={setVista} opciones={[{ valor: 'panel', etiqueta: 'Ruta' }, { valor: 'mapa', etiqueta: 'Mapa' }]} />}
      />

      <div className="grid grid-cols-1 gap-[var(--gap)] lg:grid-cols-12">
        <GlassPanel className={`flex flex-col p-4 md:p-5 lg:col-span-5 ${angosto && vista !== 'panel' ? 'hidden' : ''}`} aria-label="Rutas por revisar">
          {rutaSel ? (
            detalle.error ? (
              <ErrorState error={detalle.error} alReintentar={detalle.recargar} />
            ) : !ruta ? (
              <LoadingState filas={5} alto="h-14" />
            ) : (
              <div className="flex flex-col gap-4">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <h2 className="text-lg font-bold tracking-[-0.02em] break-words">{ruta.nombre}</h2>
                    <p className="text-sm text-ink-2">{ruta.oficial}</p>
                    <p className="mt-0.5 mb-1.5 flex items-center gap-1.5 text-sm text-muted">
                      <CalendarDays className="size-4" aria-hidden /> {fmtDia(ruta.fecha_prevista)} · {ruta.detalles.length} {ruta.detalles.length === 1 ? 'parada' : 'paradas'}
                    </p>
                    <EstadoRuta estado={ruta.estado} />
                  </div>
                  <GlassButton variante="fantasma" icono={ArrowLeft} onClick={() => elegir(null)}>
                    Rutas
                  </GlassButton>
                </div>
                <RevisionRuta ruta={ruta} />
                <ParadasRuta detalles={ruta.detalles} porZona={porZona} />
                <div className="flex flex-wrap gap-2 border-t border-white/70 pt-4">
                  {ruta.estado === 'pendiente' && (
                    <>
                      <GlassButton variante="primario" icono={Check} onClick={() => setDialogo('aprobar')}>
                        Aprobar
                      </GlassButton>
                      <GlassButton icono={Undo2} onClick={() => setDialogo('devolver')} className="text-danger-ink">
                        Devolver
                      </GlassButton>
                    </>
                  )}
                  {angosto && (
                    <GlassButton variante="fantasma" icono={MapIcon} onClick={() => setVista('mapa')}>
                      Ver en el mapa
                    </GlassButton>
                  )}
                </div>
              </div>
            )
          ) : (
            <>
              <div className="mb-3">
                <Segmentado etiqueta="Estado de las rutas" valor={filtro} alCambiar={cambiarFiltro} opciones={FILTROS} />
              </div>
              {lista.error ? (
                <ErrorState error={lista.error} alReintentar={lista.recargar} />
              ) : !lista.data || lista.cargando ? (
                <LoadingState filas={4} alto="h-20" />
              ) : items.length === 0 ? (
                <EmptyState icono={ListChecks} titulo={VACIOS[filtro][0]} texto={VACIOS[filtro][1]} />
              ) : (
                <Grupo as="ul" escalon={0.04} className="flex flex-col gap-2">
                  {items.map((r) => (
                    <Pieza as="li" key={r.id}>
                      <button type="button" onClick={() => elegir(r.id)} className="press glass-inset flex min-h-16 w-full items-center gap-3 rounded-card p-3 text-left hover:bg-white/70">
                        <span className="grid size-10 shrink-0 place-items-center rounded-full bg-brand-50 text-brand-700">
                          <RouteIcon className="size-5" aria-hidden />
                        </span>
                        <span className="min-w-0 flex-1">
                          <span className="block truncate font-semibold text-ink">{r.nombre}</span>
                          <span className="block truncate text-xs text-ink-2">{r.oficial}</span>
                          <span className="block truncate text-xs text-muted">{r.detalles.map((d) => d.zona).join(' → ')}</span>
                        </span>
                        <span className="flex shrink-0 flex-col items-end gap-1">
                          <Chip tono="azul">{fmtDia(r.fecha_prevista)}</Chip>
                          <span className="text-xs text-muted">
                            {r.detalles.length} {r.detalles.length === 1 ? 'parada' : 'paradas'}
                          </span>
                        </span>
                      </button>
                    </Pieza>
                  ))}
                </Grupo>
              )}
            </>
          )}
        </GlassPanel>

        <GlassPanel
          className={`relative h-[calc(100dvh-260px)] min-h-[420px] overflow-hidden p-0 lg:sticky lg:top-[calc(var(--bar-h)+32px)] lg:col-span-7 lg:h-[calc(100dvh-var(--bar-h)-170px)] ${angosto && vista !== 'mapa' ? 'hidden' : ''}`}
          aria-label="Mapa de la ruta"
        >
          <GeoMap
            zonas={capa.zonas}
            ruta={capa.ruta}
            modoColor="categoria"
            capas={{ zonas: true }}
            encuadre={`${ruta?.id}-${ruta?.version}-${vista}`}
            etiqueta={ruta ? `Mapa de la ruta ${ruta.nombre}` : 'Mapa de la ruta elegida'}
            fallback={<p className="p-6 text-sm">Su navegador no admite WebGL. Consulte el orden de las paradas en el listado.</p>}
          />
          <AvisoMapa className="bottom-8 left-3 max-w-[calc(100%-24px)]">{ruta ? 'La línea une los centros de las zonas; no es el trayecto vial.' : 'Elija una ruta para ver su recorrido.'}</AvisoMapa>
        </GlassPanel>
      </div>

      <ConfirmDialog
        abierto={dialogo === 'aprobar'}
        alCerrar={() => !aprobando && cerrar()}
        alConfirmar={aprobar}
        cargando={aprobando}
        titulo="¿Aprobar esta ruta?"
        texto={ruta ? `«${ruta.nombre}» de ${ruta.oficial} contará como prevista en el seguimiento. Si el oficial la cambia, volverá a revisión.` : ''}
        confirmar="Aprobar ruta"
      />
      <DialogoJustificacion
        abierto={dialogo === 'devolver'}
        alCerrar={cerrar}
        titulo="Devolver la ruta"
        descripcion={ruta ? `${ruta.oficial} verá este motivo y podrá corregir «${ruta.nombre}».` : ''}
        etiqueta="Qué debe corregir"
        confirmar="Devolver ruta"
        alEnviar={(nota) => decidir('devolver', nota)}
      />
    </Ensamblado>
  )
}
