import { useCallback, useEffect, useState } from 'react'
import { fetchSession, logout } from './api'
import Calculator from './Calculator'
import Login from './Login'

type State =
  | { kind: 'checking' }
  | { kind: 'error'; message: string }
  | { kind: 'signed-out' }
  | { kind: 'signed-in'; passwordRequired: boolean }

export default function App() {
  const [state, setState] = useState<State>({ kind: 'checking' })

  useEffect(() => {
    let current = true
    fetchSession().then(
      (s) => {
        if (!current) return
        setState(s.authenticated ? { kind: 'signed-in', passwordRequired: s.password_required } : { kind: 'signed-out' })
      },
      (err) => {
        if (current) setState({ kind: 'error', message: err instanceof Error ? err.message : String(err) })
      },
    )
    return () => {
      current = false
    }
  }, [])

  const signedOut = useCallback(() => setState({ kind: 'signed-out' }), [])
  const signOut = useCallback(() => {
    logout().finally(signedOut)
  }, [signedOut])

  switch (state.kind) {
    case 'checking':
      return null
    case 'error':
      return (
        <div className="page">
          <div role="alert" className="card error">
            {state.message}
          </div>
        </div>
      )
    case 'signed-out':
      return <Login onSignedIn={() => setState({ kind: 'signed-in', passwordRequired: true })} />
    case 'signed-in':
      return (
        <Calculator
          onSignedOut={signedOut}
          onSignOut={state.passwordRequired ? signOut : undefined}
        />
      )
  }
}
