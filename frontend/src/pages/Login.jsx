import { useState } from 'react'
import { useAuth } from '../auth.jsx'
import { go } from '../App.jsx'

export default function Login({ next }) {
  const { login, register } = useAuth()
  const [mode, setMode] = useState('signin')
  const [form, setForm] = useState({ email: '', name: '', password: '' })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const field = (k) => ({ value: form[k], onChange: (e) => setForm({ ...form, [k]: e.target.value }) })

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      if (mode === 'signin') {
        await login({ email: form.email, password: form.password })
      } else {
        await register({ email: form.email, name: form.name, password: form.password })
      }
      go(next || 'design')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="page">
      <form className="panel" style={{ maxWidth: 420, margin: '0 auto' }} onSubmit={submit}>
        <h2 className="step-title">{mode === 'signin' ? 'Sign in' : 'Create an account'}</h2>
        <div className="chips" style={{ marginBottom: 16 }}>
          <button type="button" className={`chip ${mode === 'signin' ? 'on' : ''}`} onClick={() => setMode('signin')}>
            Sign in
          </button>
          <button type="button" className={`chip ${mode === 'register' ? 'on' : ''}`} onClick={() => setMode('register')}>
            Create account
          </button>
        </div>
        {mode === 'register' && (
          <label>
            Full name
            <input required {...field('name')} />
          </label>
        )}
        <label>
          Email
          <input required type="email" {...field('email')} />
        </label>
        <label>
          Password
          <input required type="password" minLength={8} {...field('password')} />
        </label>
        {error && <p className="error">{error}</p>}
        <button className="btn primary wide" disabled={busy}>
          {busy ? 'Please wait…' : mode === 'signin' ? 'Sign in' : 'Create account'}
        </button>
      </form>
    </div>
  )
}
