// Pone el fondo y el vidrio de la última sesión de este equipo antes de pintar la página; los guarda y borra AuthContext.
// Va en un archivo aparte porque la política de seguridad (CSP) no admite scripts dentro del HTML.
try {
  const { fondo, vidrio } = JSON.parse(localStorage.getItem('apariencia')) || {}
  if (location.pathname !== '/login') {
    if (['oscuro', 'claro'].includes(fondo)) document.documentElement.dataset.fondo = fondo
    if (['transparente', 'blanco'].includes(vidrio)) document.documentElement.dataset.vidrio = vidrio
  }
} catch {
  // Sin almacenamiento disponible o con un valor dañado: queda el equilibrado del HTML
}
