import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import Calculator from './Calculator'

// Arbitrary test values, not treatment settings.
const VALUES: Record<string, string> = {
  Carbs: '60',
  'Rapid-acting dose': '4',
  'Time since that dose': '90',
  'Carbs eaten with it': '45',
  'Insulin-to-carb ratio': '10',
  'Fraction of the previous dose still active': '0.25',
}

async function fillAll(user: ReturnType<typeof userEvent.setup>) {
  for (const [label, value] of Object.entries(VALUES)) {
    await user.type(screen.getByLabelText(label), value)
  }
}

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

/** Answers POST /api/carb-coverage with the given response, and GET /api/history with `historyRows`. */
function mockFetch(status: number, body: unknown, historyRows: unknown[] = []) {
  const fetchMock = vi.fn(async (url: string) =>
    url === '/api/history' ? json(200, historyRows) : json(status, body),
  )
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

const calculateCalls = (fetchMock: ReturnType<typeof mockFetch>) =>
  fetchMock.mock.calls.filter(([url]) => url === '/api/carb-coverage') as unknown as [string, RequestInit][]

afterEach(() => vi.unstubAllGlobals())

describe('Calculator', () => {
  it('starts with every field empty', () => {
    mockFetch(200, {})
    render(<Calculator onSignedOut={vi.fn()} />)
    for (const input of screen.getAllByRole('spinbutton')) {
      expect(input).toHaveValue(null)
    }
  })

  it('sends the values as numbers and shows the two results separately', async () => {
    const fetchMock = mockFetch(200, {
      carb_coverage_units: 6,
      estimated_iob_units: 1,
      previous_meal_carbs_g: 45,
    })
    const user = userEvent.setup()
    render(<Calculator onSignedOut={vi.fn()} />)

    await fillAll(user)
    await user.click(screen.getByRole('button', { name: 'Calculate' }))

    expect(JSON.parse(calculateCalls(fetchMock)[0][1].body as string)).toEqual({
      current_meal_carbs_g: 60,
      previous_dose_units: 4,
      elapsed_minutes_since_previous_dose: 90,
      previous_meal_carbs_g: 45,
      carbs_per_unit: 10,
      fraction_still_active: 0.25,
    })
    expect(await screen.findByText('6.00')).toBeInTheDocument()
    expect(screen.getByText('1.00')).toBeInTheDocument()
    expect(screen.getByText(/not a recommended dose/)).toBeInTheDocument()
  })

  it('does not call the server when a field is empty', async () => {
    const fetchMock = mockFetch(200, {})
    const user = userEvent.setup()
    render(<Calculator onSignedOut={vi.fn()} />)

    await user.click(screen.getByRole('button', { name: 'Calculate' }))

    expect(calculateCalls(fetchMock)).toHaveLength(0)
    expect(screen.getByRole('alert')).toHaveTextContent('Fill in every field')
  })

  it("shows the server's validation message", async () => {
    mockFetch(422, { detail: 'carbs_per_unit must be positive, got 0' })
    const user = userEvent.setup()
    render(<Calculator onSignedOut={vi.fn()} />)

    await fillAll(user)
    await user.click(screen.getByRole('button', { name: 'Calculate' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('carbs_per_unit must be positive')
  })

  it('shows saved history and reloads it after a calculation', async () => {
    const row = {
      id: 1,
      created_at: '2026-01-02T03:04:05+00:00',
      current_meal_carbs_g: 60,
      previous_dose_units: 4,
      elapsed_minutes_since_previous_dose: 90,
      previous_meal_carbs_g: 45,
      carbs_per_unit: 10,
      fraction_still_active: 0.25,
      carb_coverage_units: 6,
      estimated_iob_units: 1,
    }
    const fetchMock = mockFetch(200, { carb_coverage_units: 6, estimated_iob_units: 1, previous_meal_carbs_g: 45 }, [row])
    const user = userEvent.setup()
    render(<Calculator onSignedOut={vi.fn()} />)

    const table = await screen.findByRole('table')
    expect(table).toHaveTextContent('60 g')
    expect(table).toHaveTextContent('6.00 u')

    await fillAll(user)
    await user.click(screen.getByRole('button', { name: 'Calculate' }))
    await screen.findByText('6.00')

    const historyCalls = fetchMock.mock.calls.filter(([url]) => url === '/api/history')
    expect(historyCalls).toHaveLength(2)
  })

  it('says when there is no history yet', async () => {
    mockFetch(200, {})
    render(<Calculator onSignedOut={vi.fn()} />)

    expect(await screen.findByText(/No calculations yet/)).toBeInTheDocument()
  })
})
