import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { Lock, MoreHorizontal, WifiOff } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { NavLink, useLocation, useNavigate } from 'react-router'
import { destinosVisibles } from '../../app/navegacion'
import { useAuth } from '../../context/AuthContext'
import { funcionaSinConexion, useEnLinea } from '../../offline/conexion'
import { useGota } from '../../hooks/useGota'
import { useVidrioConRef } from '../../hooks/useVidrio'
import { spring } from '../../utils/motion'
import { GlassModal } from '../glass/Overlay'

const ESPERA_ABRIR = 160 // ms sobre el centro de un ícono: cruzar la barra sin detenerse no abre el menú
const ESPERA_CERRAR = 280 // ms para pasar de la barra al menú

const estaEn = (pathname, to) => pathname === to || pathname.startsWith(`${to}/`)

/** Motivo por el que un destino no está disponible: función condicionada apagada o «requiere conexión». */
function useMotivoBloqueo() {
  const { parametros, sinConexion } = useAuth()
  const enLinea = useEnLinea()
  const sinRed = sinConexion || (!enLinea && parametros?.habilitar_modo_offline)
  return (i) => (sinRed && !funcionaSinConexion(i.to) ? 'requiere conexión' : i.interruptor && !parametros?.[i.interruptor] ? 'no habilitado' : null)
}

/** Ícono de una sección con su candado o aviso de conexión. Se pinta dos veces: en la barra y dentro de la gota. */
function IconoSeccion({ item, bloqueado }) {
  const Icono = item.icono
  const Marca = bloqueado === 'requiere conexión' ? WifiOff : Lock
  return (
    <span className="relative block">
      <Icono className="size-[21px]" aria-hidden />
      {bloqueado && <Marca className="absolute -right-2 -bottom-2 size-3 opacity-75" aria-hidden />}
    </span>
  )
}

function ListaExpandida({ grupos, alNavegar, marcada, alMarcar }) {
  const motivo = useMotivoBloqueo()
  return (
    <nav aria-label="Navegación principal" className="flex flex-col gap-4">
      {grupos.map((g) => (
        <div key={g.grupo}>
          <p className="px-3 pb-1 text-[11px] font-semibold tracking-wider text-muted uppercase">{g.grupo}</p>
          <ul className="flex flex-col gap-0.5">
            {g.items.map((i) => {
              const Icono = i.icono
              const bloqueado = motivo(i)
              return (
                <li key={i.to}>
                  <NavLink
                    to={i.to}
                    onClick={alNavegar}
                    onPointerEnter={alMarcar && (() => alMarcar(i.to))}
                    data-marcada={marcada === i.to || undefined}
                    className={({ isActive }) => `press flex min-h-11 items-center gap-3 rounded-2xl px-3 text-sm ${isActive ? 'bg-activo font-semibold text-enlace shadow-[0_8px_18px_-10px_rgb(16_34_61/0.4)]' : 'text-ink-2 hover:bg-velo data-marcada:bg-velo data-marcada:text-ink'}`}
                  >
                    <Icono className="size-5 shrink-0" aria-hidden />
                    <span className="flex-1 truncate">{i.etiqueta}</span>
                    {bloqueado === 'requiere conexión' ? (
                      <span className="flex items-center gap-1 text-[11px] text-muted">
                        <WifiOff className="size-3.5" aria-hidden /> Requiere conexión
                      </span>
                    ) : (
                      bloqueado && <Lock className="size-3.5 text-muted" aria-label="No habilitado" />
                    )}
                  </NavLink>
                </li>
              )
            })}
          </ul>
        </div>
      ))}
    </nav>
  )
}

