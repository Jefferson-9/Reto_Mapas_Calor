import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const patch = vi.fn()
vi.mock('../api/client', () => ({
  api: { get: vi.fn().mockResolvedValue({}), post: vi.fn().mockResolvedValue({}), patch: (...a) => patch(...a) },
  cacheClear: vi.fn(),
  onSesion: () => () => undefined,
  restaurarSesion: vi.fn().mockResolvedValue({ access: 't', usuario: { id: 7, fondo: 'claro', vidrio: 'transparente', permisos: [] } }),
  setAccessToken: vi.fn(),
  ultimoFalloSesion: () => null,
}))

import { SelectorApariencia } from '../components/glass/SelectorApariencia'
import { AuthProvider, useAuth } from '../context/AuthContext'
import { ToastProvider } from '../context/ToastContext'

const nivel = () => document.documentElement.dataset.vidrio
const Pantalla = () => (useAuth().usuario ? <SelectorApariencia /> : null)
const montar = () =>
  render(
    <ToastProvider>
      <AuthProvider>
        <Pantalla />
      </AuthProvider>
    </ToastProvider>,
  )

describe('Apariencia por usuario', () => {
  beforeEach(() => {
    patch.mockReset()
  })

  it('aplica el nivel guardado en la cuenta y guarda el nuevo', async () => {
    patch.mockResolvedValue({})
    montar()
    expect(await screen.findByRole('radio', { name: /Muy transparente/ })).toBeChecked()
    expect(nivel()).toBe('transparente')
    fireEvent.click(screen.getByRole('radio', { name: /Más blanco/ }))
    await waitFor(() => expect(nivel()).toBe('blanco'))
    expect(patch).toHaveBeenCalledWith('/auth/me/', { vidrio: 'blanco' })
  })

  it('el fondo se cambia sin alterar el vidrio elegido', async () => {
    patch.mockResolvedValue({})
    montar()
    expect(await screen.findByRole('radio', { name: /Claro/ })).toBeChecked()
    fireEvent.click(screen.getByRole('radio', { name: /Oscuro/ }))
    await waitFor(() => expect(document.documentElement.dataset.fondo).toBe('oscuro'))
    expect(nivel()).toBe('transparente')
    expect(patch).toHaveBeenCalledWith('/auth/me/', { fondo: 'oscuro' })
  })

  it('el equipo recuerda la apariencia para el próximo inicio', async () => {
    patch.mockResolvedValue({})
    montar()
    fireEvent.click(await screen.findByRole('radio', { name: /Oscuro/ }))
    await waitFor(() => expect(JSON.parse(localStorage.getItem('apariencia'))).toEqual({ fondo: 'oscuro', vidrio: 'transparente' }))
  })

  it('vuelve al nivel anterior y avisa si no se pudo guardar', async () => {
    patch.mockRejectedValue(new Error('Sin conexión.'))
    montar()
    fireEvent.click(await screen.findByRole('radio', { name: /Más blanco/ }))
    expect(await screen.findByText(/No se guardó la apariencia/)).toBeInTheDocument()
    expect(nivel()).toBe('transparente')
  })
})
