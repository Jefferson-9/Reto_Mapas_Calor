import { useId } from 'react'

const CINTAS = [
  { d: 'M-60 90 C 480 210, 1050 420, 1500 980', ancho: 74, tono: 1 },
  { d: 'M1500 200 C 1080 330, 760 600, 620 960', ancho: 62, tono: 2 },
  { d: 'M-60 520 C 320 470, 900 520, 1500 860', ancho: 48, tono: 1 },
  { d: 'M-60 330 C 120 420, 230 620, 260 960', ancho: 40, tono: 3 },
  { d: 'M1010 -40 C 1060 180, 1250 330, 1500 390', ancho: 30, tono: 3 },
]

/** Franjas cruzadas del manual de marca: dan al vidrio algo que doblar. Sus colores son variables de cada fondo (styles/fondos.css). */
export function Cintas() {
  const id = useId()
  return (
    <svg viewBox="0 0 1440 900" preserveAspectRatio="xMidYMid slice" className="absolute inset-0 size-full" fill="none" aria-hidden>
      <defs>
        {[1, 2, 3].map((n) => (
          <linearGradient key={n} id={`${id}-${n}`} gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="1440" y2="900">
            <stop offset="0" stopColor={`var(--cinta-${n})`} />
            <stop offset="1" stopColor={`var(--cinta-${n}-fin)`} />
          </linearGradient>
        ))}
      </defs>
      {CINTAS.map((c) => (
        <g key={c.d} stroke={`url(#${id}-${c.tono})`}>
          <path d={c.d} strokeWidth={c.ancho} />
          {/* Filo de luz: es lo que el vidrio dobla con más claridad */}
          <path d={c.d} strokeWidth="2.5" stroke="var(--cinta-filo)" />
        </g>
      ))}
    </svg>
  )
}

/** Fondo de toda la aplicación. */
export function Fondo() {
  return (
    <div className="backdrop pintura-fondo" aria-hidden>
      <Cintas />
    </div>
  )
}