/** Barra lateral: la gota marca la sección y se puede deslizar; el menú se abre al posarse sobre un ícono o al pulsar la sección activa. */
export function FloatingSidebar() {
  const { puede } = useAuth()
  const motivo = useMotivoBloqueo()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const reducido = useReducedMotion()
  const grupos = destinosVisibles(puede)
  const items = grupos.flatMap((g) => g.items)
  const activo = items.findIndex((i) => estaEn(pathname, i.to))
  const [abierta, setAbierta] = useState(false)
  const [marcada, setMarcada] = useState(null)
  const caja = useRef(null)
  const [panel, vidrioPanel] = useVidrioConRef()
  const relojes = useRef({ abrir: 0, cerrar: 0, sobre: -1 })

  const cancelar = () => {
    clearTimeout(relojes.current.abrir)
    clearTimeout(relojes.current.cerrar)
  }
  const cerrar = () => {
    cancelar()
    setAbierta(false)
  }
  const cerrarPronto = (evento) => {
    cancelar()
    relojes.current.sobre = -1
    if (caja.current?.contains(evento.relatedTarget)) return // pasó de la barra al menú, o al revés
    relojes.current.cerrar = setTimeout(() => setAbierta(false), ESPERA_CERRAR)
  }
  const alSobre = (i, enCentro) => {
    const r = relojes.current
    clearTimeout(r.cerrar)
    if (abierta) return setMarcada(items[i].to)
    if (!enCentro) {
      clearTimeout(r.abrir)
      r.sobre = -1
    } else if (r.sobre !== i) {
      clearTimeout(r.abrir)
      r.sobre = i // tras elegir una sección no se reabre hasta mover el cursor a otro ícono
      r.abrir = setTimeout(() => {
        setMarcada(items[i].to)
        setAbierta(true)
      }, ESPERA_ABRIR)
    }
  }
  const alPulsar = (evento, i) => {
    // Conservar Ctrl/Cmd + clic y otras formas de abrir enlaces en otra pestaña.
    if (evento.defaultPrevented || evento.button !== 0 || evento.metaKey || evento.ctrlKey || evento.shiftKey || evento.altKey) return
    if (i !== activo) return cerrar()
    evento.preventDefault()
    cancelar()
    setMarcada(items[i].to)
    setAbierta(!abierta)
  }
  const { barra, lista, gota, fondo, lente } = useGota({
    vertical: true,
    activo,
    claves: items.map((i) => i.to).join(),
    eventos: { alSobre, alSalir: cerrarPronto, alPresionar: cerrar, alElegir: (i) => navigate(items[i].to) },
  })

  useEffect(() => {
    const r = relojes.current
    return () => {
      clearTimeout(r.abrir)
      clearTimeout(r.cerrar)
    }
  }, [])
  useEffect(() => {
    if (!abierta) return undefined
    const tecla = (e) => e.key === 'Escape' && setAbierta(false)
    const fuera = (e) => !caja.current?.contains(e.target) && setAbierta(false)
    document.addEventListener('keydown', tecla)
    document.addEventListener('pointerdown', fuera)
    return () => {
      document.removeEventListener('keydown', tecla)
      document.removeEventListener('pointerdown', fuera)
    }
  }, [abierta])
  useEffect(() => {
    if (abierta) panel.current?.querySelector('[data-marcada]')?.scrollIntoView?.({ block: 'nearest' })
  }, [abierta, marcada, panel])

  return (
    <div ref={caja} className="no-print fixed top-[calc(var(--bar-h)+32px)] bottom-4 left-4 z-30 hidden md:block" onBlur={(e) => e.relatedTarget && !e.currentTarget.contains(e.relatedTarget) && cerrar()}>
      <nav ref={barra} aria-label="Navegación (íconos)" className="relative flex h-auto max-h-full w-[var(--rail-w)] touch-none flex-col py-3 select-none">
        <div ref={fondo} className="vidrio" aria-hidden />
        <ul ref={lista} className="no-scrollbar relative min-h-0 overflow-y-auto rounded-full">
          {items.map((i, k) => {
            const bloqueado = motivo(i)
            const esActivo = k === activo
            const accion = esActivo ? (abierta ? 'cerrar el menú' : 'abrir el menú') : 'ir a la sección'
            return (
              <li key={i.to} className="grid h-14 place-items-center">
                <NavLink
                  to={i.to}
                  draggable={false}
                  aria-label={`${i.etiqueta}: ${accion}${bloqueado ? ` (${bloqueado})` : ''}`}
                  aria-expanded={esActivo ? abierta : undefined}
                  aria-controls={esActivo ? 'sidebar-expandida' : undefined}
                  onClick={(e) => alPulsar(e, k)}
                  onFocus={(e) => {
                    if (!e.target.matches(':focus-visible')) return
                    // Con teclado, el menú muestra el nombre de la sección enfocada
                    cancelar()
                    setMarcada(i.to)
                    setAbierta(true)
                  }}
                  className="grid size-12 place-items-center rounded-full text-ink -outline-offset-2 focus-visible:outline-current"
                >
                  <span data-gota>
                    <IconoSeccion item={i} bloqueado={bloqueado} />
                  </span>
                </NavLink>
              </li>
            )
          })}
        </ul>
        <div ref={lente} className="lente" aria-hidden />
        <div ref={gota} className="gota" aria-hidden>
          {items.map((i) => (
            <span key={i.to}>
              <IconoSeccion item={i} bloqueado={motivo(i)} />
            </span>
          ))}
        </div>
      </nav>
      <AnimatePresence>
        {abierta && (
          <motion.aside
            ref={vidrioPanel}
            id="sidebar-expandida"
            className="glass-strong thin-scroll absolute top-0 left-[calc(var(--rail-w)+12px)] max-h-full w-[260px] overflow-y-auto rounded-panel p-3"
            style={{ transformOrigin: '-20px 20%' }}
            onPointerEnter={cancelar}
            onPointerLeave={(e) => e.pointerType === 'mouse' && cerrarPronto(e)}
            initial={reducido ? { opacity: 0 } : { opacity: 0, x: -16, scale: 0.92 }}
            animate={{ opacity: 1, x: 0, scale: 1, transition: spring }}
            exit={reducido ? { opacity: 0 } : { opacity: 0, x: -16, scale: 0.94, transition: { duration: 0.16 } }}
          >
            <ListaExpandida grupos={grupos} alNavegar={cerrar} marcada={marcada} alMarcar={setMarcada} />
          </motion.aside>
        )}
      </AnimatePresence>
    </div>
  )
}

