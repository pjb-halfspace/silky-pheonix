import { useCallback, useEffect, useState, type FormEvent } from 'react'
import {
  fetchCarbCoverage,
  fetchHistory,
  UnauthorizedError,
  type CarbCoverageRequest,
  type CarbCoverageResult,
  type HistoryEntry,
} from './api'
import History from './History'

type FieldName = keyof CarbCoverageRequest

type Field = { name: FieldName; label: string; unit: string; hint?: string; step?: string }

const SECTIONS: { title: string; fields: Field[] }[] = [
  {
    title: 'This meal',
    fields: [{ name: 'current_meal_carbs_g', label: 'Carbs', unit: 'g' }],
  },
  {
    title: 'Previous dose',
    fields: [
      { name: 'previous_dose_units', label: 'Rapid-acting dose', unit: 'units', step: '0.1' },
      { name: 'elapsed_minutes_since_previous_dose', label: 'Time since that dose', unit: 'min' },
      {
        name: 'previous_meal_carbs_g',
        label: 'Carbs eaten with it',
        unit: 'g',
        hint: 'Shown as context only. Not used in either calculation.',
      },
    ],
  },
  {
    title: 'Your prescribed settings',
    fields: [
      { name: 'carbs_per_unit', label: 'Insulin-to-carb ratio', unit: 'g / unit', step: '0.1' },
      {
        name: 'fraction_still_active',
        label: 'Fraction of the previous dose still active',
        unit: '0 to 1',
        step: '0.01',
        hint: "Read this from your bolus calculator's insulin action model.",
      },
    ],
  },
]

const EMPTY = Object.fromEntries(
  SECTIONS.flatMap((s) => s.fields).map((f) => [f.name, '']),
) as Record<FieldName, string>

const format = (value: number) => value.toFixed(2)

type Props = {
  /** Called when the server says the session is no longer valid. */
  onSignedOut: () => void
  /** Shown as a "Sign out" button when the server uses a password. */
  onSignOut?: () => void
}

export default function Calculator({ onSignedOut, onSignOut }: Props) {
  const [values, setValues] = useState(EMPTY)
  const [result, setResult] = useState<CarbCoverageResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [history, setHistory] = useState<HistoryEntry[] | null>(null)
  const [historyError, setHistoryError] = useState<string | null>(null)

  const loadHistory = useCallback(
    (isCurrent: () => boolean = () => true) => {
      fetchHistory().then(
        (rows) => {
          if (!isCurrent()) return
          setHistory(rows)
          setHistoryError(null)
        },
        (err) => {
          if (!isCurrent()) return
          if (err instanceof UnauthorizedError) onSignedOut()
          else setHistoryError(err instanceof Error ? err.message : String(err))
        },
      )
    },
    [onSignedOut],
  )

  useEffect(() => {
    let current = true
    loadHistory(() => current)
    return () => {
      current = false
    }
  }, [loadHistory])

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)

    const missing = SECTIONS.flatMap((s) => s.fields).filter((f) => values[f.name].trim() === '')
    if (missing.length > 0) {
      setResult(null)
      setError(`Fill in every field. Missing: ${missing.map((f) => f.label.toLowerCase()).join(', ')}.`)
      return
    }

    const request = Object.fromEntries(
      Object.entries(values).map(([name, text]) => [name, Number(text)]),
    ) as CarbCoverageRequest

    setLoading(true)
    try {
      setResult(await fetchCarbCoverage(request))
      loadHistory()
    } catch (err) {
      if (err instanceof UnauthorizedError) return onSignedOut()
      setResult(null)
      setError(err instanceof Error ? err.message : String(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="page">
      <header className="header">
        <div className="topbar">
          <p className="eyebrow">Silky Phoenix</p>
          {onSignOut && (
            <button type="button" className="link-button" onClick={onSignOut}>
              Sign out
            </button>
          )}
        </div>
        <h1>Carb coverage &amp; insulin on board</h1>
        <p className="lede">
          Enter your own prescribed settings. Nothing is filled in for you, and there are no defaults.
        </p>
      </header>

      <div role="note" className="notice">
        <strong>Prototype, not a medical device.</strong> Check anything shown here with your care team
        before you act on it.
      </div>

      <main className="layout">
        <form className="card form" onSubmit={handleSubmit} noValidate>
          {SECTIONS.map((section) => (
            <fieldset key={section.title}>
              <legend>{section.title}</legend>
              {section.fields.map((field) => (
                <div key={field.name} className="field">
                  <label htmlFor={field.name} className="field-label">
                    {field.label}
                  </label>
                  <span className="input-wrap">
                    <input
                      id={field.name}
                      name={field.name}
                      aria-describedby={field.hint ? `${field.name}-hint` : undefined}
                      type="number"
                      inputMode="decimal"
                      min="0"
                      step={field.step ?? '1'}
                      value={values[field.name]}
                      onChange={(e) => setValues({ ...values, [field.name]: e.target.value })}
                    />
                    <span className="unit">{field.unit}</span>
                  </span>
                  {field.hint && (
                    <span id={`${field.name}-hint`} className="hint">
                      {field.hint}
                    </span>
                  )}
                </div>
              ))}
            </fieldset>
          ))}

          <button type="submit" disabled={loading}>
            {loading ? 'Calculating…' : 'Calculate'}
          </button>
        </form>

        <section className="results" aria-live="polite" aria-label="Results">
          {error && (
            <div role="alert" className="card error">
              {error}
            </div>
          )}

          {result ? (
            <>
              <div className="stats">
                <div className="card stat">
                  <p className="stat-label">Carb coverage</p>
                  <p className="stat-value">
                    {format(result.carb_coverage_units)} <span>units</span>
                  </p>
                  <p className="stat-formula">meal carbs ÷ insulin-to-carb ratio</p>
                </div>
                <div className="card stat">
                  <p className="stat-label">Estimated insulin on board</p>
                  <p className="stat-value">
                    {format(result.estimated_iob_units)} <span>units</span>
                  </p>
                  <p className="stat-formula">previous dose × fraction still active</p>
                </div>
              </div>
              <div className="card context">
                <p>
                  Previous meal carbs: <strong>{result.previous_meal_carbs_g} g</strong> (context only)
                </p>
                <p>
                  These are two separate values, not a recommended dose. Insulin on board has not been
                  subtracted from carb coverage.
                </p>
              </div>
            </>
          ) : (
            !error && (
              <div className="card empty">
                <p>Results appear here once you calculate.</p>
              </div>
            )
          )}
        </section>
      </main>

      <History entries={history} error={historyError} />
    </div>
  )
}
