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

// Cada canal se desvía un poco distinto: deja el filo de color propio del vidrio
const canal = (n, fila, escala) =>
  `<feDisplacementMap in="SourceGraphic" in2="m" scale="${escala.toFixed(2)}" xChannelSelector="R" yChannelSelector="G" result="d${n}"/>` +
  `<feColorMatrix in="d${n}" values="${[0, 1, 2].map((f) => (f === fila ? [0, 1, 2, 3, 4].map((c) => (c === f ? 1 : 0)).join(' ') : '0 0 0 0 0')).join(' ')} 0 0 0 1 0" result="c${n}"/>`

/** Aplica refracción real a `elemento`. Llamar a `medir(w, h)` al crear y cuando cambie de tamaño (px enteros). */
export function crearVidrio(elemento, { borde, fuerza, zoom = 1, dispersion = 0.03, densidad = 1, antes = '', despues = '' }) {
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
      const { url, escala } = mapa(w, h, { borde, fuerza, zoom, densidad })
      const id = `vidrio-${(consecutivo += 1)}` // un id nuevo obliga al navegador a releer el filtro
      svg.innerHTML =
        `<filter id="${id}" filterUnits="userSpaceOnUse" x="0" y="0" width="${w}" height="${h}" color-interpolation-filters="sRGB">` +
        `<feImage href="${url}" x="0" y="0" width="${w}" height="${h}" preserveAspectRatio="none" result="m"/>` +
        canal(0, 0, escala * (1 + dispersion)) +
        canal(1, 1, escala) +
        canal(2, 2, escala * (1 - dispersion)) +
        '<feBlend in="c0" in2="c1" mode="screen" result="rg"/><feBlend in="rg" in2="c2" mode="screen"/></filter>'
      elemento.style.backdropFilter = `${antes} url(#${id}) ${despues}`.trim()
    },
    destruir() {
      svg.remove()
      elemento.style.backdropFilter = ''
    },
  }
}
