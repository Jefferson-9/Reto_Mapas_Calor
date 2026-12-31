import { Skeleton } from '../glass/Glass'

/*
 * Siluetas de carga: ocupan el lugar de lo que está por llegar, con su misma distribución.
 * Usan la clase `glass` sin refracción: el parpadeo obligaría a recalcularla en cada cuadro.
 */

const repetir = (n, fn) => Array.from({ length: n }, (_, i) => fn(i))
const ALTURAS = ['h-[88%]', 'h-[72%]', 'h-[78%]', 'h-[60%]', 'h-[66%]', 'h-[48%]', 'h-[54%]', 'h-[38%]']
const COLUMNAS = { 3: 'xl:grid-cols-3', 4: 'xl:grid-cols-4' }
const ANCHOS = { 4: 'xl:col-span-4', 5: 'xl:col-span-5', 7: 'xl:col-span-7', 8: 'xl:col-span-8' }

/** Barras de un gráfico; llena el alto de su contenedor. */
export function SiluetaGrafico() {
  return (
    <div className="flex h-full items-end gap-3 border-b border-linea px-2 md:gap-6" role="status" aria-label="Cargando">
      {ALTURAS.map((alto) => (
        <Skeleton key={alto} className={`${alto} flex-1 rounded-b-none`} />
      ))}
    </div>
  )
}

export function SiluetaTabla({ filas = 6 }) {
  return (
    <div className="flex flex-col p-1" role="status" aria-label="Cargando">
      <Skeleton className="h-10 w-full rounded-2xl" />
      {repetir(filas, (i) => (
        <div key={i} className="flex items-center gap-4 border-b border-linea px-4 py-4 last:border-0">
          <div className="flex flex-[2] flex-col gap-2">
            <Skeleton className="h-3.5 w-3/5" />
            <Skeleton className="h-3 w-2/5" />
          </div>
          <Skeleton className="hidden h-3.5 flex-1 md:block" />
          <Skeleton className="hidden h-3.5 flex-1 md:block" />
          <Skeleton className="h-6 w-16 rounded-full" />
        </div>
      ))}
    </div>
  )
}

function Tarjeta({ className = '', children }) {
  return <div className={`glass flex min-w-0 flex-col gap-4 rounded-panel p-5 md:p-6 ${className}`}>{children}</div>
}

function Titulo() {
  return (
    <div className="flex flex-col gap-2">
      <Skeleton className="h-5 w-48 max-w-full" />
      <Skeleton className="h-3.5 w-72 max-w-full" />
    </div>
  )
}

function Kpis({ n = 4 }) {
  return (
    <div className={`grid grid-cols-1 gap-[var(--gap)] sm:grid-cols-2 ${COLUMNAS[n]}`}>
      {repetir(n, (i) => (
        <div key={i} className="glass flex min-h-[168px] flex-col rounded-card p-5">
          <div className="flex justify-between gap-2">
            <Skeleton className="h-4 w-28" />
            <Skeleton className="h-5 w-14 rounded-full" />
          </div>
          <Skeleton className="mt-5 h-9 w-36" />
          <div className="mt-auto flex justify-between border-t border-linea pt-3">
            <Skeleton className="h-3 w-24" />
            <Skeleton className="h-3 w-16" />
          </div>
        </div>
      ))}
    </div>
  )
}

function Grafico({ className }) {
  return (
    <Tarjeta className={className}>
      <Titulo />
      <div className="h-[300px]">
        <SiluetaGrafico />
      </div>
    </Tarjeta>
  )
}

function Lista({ className, filas = 4 }) {
  return (
    <Tarjeta className={className}>
      <Titulo />
      {repetir(filas, (i) => (
        <div key={i} className="glass-inset flex items-center gap-3 rounded-card p-4">
          <div className="flex flex-1 flex-col gap-2">
            <Skeleton className="h-4 w-3/5" />
            <Skeleton className="h-3 w-4/5" />
          </div>
          <Skeleton className="size-8 rounded-full" />
        </div>
      ))}
    </Tarjeta>
  )
}

function Formulario({ className }) {
  return (
    <Tarjeta className={className}>
      <Titulo />
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        {repetir(6, (i) => (
          <div key={i} className="flex flex-col gap-2">
            <Skeleton className="h-3.5 w-24" />
            <Skeleton className="h-11 w-full" />
          </div>
        ))}
      </div>
      <Skeleton className="h-11 w-40" />
    </Tarjeta>
  )
}

function Tabla({ className, filas = 7 }) {
  return (
    <Tarjeta className={className}>
      <Titulo />
      <SiluetaTabla filas={filas} />
    </Tarjeta>
  )
}

