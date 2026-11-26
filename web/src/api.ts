export type CarbCoverageRequest = {
  current_meal_carbs_g: number
  previous_dose_units: number
  elapsed_minutes_since_previous_dose: number
  previous_meal_carbs_g: number
  carbs_per_unit: number
  fraction_still_active: number
}

export type CarbCoverageResult = {
  carb_coverage_units: number
  estimated_iob_units: number
  previous_meal_carbs_g: number
}

export type HistoryEntry = CarbCoverageRequest &
  CarbCoverageResult & {
    id: number
    created_at: string
  }

/** The server wants the user to sign in (again). */
export class UnauthorizedError extends Error {
  constructor() {
    super('Please sign in again.')
    this.name = 'UnauthorizedError'
  }
}

/** Sends a request to the API and returns its JSON. Throws an Error with the server's message on failure. */
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(path, {
      ...init,
      headers: init?.body ? { 'Content-Type': 'application/json' } : undefined,
    })
  } catch {
    throw new Error('Could not reach the server. Is the API running?')
  }

  if (response.status === 401 && path !== '/api/login') throw new UnauthorizedError()
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const detail = body?.detail
    // Our own errors are strings; FastAPI's schema errors are a list.
    throw new Error(typeof detail === 'string' ? detail : `The server returned ${response.status}.`)
  }
  return response.json()
}

export const fetchCarbCoverage = (body: CarbCoverageRequest) =>
  request<CarbCoverageResult>('/api/carb-coverage', { method: 'POST', body: JSON.stringify(body) })

export const fetchHistory = () => request<HistoryEntry[]>('/api/history')

export type SessionStatus = { authenticated: boolean; password_required: boolean }

export const fetchSession = () => request<SessionStatus>('/api/session')

export const login = (password: string) =>
  request<SessionStatus>('/api/login', { method: 'POST', body: JSON.stringify({ password }) })

export const logout = () => request<SessionStatus>('/api/logout', { method: 'POST' })
