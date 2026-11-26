import { useState, type FormEvent } from 'react'
import { login } from './api'

export default function Login({ onSignedIn }: { onSignedIn: () => void }) {
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    setLoading(true)
    try {
      await login(password)
      onSignedIn()
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
      setLoading(false)
    }
  }

  return (
    <div className="page login-page">
      <form className="card login" onSubmit={handleSubmit}>
        <p className="eyebrow">Silky Phoenix</p>
        <h1>Sign in</h1>
        <div className="field">
          <label htmlFor="password" className="field-label">
            Password
          </label>
          <span className="input-wrap">
            <input
              id="password"
              type="password"
              autoComplete="current-password"
              autoFocus
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </span>
        </div>
        {error && (
          <p role="alert" className="login-error">
            {error}
          </p>
        )}
        <button type="submit" disabled={loading || password === ''}>
          {loading ? 'Signing in…' : 'Sign in'}
        </button>
      </form>
    </div>
  )
}
