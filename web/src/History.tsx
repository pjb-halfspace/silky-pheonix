import type { HistoryEntry } from './api'

const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })

type Props = { entries: HistoryEntry[] | null; error: string | null }

export default function History({ entries, error }: Props) {
  return (
    <section className="card history" aria-labelledby="history-title">
      <h2 id="history-title">History</h2>
      {error ? (
        <p className="history-note">{error}</p>
      ) : entries === null ? (
        <p className="history-note">Loading…</p>
      ) : entries.length === 0 ? (
        <p className="history-note">No calculations yet. Each one you run is saved here.</p>
      ) : (
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">When</th>
                <th scope="col">Meal carbs</th>
                <th scope="col">Ratio</th>
                <th scope="col">Prev. dose</th>
                <th scope="col">Since dose</th>
                <th scope="col">Still active</th>
                <th scope="col">Carb coverage</th>
                <th scope="col">Est. IOB</th>
              </tr>
            </thead>
            <tbody>
              {entries.map((e) => (
                <tr key={e.id}>
                  <td>{dateFormat.format(new Date(e.created_at))}</td>
                  <td>{e.current_meal_carbs_g} g</td>
                  <td>{e.carbs_per_unit} g/u</td>
                  <td>{e.previous_dose_units} u</td>
                  <td>{e.elapsed_minutes_since_previous_dose} min</td>
                  <td>{e.fraction_still_active}</td>
                  <td className="num-strong">{e.carb_coverage_units.toFixed(2)} u</td>
                  <td className="num-strong">{e.estimated_iob_units.toFixed(2)} u</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
