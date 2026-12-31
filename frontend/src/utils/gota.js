import { crearVidrio, hayRefraccion } from './vidrio'

const limitar = (v, a, b) => Math.min(b, Math.max(a, v))
const UMBRAL_ARRASTRE = 6 // px antes de tratar la pulsación como deslizamiento
const BORDE_SCROLL = 44 // px cerca del extremo donde la lista avanza sola al deslizar

/**
 * Gota de vidrio de una barra de navegación (estilo iOS): viaja entre secciones con un resorte, se agranda y sale de la
 * barra mientras se mueve, y sigue al dedo o al cursor al deslizar. Trabaja directo sobre el DOM en requestAnimationFrame
 * para no renderizar React en cada cuadro.
 *
 * `barra` contiene `lista` (un <li> por sección, todos del mismo tamaño), `gota` (una copia del contenido de cada sección),
 * `fondo` (el vidrio de la barra) y `lente` (el vidrio de la gota levantada). Donde el navegador refracta, la lente aumenta los
 * íconos reales que tiene debajo y la gota solo se ve en reposo; en los demás, la gota levantada muestra sus copias ampliadas.
 * `reposo` y `alzada` son [largo, ancho] respecto al eje de la barra. `eventos()` devuelve { alElegir, alSobre, alSalir, alPresionar }.
 */
