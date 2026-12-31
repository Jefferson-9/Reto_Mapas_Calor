const limitar = (v, a, b) => Math.min(b, Math.max(a, v))
const SVG = 'http://www.w3.org/2000/svg'
let consecutivo = 0

/** Solo Chromium (Chrome, Edge, Android) admite filtros SVG en `backdrop-filter`; Safari, Firefox y todo iOS usan el difuminado del CSS. */
export const hayRefraccion = () => /Chrom(e|ium)\//.test(navigator.userAgent) && !window.matchMedia('(prefers-reduced-transparency: reduce)').matches

/**
 * Mapa de desplazamiento de una pieza de vidrio con forma de cápsula: el bisel dobla la luz hacia el centro (más cuanto más
 * cerca del borde) y `zoom` aumenta el interior como una lupa. Rojo = desplazamiento en x, verde = en y.
 */
function mapa(w, h, { borde, fuerza, zoom, densidad }) {
  const lienzo = document.createElement('canvas')
  lienzo.width = w * densidad
  lienzo.height = h * densidad
  const ctx = lienzo.getContext('2d')
  const imagen = ctx.createImageData(lienzo.width, lienzo.height)
  const r = Math.min(w, h) / 2
  const desplazamientos = new Float32Array(lienzo.width * lienzo.height * 2)
  let maximo = 1
  for (let j = 0, k = 0; j < lienzo.height; j += 1) {
    for (let i = 0; i < lienzo.width; i += 1, k += 2) {
      const x = (i + 0.5) / densidad - w / 2
      const y = (j + 0.5) / densidad - h / 2
      const nx = x - limitar(x, r - w / 2, w / 2 - r)
      const ny = y - limitar(y, r - h / 2, h / 2 - r)
      const radio = Math.hypot(nx, ny) || 1e-6
      const t = 1 - limitar((r - radio) / borde, 0, 1)
      const quiebre = fuerza * (1 - Math.sqrt(1 - t * t))
      const dx = x * (1 / zoom - 1) - (nx / radio) * quiebre
      const dy = y * (1 / zoom - 1) - (ny / radio) * quiebre
      desplazamientos[k] = dx
      desplazamientos[k + 1] = dy
      maximo = Math.max(maximo, Math.abs(dx), Math.abs(dy))
    }
  }
  for (let k = 0; k < desplazamientos.length / 2; k += 1) {
    imagen.data[k * 4] = 127.5 + (desplazamientos[k * 2] / maximo) * 127
    imagen.data[k * 4 + 1] = 127.5 + (desplazamientos[k * 2 + 1] / maximo) * 127
    imagen.data[k * 4 + 2] = 128
    imagen.data[k * 4 + 3] = 255
  }
  ctx.putImageData(imagen, 0, 0)
  return { url: lienzo.toDataURL(), escala: 2 * maximo }
}

const baldosas = new Map()

/** Baldosa cuadrada con las cuatro esquinas y un píxel de borde recto: de ella se estira el mapa de cualquier tarjeta con ese radio. */
function baldosa(radio, borde) {
  const clave = `${radio}-${borde}`
  if (baldosas.has(clave)) return baldosas.get(clave)
  const c = Math.ceil(Math.max(radio, borde)) + 1
  const lado = 2 * c + 1
  const lienzo = document.createElement('canvas')
  lienzo.width = lado
  lienzo.height = lado
  const ctx = lienzo.getContext('2d')
  const imagen = ctx.createImageData(lado, lado)
  for (let j = 0, k = 0; j < lado; j += 1) {
    for (let i = 0; i < lado; i += 1, k += 4) {
      const x = i - c
      const y = j - c
      const qx = Math.abs(x) - (c - radio)
      const qy = Math.abs(y) - (c - radio)
      let nx = 0
      let ny = 0
      let fondo = radio - Math.max(qx, qy)
      if (qx > 0 && qy > 0) {
        const largo = Math.hypot(qx, qy)
        fondo = radio - largo
        nx = qx / largo
        ny = qy / largo
      } else if (qx > qy) nx = 1
      else ny = 1
      const t = 1 - limitar(fondo / borde, 0, 1)
      const quiebre = 1 - Math.sqrt(1 - t * t)
      imagen.data[k] = 127.5 - Math.sign(x) * nx * quiebre * 127
      imagen.data[k + 1] = 127.5 - Math.sign(y) * ny * quiebre * 127
      imagen.data[k + 2] = 128
      imagen.data[k + 3] = 255
    }
  }
  ctx.putImageData(imagen, 0, 0)
  baldosas.set(clave, { lienzo, c })
  return baldosas.get(clave)
}

/** Mapa de una tarjeta rectangular: solo dobla la luz en el bisel; el interior queda sin deformar para no estorbar la lectura. */
function mapaTarjeta(w, h, { radio, borde, fuerza }) {
  const { lienzo: b, c } = baldosa(radio, borde)
  const lienzo = document.createElement('canvas')
  lienzo.width = w
  lienzo.height = h
  const ctx = lienzo.getContext('2d')
  ctx.imageSmoothingEnabled = false
  const cx = Math.min(c, w >> 1)
  const cy = Math.min(c, h >> 1)
  const columnas = [[0, cx, 0, cx], [c, 1, cx, w - 2 * cx], [2 * c + 1 - cx, cx, w - cx, cx]]
  const filas = [[0, cy, 0, cy], [c, 1, cy, h - 2 * cy], [2 * c + 1 - cy, cy, h - cy, cy]]
  for (const [sx, sw, dx, dw] of columnas) for (const [sy, sh, dy, dh] of filas) if (dw > 0 && dh > 0) ctx.drawImage(b, sx, sy, sw, sh, dx, dy, dw, dh)
  return { url: lienzo.toDataURL(), escala: 2 * fuerza }
}