function Mapa({ className = '', alto = 'h-[460px]' }) {
  return (
    <div className={`glass rounded-panel p-3 ${className}`}>
      <Skeleton className={`w-full ${alto}`} />
    </div>
  )
}

const Dos = ({ children }) => <div className="grid grid-cols-1 gap-[var(--gap)] xl:grid-cols-12">{children}</div>

const LISTA_Y_MAPA = () => (
  <Dos>
    <Lista className={ANCHOS[5]} />
    <Mapa className={ANCHOS[7]} />
  </Dos>
)
const TABLA = () => <Tabla />
const FORMULARIO_Y_LISTA = () => (
  <Dos>
    <Formulario className={ANCHOS[8]} />
    <Lista className={ANCHOS[4]} filas={3} />
  </Dos>
)
const KPI_Y_GRAFICO = () => (
  <>
    <Kpis />
    <Dos>
      <Grafico className={ANCHOS[8]} />
      <Lista className={ANCHOS[4]} />
    </Dos>
  </>
)

// Las rutas que no están aquí son una tabla con su título
const CUERPOS = {
  '/panel': KPI_Y_GRAFICO,
  '/captaciones': KPI_Y_GRAFICO,
  '/kpi': () => (
    <>
      <Kpis n={3} />
      <Tabla />
    </>
  ),
  '/seguimiento': () => (
    <>
      <Kpis />
      <Tabla />
    </>
  ),
  '/mapa': () => <Mapa alto="h-[calc(100dvh-270px)] min-h-[400px]" />,
  '/clasificacion': () => (
    <Dos>
      <Tabla className={ANCHOS[7]} />
      <Mapa className={ANCHOS[5]} />
    </Dos>
  ),
  '/comparar': () => (
    <>
      <Formulario />
      <Grafico />
    </>
  ),
  '/reportes': FORMULARIO_Y_LISTA,
  '/datos/cargas': FORMULARIO_Y_LISTA,
  '/criterios': () => <Formulario />,
  '/parametros': () => <Formulario />,
  '/visitas': () => (
    <Dos>
      <Formulario className={ANCHOS[5]} />
      <Tabla className={ANCHOS[7]} />
    </Dos>
  ),
  '/asignaciones': () => (
    <Dos>
      <Lista className={ANCHOS[4]} />
      <Tabla className={ANCHOS[8]} />
    </Dos>
  ),
  '/prospectos': () => (
    <Dos>
      <Mapa className={ANCHOS[7]} />
      <Formulario className={ANCHOS[5]} />
    </Dos>
  ),
  '/potencial': () => (
    <Dos>
      <Mapa className={ANCHOS[7]} />
      <Tabla className={ANCHOS[5]} />
    </Dos>
  ),
  '/mis-zonas': LISTA_Y_MAPA,
  '/rutas': LISTA_Y_MAPA,
  '/aprobar-rutas': LISTA_Y_MAPA,
  '/perfil': () => (
    <Dos>
      <Lista className={ANCHOS[4]} filas={1} />
      <Lista className={ANCHOS[8]} filas={2} />
    </Dos>
  ),
}

/** Silueta de una página completa, según su ruta. */
export function SiluetaPagina({ ruta }) {
  const Cuerpo = CUERPOS[ruta] || TABLA
  return (
    <div className="silueta flex flex-col gap-[var(--gap)]" aria-busy="true">
      <div className="flex flex-col gap-2.5 px-1">
        <Skeleton className="h-8 w-64 max-w-full" />
        <Skeleton className="h-4 w-96 max-w-full" />
      </div>
      <Cuerpo />
    </div>
  )
}

/** Silueta de las barras de navegación, mientras se recupera la sesión al abrir la aplicación. */
export function SiluetaBarras() {
  return (
    <div className="silueta" aria-hidden>
      <div className="glass-bar fixed inset-x-3 top-[calc(10px+var(--safe-top))] flex h-[64px] items-center gap-3 rounded-panel px-4 md:inset-x-4 md:top-4 md:h-[var(--bar-h)]">
        <Skeleton className="size-11" />
        <Skeleton className="hidden h-4 w-48 md:block" />
        <Skeleton className="ml-auto size-11 rounded-full" />
      </div>
      <div className="glass-bar fixed top-[calc(var(--bar-h)+32px)] bottom-4 left-4 hidden w-[var(--rail-w)] flex-col items-center gap-6 rounded-full py-6 md:flex">
        {repetir(8, (i) => (
          <Skeleton key={i} className="size-7" />
        ))}
      </div>
    </div>
  )
}
