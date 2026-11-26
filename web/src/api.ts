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

/** Calls the FastAPI server. Throws an Error with the server's message on failure. */
export async function fetchCarbCoverage(request: CarbCoverageRequest): Promise<CarbCoverageResult> {
  let response: Response
  try {
    response = await fetch('/api/carb-coverage', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(request),
    })
  } catch {
    throw new Error('Could not reach the server. Is the API running on port 8000?')
  }

  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const detail = body?.detail
    // Our own validation errors are strings; FastAPI's schema errors are a list.
    throw new Error(typeof detail === 'string' ? detail : `The server returned ${response.status}.`)
  }
  return response.json()
}

export type HistoryEntry = CarbCoverageRequest &
  CarbCoverageResult & {
    id: number
    created_at: string
  }

export async function fetchHistory(): Promise<HistoryEntry[]> {
  const response = await fetch('/api/history')
  if (!response.ok) throw new Error(`Could not load history (${response.status}).`)
  return response.json()
}
