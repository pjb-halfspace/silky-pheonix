import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

type Route = (init?: RequestInit) => Response

/** Stubs fetch with one handler per API path. Unknown paths fail the test. */
function mockApi(routes: Record<string, Route>) {
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    const route = routes[url]
    if (!route) throw new Error(`Unexpected request to ${url}`)
    return route(init)
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

afterEach(() => vi.unstubAllGlobals())

describe('App sign-in', () => {
  it('shows the calculator straight away when no password is needed', async () => {
    mockApi({
      '/api/session': () => json(200, { authenticated: true, password_required: false }),
      '/api/history': () => json(200, []),
    })
    render(<App />)

    expect(await screen.findByRole('button', { name: 'Calculate' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Sign out' })).not.toBeInTheDocument()
  })

  it('asks for the password, rejects a wrong one, then signs in', async () => {
    let signedIn = false
    mockApi({
      '/api/session': () => json(200, { authenticated: false, password_required: true }),
      '/api/login': (init) => {
        const { password } = JSON.parse(init!.body as string)
        if (password !== 'right') return json(401, { detail: 'Wrong password.' })
        signedIn = true
        return json(200, { authenticated: true, password_required: true })
      },
      '/api/history': () => (signedIn ? json(200, []) : json(401, { detail: 'Sign in first.' })),
    })
    const user = userEvent.setup()
    render(<App />)

    await user.type(await screen.findByLabelText('Password'), 'wrong')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Wrong password.')

    await user.clear(screen.getByLabelText('Password'))
    await user.type(screen.getByLabelText('Password'), 'right')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(await screen.findByRole('button', { name: 'Calculate' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Sign out' })).toBeInTheDocument()
  })

  it('goes back to sign-in when the session has expired', async () => {
    mockApi({
      '/api/session': () => json(200, { authenticated: true, password_required: true }),
      '/api/history': () => json(401, { detail: 'Sign in first.' }),
    })
    render(<App />)

    expect(await screen.findByLabelText('Password')).toBeInTheDocument()
  })

  it('signs out', async () => {
    mockApi({
      '/api/session': () => json(200, { authenticated: true, password_required: true }),
      '/api/history': () => json(200, []),
      '/api/logout': () => json(200, { authenticated: false, password_required: true }),
    })
    const user = userEvent.setup()
    render(<App />)

    await user.click(await screen.findByRole('button', { name: 'Sign out' }))

    expect(await screen.findByLabelText('Password')).toBeInTheDocument()
  })
})
