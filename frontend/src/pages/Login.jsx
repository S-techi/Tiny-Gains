import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import AuthLayout from '../components/AuthLayout.jsx'
import { useAuth } from '../context/AuthContext.jsx'

function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const cameFrom = location.state?.from?.pathname || '/today'

  const [form, setForm] = useState({ email: '', password: '' })
  const [error, setError] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  function handleChange(event) {
    setForm({ ...form, [event.target.name]: event.target.value })
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')

    if (!form.email.trim() || !form.password) {
      setError('Please enter your email and password.')
      return
    }

    setSubmitting(true)
    try {
      await login({ email: form.email.trim(), password: form.password })
      navigate(cameFrom, { replace: true })
    } catch (err) {
      setError(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout>
      <h1>Welcome back</h1>
      <p className="tg-auth-sub">Log in to continue your week.</p>

      {error && (
        <div className="tg-form-error" role="alert">
          <i className="bi bi-exclamation-circle" aria-hidden="true"></i> {error}
        </div>
      )}

      <form onSubmit={handleSubmit} noValidate>
        <div className="mb-3">
          <label htmlFor="email" className="form-label tg-label">Email</label>
          <input
            id="email"
            name="email"
            type="email"
            autoComplete="email"
            className="form-control tg-input"
            value={form.email}
            onChange={handleChange}
          />
        </div>

        <div className="mb-3">
          <label htmlFor="password" className="form-label tg-label">Password</label>
          <div className="input-group">
            <input
              id="password"
              name="password"
              type={showPassword ? 'text' : 'password'}
              autoComplete="current-password"
              className="form-control tg-input"
              value={form.password}
              onChange={handleChange}
            />
            <button
              type="button"
              className="tg-password-toggle"
              onClick={() => setShowPassword(!showPassword)}
              aria-label={showPassword ? 'Hide password' : 'Show password'}
            >
              <i className={`bi ${showPassword ? 'bi-eye-slash' : 'bi-eye'}`} aria-hidden="true"></i>
            </button>
          </div>
        </div>

        <button type="submit" className="btn btn-primary w-100" disabled={submitting}>
          {submitting ? 'Logging in...' : 'Log in'}
        </button>
      </form>

      <p className="tg-auth-switch">
        New here? <Link to="/signup">Create an account</Link>
      </p>
      <p className="tg-privacy">Your reflections belong only to you.</p>
    </AuthLayout>
  )
}

export default Login