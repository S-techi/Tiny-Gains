import { useEffect, useRef, useState } from 'react'
import { getSupportConfig, startCoffee, getCoffeeStatus, toApiPhone } from '../api/support.js'

const PRESETS = [10, 50, 100]
const POLL_EVERY_MS = 3000
const GIVE_UP_AFTER_MS = 60000

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

export default function Support() {
  const [config, setConfig] = useState(null)
  const [choice, setChoice] = useState(10) // 10, 50, 100 or 'other'
  const [otherAmount, setOtherAmount] = useState('')
  const [phone, setPhone] = useState('')
  const [view, setView] = useState('idle') // idle | waiting | success | failed | timeout
  const [error, setError] = useState('')
  const mounted = useRef(true)

  useEffect(() => {
    mounted.current = true
    document.title = 'Buy developer coffee · Tiny Gains'
    getSupportConfig()
      .then((c) => mounted.current && setConfig(c))
      .catch(() => mounted.current && setConfig({ minAmount: 10 }))
    return () => {
      mounted.current = false
    }
  }, [])

  const minAmount = config?.minAmount ?? 10

  async function pollUntilDone(id) {
    const deadline = Date.now() + GIVE_UP_AFTER_MS
    while (mounted.current && Date.now() < deadline) {
      await sleep(POLL_EVERY_MS)
      if (!mounted.current) return
      try {
        const result = await getCoffeeStatus(id)
        if (result.status === 'success') {
          setView('success')
          return
        }
        if (result.status === 'failed' || result.status === 'cancelled') {
          setView('failed')
          return
        }
      } catch {
        // keep trying until the deadline
      }
    }
    if (mounted.current) setView('timeout')
  }

  async function handleSend(event) {
    event.preventDefault()
    setError('')

    const amount = choice === 'other' ? Number(otherAmount) : choice
    if (!Number.isInteger(amount) || amount < minAmount) {
      setError(`Please choose an amount of KES ${minAmount} or more.`)
      return
    }
    const apiPhone = toApiPhone(phone)
    if (!apiPhone) {
      setError('Please enter a valid M-Pesa number, like 0712 345 678.')
      return
    }

    setView('waiting')
    try {
      const payment = await startCoffee({ amount, phone: apiPhone })
      await pollUntilDone(payment.id)
    } catch (err) {
      if (!mounted.current) return
      setError(err.message)
      setView('idle')
    }
  }

  function tryAgain() {
    setError('')
    setView('idle')
  }

  return (
    <div className="tg-support">
      <div className="tg-support__card">
        <div className="tg-support__header">
          <div className="tg-support__cup" aria-hidden="true">
            <i className="bi bi-cup-hot-fill" />
          </div>
          <h1 className="tg-support__title">If Tiny Gains helps you, buy the developer a coffee.</h1>
          <p className="tg-support__subtitle">It keeps the site free and growing.</p>
        </div>

        <div className="tg-support__body">
          {view === 'idle' && (
            <form onSubmit={handleSend} noValidate>
              <p className="tg-support__label" id="amount-label">Choose an amount</p>
              <div className="tg-support__amounts" role="group" aria-labelledby="amount-label">
                {PRESETS.map((value) => (
                  <button
                    key={value}
                    type="button"
                    className={`btn tg-support__amount${choice === value ? ' is-selected' : ''}`}
                    aria-pressed={choice === value}
                    onClick={() => setChoice(value)}
                  >
                    KES {value}
                  </button>
                ))}
                <button
                  type="button"
                  className={`btn tg-support__amount${choice === 'other' ? ' is-selected' : ''}`}
                  aria-pressed={choice === 'other'}
                  onClick={() => setChoice('other')}
                >
                  Other
                </button>
              </div>
              <p className="tg-support__hint">Default is KES 10 — “10 bob”. You can send more.</p>

              {choice === 'other' && (
                <div className="mb-3">
                  <label htmlFor="other-amount" className="tg-support__label">Amount in KES</label>
                  <input
                    id="other-amount"
                    type="number"
                    min={minAmount}
                    step="1"
                    inputMode="numeric"
                    className="form-control tg-support__input"
                    value={otherAmount}
                    onChange={(e) => setOtherAmount(e.target.value)}
                    placeholder={`${minAmount} or more`}
                  />
                </div>
              )}

              <label htmlFor="mpesa-phone" className="tg-support__label">M-Pesa number</label>
              <div className="input-group tg-support__phone">
                <span className="input-group-text" aria-hidden="true"><i className="bi bi-telephone" /></span>
                <input
                  id="mpesa-phone"
                  type="tel"
                  inputMode="tel"
                  autoComplete="tel"
                  className="form-control tg-support__input"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="0712 345 678"
                />
              </div>
              <p className="tg-support__hint">M-Pesa number, format 07XX XXX XXX.</p>

              {error && (
                <p className="tg-support__error" role="alert">
                  <i className="bi bi-info-circle" aria-hidden="true" /> {error}
                </p>
              )}

              <button type="submit" className="btn btn-primary tg-support__send">
                <i className="bi bi-cup-hot" aria-hidden="true" /> Send with M-Pesa
              </button>
            </form>
          )}

          {view === 'waiting' && (
            <div className="tg-support__state" role="status" aria-live="polite">
              <div className="spinner-border tg-support__spinner" aria-hidden="true" />
              <h2 className="tg-support__state-title">Check your phone</h2>
              <p>Check your phone and enter your M-Pesa PIN.</p>
            </div>
          )}

          {view === 'success' && (
            <div className="tg-support__state" role="status" aria-live="polite">
              <i className="bi bi-check-circle-fill tg-support__icon tg-support__icon--done" aria-hidden="true" />
              <h2 className="tg-support__state-title">Thank you!</h2>
              <p>Your coffee means a lot.</p>
            </div>
          )}

          {view === 'failed' && (
            <div className="tg-support__state" role="status" aria-live="polite">
              <i className="bi bi-info-circle tg-support__icon tg-support__icon--clay" aria-hidden="true" />
              <h2 className="tg-support__state-title">Not completed</h2>
              <p>The payment was not completed. No money was taken. You can try again.</p>
              <button type="button" className="btn btn-outline-primary" onClick={tryAgain}>Try again</button>
            </div>
          )}

          {view === 'timeout' && (
            <div className="tg-support__state" role="status" aria-live="polite">
              <i className="bi bi-hourglass-split tg-support__icon tg-support__icon--clay" aria-hidden="true" />
              <h2 className="tg-support__state-title">We have not heard back yet</h2>
              <p>If you entered your PIN, thank you. It will be recorded shortly. If not, you can try again.</p>
              <button type="button" className="btn btn-outline-primary" onClick={tryAgain}>Try again</button>
            </div>
          )}

          <hr className="tg-support__rule" />
          <p className="tg-support__privacy">
            <i className="bi bi-shield-check" aria-hidden="true" /> We never ask for your M-Pesa PIN on this site.
            Sending a coffee is optional and unlocks nothing — every feature is already yours.
          </p>
        </div>
      </div>
    </div>
  )
}