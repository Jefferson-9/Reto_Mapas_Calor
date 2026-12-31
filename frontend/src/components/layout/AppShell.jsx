import { AnimatePresence, motion } from 'motion/react'
import { Suspense } from 'react'
import { Navigate, ScrollRestoration, useLocation, useOutlet } from 'react-router'
import { useAuth } from '../../context/AuthContext'
import { FiltrosProvider } from '../../context/FiltrosContext'
import { SiluetaBarras, SiluetaPagina } from '../feedback/Siluetas'
import { CapaOffline } from '../offline/Conexion'
import { Fondo } from './Cintas'
import { FloatingSidebar, MobileTabBar } from './Navegacion'
import { TopGlassBar } from './TopGlassBar'

const AREA =
  'mx-auto w-full max-w-[1680px] px-3 pt-[calc(64px+24px+var(--safe-top))] pb-[calc(96px+var(--safe-bottom))] outline-none md:pt-[calc(var(--bar-h)+32px)] md:pr-4 md:pb-8 md:pl-[calc(var(--rail-w)+32px)]'

/** Solo se anima el área de contenido; la barra superior y la lateral permanecen (11.2). */
function ContenidoAnimado() {
  const outlet = useOutlet()
  const { pathname } = useLocation()
  return (
    <AnimatePresence mode="wait" initial={false}>
      <motion.div key={pathname} exit={{ opacity: 0, transition: { duration: 0.14 } }}>
        <Suspense fallback={<SiluetaPagina ruta={pathname} />}>{outlet}</Suspense>
      </motion.div>
    </AnimatePresence>
  )
}

export function AppShell() {
  const { usuario, iniciando, salidaPropia } = useAuth()
  const location = useLocation()
  if (iniciando)
    return (
      <>
        <Fondo />
        <SiluetaBarras />
        <main className={AREA}>
          <SiluetaPagina ruta={location.pathname} />
        </main>
      </>
    )
  if (!usuario) return <Navigate to="/login" replace state={salidaPropia ? null : { desde: location.pathname }} />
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
        className={AREA}
      >
        <ContenidoAnimado />
      </main>
      <MobileTabBar />
      <CapaOffline />
      <ScrollRestoration />
    </FiltrosProvider>
  )
}
