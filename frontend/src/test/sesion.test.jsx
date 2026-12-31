import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import { SiluetaPagina } from '../components/feedback/Siluetas'
import { AppShell } from '../components/layout/AppShell'
import { AuthProvider, useAuth } from '../context/AuthContext'

vi.mock('../api/client', async (original) => ({
  ...(await original()),
  restaurarSesion: vi.fn().mockResolvedValue({ access: 't', usuario: { id: 7, permisos: [] } }),
  api: { get: vi.fn().mockRejectedValue(new Error('sin datos')), post: vi.fn().mockResolvedValue({}), patch: vi.fn() },
}))
// Aquí solo interesa a dónde lleva el armazón, no sus barras
vi.mock('../components/layout/TopGlassBar', () => ({ TopGlassBar: () => null }))
vi.mock('../components/layout/Navegacion', () => ({ FloatingSidebar: () => null, MobileTabBar: () => null }))
vi.mock('../components/offline/Conexion', () => ({ CapaOffline: () => null }))

function Ajustes() {
  const { logout } = useAuth()
  return <button onClick={() => logout()}>Salir</button>
}

describe('cierre de sesión', () => {
  it('quien cierra su sesión no vuelve a la página donde estaba', async () => {
    window.scrollTo = vi.fn()
    const router = createMemoryRouter(
      [{ element: <AppShell />, children: [{ path: '/perfil', element: <Ajustes /> }] }, { path: '/login', element: <p>Entrar</p> }],
      { initialEntries: ['/perfil'] },
    )
    render(
      <AuthProvider>
        <RouterProvider router={router} />
      </AuthProvider>,
    )
    const salir = await screen.findByText('Salir')
    await act(async () => fireEvent.click(salir))
    await waitFor(() => expect(router.state.location.pathname).toBe('/login'))
    expect(router.state.location.state).toBeNull()
  })
})

describe('siluetas de carga', () => {
  it('cada página anuncia que carga con su propia distribución', () => {
    const { container, rerender } = render(<SiluetaPagina ruta="/panel" />)
    expect(container.firstChild).toHaveAttribute('aria-busy', 'true')
    const panel = container.innerHTML
    rerender(<SiluetaPagina ruta="/mapa" />)
    expect(container.innerHTML).not.toBe(panel)
  })
})
