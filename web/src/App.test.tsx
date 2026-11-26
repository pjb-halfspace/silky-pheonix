import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'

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

function mockFetch(status: number, body: unknown) {
  const fetchMock = vi.fn().mockResolvedValue(
    new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } }),
  )
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

afterEach(() => vi.unstubAllGlobals())

describe('App', () => {
  it('starts with every field empty', () => {
    render(<App />)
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
    render(<App />)

    await fillAll(user)
    await user.click(screen.getByRole('button', { name: 'Calculate' }))

    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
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
    render(<App />)

    await user.click(screen.getByRole('button', { name: 'Calculate' }))

    expect(fetchMock).not.toHaveBeenCalled()
    expect(screen.getByRole('alert')).toHaveTextContent('Fill in every field')
  })

  it("shows the server's validation message", async () => {
    mockFetch(422, { detail: 'carbs_per_unit must be positive, got 0' })
    const user = userEvent.setup()
    render(<App />)

    await fillAll(user)
    await user.click(screen.getByRole('button', { name: 'Calculate' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('carbs_per_unit must be positive')
  })
})
