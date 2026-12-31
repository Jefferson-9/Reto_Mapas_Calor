import { act, fireEvent, render, screen } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import { SiluetaPagina } from '../components/feedback/Siluetas'
import { AppShell } from '../components/layout/AppShell'
import { AuthProvider, useAuth } from '../context/AuthContext'
import Login from '../pages/Login'

vi.mock('../api/client', async (original) => ({
  ...(await original()),
  restaurarSesion: vi.fn().mockResolvedValue({ access: 't', usuario: { id: 7, permisos: [] } }),
  api: { get: vi.fn().mockRejectedValue(new Error('sin datos')), post: vi.fn().mockResolvedValue({ access: 't', usuario: { id: 8, permisos: [] } }), patch: vi.fn() },
}))
// Aquí solo interesa a dónde lleva el armazón, no sus barras
vi.mock('../components/layout/TopGlassBar', () => ({ TopGlassBar: () => null }))
vi.mock('../components/layout/Navegacion', () => ({ FloatingSidebar: () => null, MobileTabBar: () => null }))
vi.mock('../components/offline/Conexion', () => ({ CapaOffline: () => null }))

function Ajustes() {
  const { logout } = useAuth()
  return <button onClick={() => logout()}>Salir</button>
}

describe('inicio de sesión', () => {
  it('siempre lleva al resumen, aunque la sesión anterior terminara en otra página', async () => {
    window.scrollTo = vi.fn()
    const router = createMemoryRouter(
      [
        { path: '/login', element: <Login /> },
        { element: <AppShell />, children: [{ path: '/perfil', element: <Ajustes /> }, { path: '/panel', element: <p>Resumen</p> }] },
      ],
      { initialEntries: ['/perfil'] },
    )
    render(
      <AuthProvider>
        <RouterProvider router={router} />
      </AuthProvider>,
    )
    const salir = await screen.findByText('Salir')
    await act(async () => fireEvent.click(salir))
    fireEvent.change(await screen.findByLabelText('Usuario'), { target: { value: 'otra' } })
    fireEvent.change(document.querySelector('input[type=password]'), { target: { value: 'clave' } })
    fireEvent.click(screen.getByRole('button', { name: 'Iniciar sesión' }))
    expect(await screen.findByText('Resumen')).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/panel')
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