function ContenidoPestana({ icono: Icono, etiqueta }) {
  return (
    <span className="flex flex-col items-center gap-0.5 text-[10.5px] font-medium">
      <Icono className="size-5" aria-hidden />
      <span className="max-w-full truncate">{etiqueta}</span>
    </span>
  )
}

/** Barra inferior de cristal en móvil: hasta 4 destinos principales del rol + «Más», con la misma gota deslizable. */
export function MobileTabBar() {
  const { puede } = useAuth()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const grupos = destinosVisibles(puede)
  const todos = grupos.flatMap((g) => g.items)
  const principales = todos.filter((i) => i.principal).slice(0, 4)
  const [mas, setMas] = useState(false)
  const pestanas = [...principales.map((i) => ({ to: i.to, icono: i.icono, etiqueta: i.etiqueta.split(' ')[0] })), { icono: MoreHorizontal, etiqueta: 'Más' }]
  // Una sección que no cabe en la barra se marca en «Más», que es donde se encuentra
  const enBarra = principales.findIndex((i) => estaEn(pathname, i.to))
  const activo = mas || (enBarra < 0 && todos.some((i) => estaEn(pathname, i.to))) ? principales.length : enBarra
  const { barra, lista, gota, fondo, lente } = useGota({
    vertical: false,
    activo,
    claves: pestanas.map((p) => p.to).join(),
    eventos: { alElegir: (i) => (pestanas[i].to ? navigate(pestanas[i].to) : setMas(true)) },
  })
  const clase = 'grid min-h-14 w-full grid-cols-1 place-items-center rounded-full text-ink focus-visible:outline-current'
  return (
    <>
      <nav ref={barra} aria-label="Navegación principal" className="no-print fixed inset-x-3 bottom-[calc(10px+var(--safe-bottom))] z-40 touch-none px-2 py-1.5 select-none md:hidden">
        <div ref={fondo} className="vidrio vidrio-denso" aria-hidden />
        <ul ref={lista} className="relative flex">
          {pestanas.map((p) => (
            <li key={p.etiqueta} className="min-w-0 flex-1 basis-0">
              {p.to ? (
                <NavLink to={p.to} draggable={false} className={clase}>
                  <span data-gota className="max-w-full">
                    <ContenidoPestana {...p} />
                  </span>
                </NavLink>
              ) : (
                <button type="button" onClick={() => setMas(true)} className={clase} aria-haspopup="dialog">
                  <span data-gota>
                    <ContenidoPestana {...p} />
                  </span>
                </button>
              )}
            </li>
          ))}
        </ul>
        <div ref={lente} className="lente" aria-hidden />
        <div ref={gota} className="gota" aria-hidden>
          {pestanas.map((p) => (
            <span key={p.etiqueta}>
              <ContenidoPestana {...p} />
            </span>
          ))}
        </div>
      </nav>
      <GlassModal abierto={mas} alCerrar={() => setMas(false)} titulo="Todas las secciones">
        <ListaExpandida grupos={grupos} alNavegar={() => setMas(false)} />
      </GlassModal>
    </>
  )
}
