import { AnimatePresence, motion } from 'motion/react'
import { Suspense } from 'react'
import { Navigate, ScrollRestoration, useLocation, useOutlet } from 'react-router'
import { useAuth } from '../../context/AuthContext'
import { FiltrosProvider } from '../../context/FiltrosContext'
import { LoadingState } from '../feedback/Estados'
import { CapaOffline } from '../offline/Conexion'
import { FloatingSidebar, MobileTabBar } from './Navegacion'
import { TopGlassBar } from './TopGlassBar'

/** Azul profundo con las franjas cruzadas del manual de marca: dan al vidrio de las barras algo que doblar. */
function Fondo() {
  return (
    <div className="backdrop" aria-hidden>
      <svg viewBox="0 0 1440 900" preserveAspectRatio="xMidYMid slice" className="size-full" fill="none" stroke="#3aa0dc">
        <path d="M-60 90 C 480 210, 1050 420, 1500 980" strokeWidth="64" strokeOpacity="0.2" />
        <path d="M1500 200 C 1080 330, 760 600, 620 960" strokeWidth="58" strokeOpacity="0.17" />
        <path d="M-60 520 C 320 470, 900 520, 1500 860" strokeWidth="50" strokeOpacity="0.15" />
        <path d="M-60 330 C 120 420, 230 620, 260 960" strokeWidth="40" strokeOpacity="0.16" />
      </svg>
    </div>
  )
}

/** Solo se anima el área de contenido; la barra superior y la lateral permanecen (11.2). */
function ContenidoAnimado() {
  const outlet = useOutlet()
  const { pathname } = useLocation()
  return (
    <AnimatePresence mode="wait" initial={false}>
      <motion.div key={pathname} exit={{ opacity: 0, transition: { duration: 0.14 } }}>
        <Suspense fallback={<div className="pt-6"><LoadingState filas={6} alto="h-24" /></div>}>{outlet}</Suspense>
      </motion.div>
    </AnimatePresence>
  )
}

export function AppShell() {
  const { usuario, iniciando } = useAuth()
  const location = useLocation()
  if (iniciando) return <Fondo />
  if (!usuario) return <Navigate to="/login" replace state={{ desde: location.pathname }} />
  return (
    <FiltrosProvider>
      <Fondo />
      <a href="#contenido" className="sr-only-focusable fixed top-2 left-2 z-[80] rounded-xl bg-white px-4 py-2 font-semibold">
        Saltar al contenido
      </a>
      <TopGlassBar />
      <FloatingSidebar />
      <main
        id="contenido"
        tabIndex={-1}
        className="oscuro mx-auto w-full max-w-[1680px] px-3 pt-[calc(64px+24px+var(--safe-top))] pb-[calc(96px+var(--safe-bottom))] outline-none md:pt-[calc(var(--bar-h)+32px)] md:pr-4 md:pb-8 md:pl-[calc(var(--rail-w)+32px)]"
      >
        <ContenidoAnimado />
      </main>
      <MobileTabBar />
      <CapaOffline />
      <ScrollRestoration />
    </FiltrosProvider>
  )
}