// Cada canal se desvía un poco distinto: deja el filo de color propio del vidrio
const canal = (n, fila, escala) =>
  `<feDisplacementMap in="SourceGraphic" in2="m" scale="${escala.toFixed(2)}" xChannelSelector="R" yChannelSelector="G" result="d${n}"/>` +
  `<feColorMatrix in="d${n}" values="${[0, 1, 2].map((f) => (f === fila ? [0, 1, 2, 3, 4].map((c) => (c === f ? 1 : 0)).join(' ') : '0 0 0 0 0')).join(' ')} 0 0 0 1 0" result="c${n}"/>`

// El nivel lo fijan las variables de `styles/glass.css`: al cambiarlas se actualizan todas las piezas sin tocar los filtros
const VIDRIO_ANTES = 'blur(var(--borroso))'
const VIDRIO_DESPUES = 'brightness(var(--vidrio-luz)) saturate(var(--vidrio-viveza))'

/** Aplica refracción real a `elemento`: cápsula, o tarjeta si se da `radio`. Llamar a `medir(w, h)` al crear y cuando cambie de tamaño (px enteros). */
export function crearVidrio(elemento, { borde, fuerza, radio, zoom = 1, dispersion = 0.03, densidad = 1, antes = VIDRIO_ANTES, despues = VIDRIO_DESPUES }) {
  const svg = document.createElementNS(SVG, 'svg')
  svg.setAttribute('aria-hidden', 'true')
  svg.style.cssText = 'position:absolute;width:0;height:0'
  document.body.append(svg)
  let medida = ''
  return {
    medir(ancho, alto) {
      const w = Math.round(ancho)
      const h = Math.round(alto)
      if (!w || !h || medida === `${w}x${h}`) return
      medida = `${w}x${h}`
      const { url, escala } = radio ? mapaTarjeta(w, h, { radio, borde, fuerza }) : mapa(w, h, { borde, fuerza, zoom, densidad })
      const id = `vidrio-${(consecutivo += 1)}` // un id nuevo obliga al navegador a releer el filtro
      svg.innerHTML =
        `<filter id="${id}" filterUnits="userSpaceOnUse" x="0" y="0" width="${w}" height="${h}" color-interpolation-filters="sRGB">` +
        `<feImage href="${url}" x="0" y="0" width="${w}" height="${h}" preserveAspectRatio="none" result="m"/>` +
        (dispersion
          ? canal(0, 0, escala * (1 + dispersion)) +
            canal(1, 1, escala) +
            canal(2, 2, escala * (1 - dispersion)) +
            '<feBlend in="c0" in2="c1" mode="screen" result="rg"/><feBlend in="rg" in2="c2" mode="screen"/>'
          : `<feDisplacementMap in="SourceGraphic" in2="m" scale="${escala}" xChannelSelector="R" yChannelSelector="G"/>`) +
        '</filter>'
      elemento.dataset.refracta = ''
      elemento.style.backdropFilter = `${antes} var(--doblez, url(#${id})) ${despues}`.trim()
    },
    destruir() {
      svg.remove()
      elemento.style.backdropFilter = ''
      delete elemento.dataset.refracta
    },
  }
}

// Cualquier cambio en pantalla recalcula la refracción de todas las piezas a la vista, y cuesta según su área
const AREA_MAXIMA = 250_000 // px: por encima (gráficos, tablas, mapa) queda solo el difuminado, donde el borde doblado apenas se nota
const REPOSO_MS = 140

let finDesplazamiento = 0
/** Mientras algo se desplaza la refracción se pausa (`data-desplaza`, ver `styles/glass.css`): en movimiento no se distingue y el cuadro tarda la quinta parte. */
function alDesplazar() {
  clearTimeout(finDesplazamiento)
  document.documentElement.dataset.desplaza = ''
  finDesplazamiento = setTimeout(() => delete document.documentElement.dataset.desplaza, REPOSO_MS)
}

/** Refracción de una pieza de vidrio (tarjeta, barra superior, menú o ventana), en una sola pasada: separar los colores (`dispersion`) duplica el tiempo por cuadro al desplazarse. Solo en pantallas de escritorio: en teléfonos queda el difuminado del CSS, más ligero. */
export function instalarVidrio(el) {
  if (!hayRefraccion() || !window.matchMedia('(min-width: 768px) and (pointer: fine)').matches) return undefined
  document.addEventListener('scroll', alDesplazar, { capture: true, passive: true }) // el navegador ignora los registros repetidos
  let vidrio = null
  let espera = 0
  const ajustar = () => {
    const w = el.offsetWidth
    const h = el.offsetHeight
    if (!w || !h) return
    if (w * h > AREA_MAXIMA) {
      vidrio?.destruir()
      vidrio = null
      return
    }
    if (!vidrio) {
      const estilo = getComputedStyle(el)
      vidrio = crearVidrio(el, { radio: Math.min(40, Math.round(parseFloat(estilo.borderTopLeftRadius)) || 22), borde: 26, fuerza: 34, dispersion: 0 })
    }
    vidrio.medir(w, h)
  }
  const observador = new ResizeObserver(() => {
    clearTimeout(espera)
    if (vidrio) espera = setTimeout(ajustar, 60)
    else ajustar()
  })
  observador.observe(el)
  return () => {
    observador.disconnect()
    clearTimeout(espera)
    vidrio?.destruir()
  }
}
