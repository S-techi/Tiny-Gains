import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import AuthLayout from '../components/AuthLayout.jsx'
import { useAuth } from '../context/AuthContext.jsx'

function FieldError({ message }) {
  if (!message) return null
  return (
    <div className="tg-error" role="alert">
      <i className="bi bi-exclamation-circle" aria-hidden="true"></i> {message}
    </div>
  )
}

function Signup() {
  const { register } = useAuth()
  const navigate = useNavigate()

  const [form, setForm] = useState({ name: '', email: '', password: '', confirm: '' })
  const [errors, setErrors] = useState({})
  const [formError, setFormError] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  function handleChange(event) {
    setForm({ ...form, [event.target.name]: event.target.value })
  }

  function validate() {
    const found = {}
    if (!form.name.trim()) found.name = 'Please tell us your name.'
    if (!form.email.trim()) found.email = 'Please enter your email.'
    if (form.password.length < 8) found.password = 'Please use at least 8 characters.'
    if (form.confirm !== form.password) found.confirm = 'The two passwords do not match.'
    return found
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setFormError('')

    const found = validate()
    setErrors(found)
    if (Object.keys(found).length > 0) return

    setSubmitting(true)
    try {
      await register({
        name: form.name.trim(),
        email: form.email.trim(),
        password: form.password,
      })
      navigate('/today', { replace: true })
    } catch (err) {
      const fields = err.data?.fields || {}
      setErrors({
        name: fields.name?.[0],
        email: fields.email?.[0],
        password: fields.password?.[0],
      })
      if (Object.keys(fields).length === 0) setFormError(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  const inputClass = (field) => `form-control tg-input ${errors[field] ? 'tg-input-error' : ''}`

  return (
    <AuthLayout>
      <h1>Start your tiny gains</h1>
      <p className="tg-auth-sub">Create your account. It takes under a minute.</p>

      {formError && (
        <div className="tg-form-error" role="alert">
          <i className="bi bi-exclamation-circle" aria-hidden="true"></i> {formError}
        </div>
      )}

      <form onSubmit={handleSubmit} noValidate>
        <div className="mb-3">
          <label htmlFor="name" className="form-label tg-label">Name</label>
          <input
            id="name"
            name="name"
            type="text"
            autoComplete="name"
            className={inputClass('name')}
            value={form.name}
            onChange={handleChange}
          />
          <FieldError message={errors.name} />
        </div>

        <div className="mb-3">
          <label htmlFor="email" className="form-label tg-label">Email</label>
          <input
            id="email"
            name="email"
            type="email"
            autoComplete="email"
            className={inputClass('email')}
            value={form.email}
            onChange={handleChange}
          />
          <FieldError message={errors.email} />
        </div>

        <div className="mb-3">
          <label htmlFor="password" className="form-label tg-label">Password</label>
          <div className="input-group">
            <input
              id="password"
              name="password"
              type={showPassword ? 'text' : 'password'}
              autoComplete="new-password"
              className={inputClass('password')}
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
          <FieldError message={errors.password} />
        </div>

        <div className="mb-3">
          <label htmlFor="confirm" className="form-label tg-label">Confirm password</label>
          <input
            id="confirm"
            name="confirm"
            type={showPassword ? 'text' : 'password'}
            autoComplete="new-password"
            className={inputClass('confirm')}
            value={form.confirm}
            onChange={handleChange}
          />
          <FieldError message={errors.confirm} />
        </div>

        <button type="submit" className="btn btn-primary w-100" disabled={submitting}>
          {submitting ? 'Creating your account...' : 'Create account'}
        </button>
      </form>

      <p className="tg-auth-switch">
        Already have an account? <Link to="/login">Log in</Link>
      </p>
      <p className="tg-privacy">Your reflections belong only to you.</p>
    </AuthLayout>
  )
}

export default Signup