export function crearGota({ barra, lista, gota, fondo, lente, vertical, reposo, alzada, aumento, reducido, eventos }) {
  const copias = [...gota.children]
  const originales = [...lista.children].map((li) => li.querySelector('[data-gota]'))
  const n = copias.length
  const crecido = Array(n).fill(0)
  const real = hayRefraccion()
  const [anchoLente, altoLente] = vertical ? [alzada[1], alzada[0]] : alzada
  const vidrioFondo = real && crearVidrio(fondo, { borde: 24, fuerza: 42, antes: vertical ? 'blur(0.6px)' : 'blur(2px)', despues: 'saturate(1.12)' })
  const vidrioLente = real && crearVidrio(lente, { borde: 18, fuerza: 9, zoom: aumento, dispersion: 0.022, densidad: 2, despues: 'blur(0.35px) brightness(1.1)' })
  if (real) {
    lente.style.width = `${anchoLente}px`
    lente.style.height = `${altoLente}px`
    vidrioLente.medir(anchoLente, altoLente)
  }
  let paso = 0
  let largoReposo = reposo[0]
  let inicio = 0 // desfase de la lista dentro de la barra
  let grosor = 0
  let ventana = 0
  let activo = -1
  let x = 0
  let v = 0
  let alza = 0
  let vAlza = 0
  let meta = 0
  let pulsada = null // { id, desde }
  let deslizando = false
  let suprimirClic = false
  let puntero = 0 // posición del puntero sobre el eje, relativa a la lista visible
  let cursor = false
  let cuadro = 0
  let anterior = 0

  const centro = (i) => paso * (i + 0.5)
  const scroll = () => (vertical ? lista.scrollTop : lista.scrollLeft)
  const indiceEn = (p) => limitar(Math.floor(p / paso), 0, n - 1)
  const medir = () => {
    paso = (vertical ? lista.scrollHeight : lista.scrollWidth) / n
    ventana = vertical ? lista.clientHeight : lista.clientWidth
    inicio = vertical ? lista.offsetTop : lista.offsetLeft
    if (!vertical) copias.forEach((c) => (c.style.maxWidth = `${paso}px`))
    // En reposo la gota abarca el nombre más largo, para que sus bordes redondeados no lo corten
    largoReposo = Math.max(reposo[0], ...copias.map((c) => (vertical ? c.offsetHeight : c.offsetWidth) + 14))
    grosor = vertical ? barra.clientWidth : barra.clientHeight
  }
  const ubicar = (e) => {
    const r = lista.getBoundingClientRect()
    puntero = vertical ? e.clientY - r.top : e.clientX - r.left
    return Math.abs(vertical ? e.clientX - (r.left + r.right) / 2 : e.clientY - (r.top + r.bottom) / 2)
  }
  /** Más allá del primer o último elemento la gota ofrece resistencia en lugar de detenerse en seco. */
  const conResistencia = (p) => {
    const a = centro(0)
    const z = centro(n - 1)
    return p < a ? a - (a - p) * 0.25 : p > z ? z + (p - z) * 0.25 : p
  }

  function despertar() {
    if (cuadro || !n) return
    medir()
    anterior = performance.now()
    cuadro = requestAnimationFrame(dibujar)
  }

  function dibujar(ahora) {
    const dt = limitar((ahora - anterior) / 1000, 0, 0.032)
    anterior = ahora
    if (pulsada) {
      if (deslizando) {
        const empuje = puntero < BORDE_SCROLL ? puntero - BORDE_SCROLL : puntero > ventana - BORDE_SCROLL ? puntero - ventana + BORDE_SCROLL : 0
        if (empuje) lista[vertical ? 'scrollTop' : 'scrollLeft'] += limitar(empuje, -BORDE_SCROLL, BORDE_SCROLL) * dt * 9
      }
      meta = conResistencia(puntero + scroll())
    }
    if (reducido) {
      x = meta
      v = alza = vAlza = 0
    } else {
      const w = pulsada ? 34 : 17
      const z = pulsada ? 0.95 : 0.78
      const d = dt / 4
      for (let k = 0; k < 4; k += 1) {
        v += (w * w * (meta - x) - 2 * z * w * v) * d
        x += v * d
        const destino = pulsada || Math.abs(meta - x) > 10 ? 1 : 0
        vAlza += (400 * (destino - alza) - 24.8 * vAlza) * d
        alza += vAlza * d
      }
    }
    const q = limitar(alza, 0, 1)
    const estirado = limitar(Math.abs(v) / 3200, 0, 0.28)
    const largo = (largoReposo + (alzada[0] - largoReposo) * alza) * (1 + estirado)
    const ancho = (reposo[1] + (alzada[1] - reposo[1]) * alza) * (1 - estirado * 0.45)
    const [w, h] = vertical ? [ancho, largo] : [largo, ancho]
    const eje = inicio + x - scroll()
    const [cx, cy] = vertical ? [grosor / 2, eje] : [eje, grosor / 2]
    const zoom = 1 + (aumento - 1) * q
    const visible = activo < 0 && !pulsada ? 0 : pulsada ? 1 : limitar(Math.min(x - scroll(), scroll() + ventana - x) / 16, 0, 1)
    gota.style.width = `${w}px`
    gota.style.height = `${h}px`
    gota.style.transform = `translate(${cx - w / 2}px, ${cy - h / 2}px)`
    gota.style.opacity = real ? visible * (1 - limitar(q * 2.2, 0, 1)) : visible
    gota.style.setProperty('--alza', q)
    if (real) {
      // Posición entera y sin `will-change`: con capas propias o medios píxeles Chromium descarta la refracción
      lente.style.left = `${Math.round(cx - anchoLente / 2)}px`
      lente.style.top = `${Math.round(cy - altoLente / 2)}px`
      const [sx, sy] = [w / anchoLente, h / altoLente]
      lente.style.transform = Math.abs(sx - 1) + Math.abs(sy - 1) < 0.01 ? 'none' : `scale(${sx.toFixed(3)}, ${sy.toFixed(3)})`
      lente.style.opacity = visible * limitar(q * 3, 0, 1)
    }

    const sobre = cursor && !pulsada && !reducido ? puntero + scroll() : null
    let vivo = Boolean(pulsada) || Math.abs(meta - x) > 0.1 || Math.abs(v) > 1 || Math.abs(alza) > 0.002 || Math.abs(vAlza) > 0.02
    for (let i = 0; i < n; i += 1) {
      const d = centro(i) - x
      const objetivo = sobre == null ? 0 : limitar(1 - Math.abs(centro(i) - sobre) / paso, 0, 1)
      crecido[i] += (objetivo - crecido[i]) * Math.min(1, dt * 16)
      if (Math.abs(objetivo - crecido[i]) > 0.004) vivo = true
      const s = 1 + 0.24 * crecido[i]
      const desvio = d * zoom
      copias[i].style.transform = `translate(-50%, -50%) translate(${vertical ? 0 : desvio}px, ${vertical ? desvio : 0}px) scale(${zoom * s})`
      copias[i].style.opacity = Math.abs(d) < paso / 2 ? 1 : q // los vecinos solo se ven a través del vidrio levantado
      originales[i].style.transform = `scale(${s})`
      originales[i].style.opacity = visible ? limitar((Math.abs(d) - largo / 2 + 8) / 12, Math.max(1 - visible, real ? q : 0), 1) : 1
    }
    cuadro = vivo ? requestAnimationFrame(dibujar) : 0
  }

  const presionar = (e) => {
    suprimirClic = false
    if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || !lista.contains(e.target)) return
    medir()
    ubicar(e)
    if (activo < 0 && !pulsada) x = conResistencia(puntero + scroll())
    pulsada = { id: e.pointerId, desde: puntero }
    deslizando = false
    despertar()
  }
  const mover = (e) => {
    if (pulsada) {
      if (e.pointerId !== pulsada.id) return
      ubicar(e)
      if (!deslizando && Math.abs(puntero - pulsada.desde) > UMBRAL_ARRASTRE) {
        deslizando = true
        eventos().alPresionar?.()
        barra.setPointerCapture?.(e.pointerId)
      }
    } else if (e.pointerType === 'mouse') {
      const cruce = ubicar(e)
      cursor = true
      medir()
      const p = puntero + scroll()
      const i = indiceEn(p)
      eventos().alSobre?.(i, Math.abs(p - centro(i)) < 18 && cruce < 24)
    }
    despertar()
  }
  const soltar = (e) => {
    if (!pulsada || e.pointerId !== pulsada.id) return
    const i = indiceEn(puntero + scroll())
    const eligio = deslizando && e.type === 'pointerup'
    // Sin deslizar, el propio enlace o botón navega con su clic; aquí solo se adelanta la gota
    meta = e.type === 'pointerup' ? centro(i) : centro(Math.max(activo, 0))
    pulsada = null
    deslizando = false
    if (eligio) {
      suprimirClic = true
      eventos().alElegir(i)
    }
    despertar()
  }
  const clic = (e) => {
    if (!suprimirClic) return
    suprimirClic = false
    e.preventDefault()
    e.stopPropagation()
  }
  const salir = (e) => {
    cursor = false
    eventos().alSalir?.(e)
    despertar()
  }
  const menuContextual = (e) => pulsada && e.preventDefault() // pulsación larga táctil sobre un enlace

  const escuchas = [
    [barra, 'pointerdown', presionar],
    [barra, 'pointermove', mover],
    [barra, 'pointerleave', salir],
    [barra, 'click', clic, true],
    [barra, 'contextmenu', menuContextual],
    [window, 'pointerup', soltar],
    [window, 'pointercancel', soltar],
    [lista, 'scroll', despertar],
  ]
  escuchas.forEach(([el, tipo, fn, captura]) => el.addEventListener(tipo, fn, captura))
  const observador = new ResizeObserver(() => {
    medir()
    if (real) vidrioFondo.medir(fondo.offsetWidth, fondo.offsetHeight)
    if (activo >= 0 && !pulsada) x = meta = centro(activo)
    despertar()
  })
  observador.observe(barra)

  return {
    /** Lleva la gota a la sección indicada; -1 la oculta. La primera vez aparece en su sitio, sin viajar. */
    fijar(i) {
      const primera = activo < 0
      activo = i
      if (i >= 0) {
        medir()
        meta = centro(i)
        if (primera && !pulsada) x = meta
      }
      despertar()
    },
    destruir() {
      cancelAnimationFrame(cuadro)
      observador.disconnect()
      if (real) {
        vidrioFondo.destruir()
        vidrioLente.destruir()
      }
      escuchas.forEach(([el, tipo, fn, captura]) => el.removeEventListener(tipo, fn, captura))
    },
  }
}
