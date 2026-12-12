import { useCallback, useEffect, useRef, useState } from 'react'
import {
  addPushDevice,
  getReminders,
  removePushDevice,
  saveReminders,
  sendTest,
} from '../../api/reminders.js'
import {
  getThisDeviceSubscription,
  permissionState,
  pushSupported,
  subscribeThisDevice,
  unsubscribeThisDevice,
} from '../../utils/push.js'

const SAVE_DELAY = 800 // milliseconds after the last change, like the Today page

const FORM_KEYS = ['emailEnabled', 'dailyEnabled', 'dailyTime', 'sundayEnabled', 'sundayTime']

function pickForm(data) {
  return Object.fromEntries(FORM_KEYS.map((key) => [key, data[key]]))
}

// Django may answer with a message, or with a message per field. Pick the first one.
function errorText(err) {
  const data = err && err.data
  if (data && typeof data === 'object') {
    for (const value of Object.values(data)) {
      if (typeof value === 'string') return value
      if (Array.isArray(value) && typeof value[0] === 'string') return value[0]
    }
  }
  return (err && err.message) || 'Something went wrong. Please try again.'
}

// ---------- A switch with a word beside it, so it never relies on colour alone ----------

function Switch({ id, label, checked, onChange, disabled }) {
  return (
    <div className="form-check form-switch tg-set-switch">
      <input
        className="form-check-input"
        type="checkbox"
        role="switch"
        id={id}
        checked={checked}
        disabled={disabled}
        onChange={(event) => onChange(event.target.checked)}
      />
      <label className="form-check-label" htmlFor={id}>
        {label}
        <span className="tg-set-state">{checked ? 'On' : 'Off'}</span>
      </label>
    </div>
  )
}

function Reminders() {
  const [data, setData] = useState(null)          // what the server knows
  const [form, setForm] = useState(null)          // what is on screen right now
  const [loadError, setLoadError] = useState('')
  const [saveState, setSaveState] = useState('idle') // idle | saving | saved | error
  const [saveError, setSaveError] = useState('')
  const [thisDevice, setThisDevice] = useState(false)
  const [pushBusy, setPushBusy] = useState(false)
  const [pushNote, setPushNote] = useState('')
  const [testBusy, setTestBusy] = useState('')
  const [testNote, setTestNote] = useState('')

  const timer = useRef(null)
  const pending = useRef({}) // changes made but not saved yet

  // ----- Loading -----

  const load = useCallback(async () => {
    try {
      const [reminders, subscription] = await Promise.all([
        getReminders(),
        getThisDeviceSubscription().catch(() => null),
      ])
      setLoadError('')
      setData(reminders)
      setForm(pickForm(reminders))
      setThisDevice(Boolean(subscription))
    } catch (err) {
      setLoadError(errorText(err))
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  // ----- Saving (the same gentle autosave as the Today page) -----

  const flush = useCallback(async () => {
    if (timer.current) {
      clearTimeout(timer.current)
      timer.current = null
    }
    const changes = pending.current
    if (Object.keys(changes).length === 0) return
    pending.current = {}
    setSaveState('saving')
    setSaveError('')
    try {
      const updated = await saveReminders(changes)
      setData(updated)
      setSaveState(Object.keys(pending.current).length ? 'saving' : 'saved')
    } catch (err) {
      // Keep what the person chose, so nothing is lost and they can try again
      pending.current = { ...changes, ...pending.current }
      setSaveState('error')
      setSaveError(errorText(err))
    }
  }, [])

  function change(patch) {
    setForm((current) => ({ ...current, ...patch }))
    pending.current = { ...pending.current, ...patch }
    setSaveState('saving')
    if (timer.current) clearTimeout(timer.current)
    timer.current = setTimeout(flush, SAVE_DELAY)
  }

  // If the person leaves the page before the autosave fires, save straight away
  useEffect(
    () => () => {
      if (timer.current) clearTimeout(timer.current)
      const changes = pending.current
      if (Object.keys(changes).length > 0) {
        pending.current = {}
        saveReminders(changes).catch(() => {})
      }
    },
    []
  )

  // ----- Notifications on this device -----

  async function turnPushOn() {
    setPushBusy(true)
    setPushNote('')
    try {
      const result = await subscribeThisDevice(data.push.publicKey)
      if (!result.ok) {
        setPushNote(
          result.reason === 'denied'
            ? 'Notifications are blocked for this site. Allow them in your browser settings, then try again.'
            : 'No problem. You can switch this on whenever you are ready.'
        )
        return
      }
      const updated = await addPushDevice(result.subscription)
      setData(updated)
      setThisDevice(true)
      setPushNote('Done. This device will get your reminders.')
    } catch (err) {
      setPushNote(errorText(err))
    } finally {
      setPushBusy(false)
    }
  }

  async function turnPushOff() {
    setPushBusy(true)
    setPushNote('')
    try {
      const endpoint = await unsubscribeThisDevice()
      setThisDevice(false)
      if (endpoint) {
        const updated = await removePushDevice(endpoint)
        setData(updated)
      }
      setPushNote('Notifications are off on this device.')
    } catch (err) {
      setPushNote(errorText(err))
    } finally {
      setPushBusy(false)
    }
  }

  // ----- The test buttons -----

  async function test(channel) {
    setTestBusy(channel)
    setTestNote('')
    try {
      await sendTest(channel)
      setTestNote(
        channel === 'email'
          ? `Test email sent to ${data.email}. Check your inbox, and your spam folder too.`
          : 'Test notification sent. It should appear in a moment.'
      )
    } catch (err) {
      setTestNote(errorText(err))
    } finally {
      setTestBusy('')
    }
  }

  // ----- What to show -----

  if (loadError) {
    return (
      <div className="tg-card tg-set-message" role="alert">
        <i className="bi bi-cloud-slash" aria-hidden="true"></i>
        <p>{loadError}</p>
        <button type="button" className="btn btn-outline-primary" onClick={load}>
          Try again
        </button>
      </div>
    )
  }

  if (!data || !form) {
    return (
      <div aria-busy="true" aria-live="polite">
        <span className="visually-hidden">Loading your reminders</span>
        <div className="tg-set-skeleton"></div>
        <div className="tg-set-skeleton"></div>
      </div>
    )
  }

  const saveText = {
    idle: '',
    saving: 'Saving...',
    saved: 'Saved just now',
    error: 'Not saved yet',
  }[saveState]

  const supported = pushSupported()
  const blocked = permissionState() === 'denied'
  const pushOn = thisDevice
  const anyChannel = form.emailEnabled || data.pushEnabled

  let pushHelp = 'Get a small notification from your browser, even when Tiny Gains is closed.'
  let pushLocked = false
  if (!supported) {
    pushHelp = 'This browser cannot show push notifications. Email still works.'
    pushLocked = true
  } else if (!data.push.available) {
    pushHelp = 'Push notifications are not set up on this server yet. Email still works.'
    pushLocked = true
  } else if (blocked && !pushOn) {
    pushHelp = 'Notifications are blocked for this site. Allow them in your browser settings to switch this on.'
    pushLocked = true
  } else if (data.push.devices > 0) {
    pushHelp = `${data.push.devices} ${data.push.devices === 1 ? 'device gets' : 'devices get'} your reminders.`
  }

  return (
    <div className="tg-set-stack">
      <div className="tg-set-head">
        <div>
          <h2>Reminders</h2>
          <p className="tg-muted">You decide how, and when, Tiny Gains reminds you. Both start switched off.</p>
        </div>
        <span className="tg-set-saved" aria-live="polite">{saveText}</span>
      </div>

      {saveState === 'error' && (
        <div className="tg-set-error" role="alert">
          <i className="bi bi-info-circle" aria-hidden="true"></i>
          <span>{saveError} Your choices are kept on this page.</span>
          <button type="button" className="btn btn-link" onClick={flush}>
            Try again
          </button>
        </div>
      )}

      <section className="tg-card" aria-labelledby="how-title">
        <h3 id="how-title" className="tg-set-title">How would you like to be reminded?</h3>

        <div className="tg-set-row">
          <div>
            <Switch
              id="rem-email"
              label="Email"
              checked={form.emailEnabled}
              onChange={(value) => change({ emailEnabled: value })}
            />
            <p className="tg-muted tg-set-help">Reminders go to {data.email}.</p>
          </div>
        </div>

        <div className="tg-set-row">
          <div>
            <Switch
              id="rem-push"
              label="Notifications on this device"
              checked={pushOn}
              disabled={pushBusy || (pushLocked && !pushOn)}
              onChange={(value) => (value ? turnPushOn() : turnPushOff())}
            />
            <p className="tg-muted tg-set-help">{pushHelp}</p>
            <p className="tg-set-note" aria-live="polite">{pushNote}</p>
          </div>
        </div>

        <p className={`tg-set-summary${anyChannel ? '' : ' off'}`}>
          <i className={`bi ${anyChannel ? 'bi-bell' : 'bi-bell-slash'}`} aria-hidden="true"></i>
          {anyChannel
            ? 'Reminders are on.'
            : 'Reminders are off. Switch on email, notifications, or both whenever you like.'}
        </p>
      </section>

      <section className="tg-card" aria-labelledby="when-title">
        <h3 id="when-title" className="tg-set-title">When?</h3>

        <div className="tg-set-row tg-set-when">
          <div>
            <Switch
              id="rem-daily"
              label="Evening check-in"
              checked={form.dailyEnabled}
              onChange={(value) => change({ dailyEnabled: value })}
            />
            <p className="tg-muted tg-set-help">
              A gentle nudge to tick your habits and write a line or two. Skipped on days you have already checked in.
            </p>
          </div>
          <div className="tg-set-time">
            <label htmlFor="rem-daily-time" className="form-label">Time</label>
            <input
              id="rem-daily-time"
              type="time"
              className="form-control"
              value={form.dailyTime}
              disabled={!form.dailyEnabled}
              onChange={(event) => event.target.value && change({ dailyTime: event.target.value })}
            />
          </div>
        </div>

        <div className="tg-set-row tg-set-when">
          <div>
            <Switch
              id="rem-sunday"
              label="Sunday planning"
              checked={form.sundayEnabled}
              onChange={(value) => change({ sundayEnabled: value })}
            />
            <p className="tg-muted tg-set-help">
              A reminder to look back and plan the week ahead. Skipped if next week is already planned.
            </p>
          </div>
          <div className="tg-set-time">
            <label htmlFor="rem-sunday-time" className="form-label">Time</label>
            <input
              id="rem-sunday-time"
              type="time"
              className="form-control"
              value={form.sundayTime}
              disabled={!form.sundayEnabled}
              onChange={(event) => event.target.value && change({ sundayTime: event.target.value })}
            />
          </div>
        </div>

        <p className="tg-muted tg-set-help">
          Times follow your timezone: {data.timezone}. A reminder only goes out within a couple of hours of its
          time, and never twice in one day.
        </p>
      </section>

      <section className="tg-card" aria-labelledby="test-title">
        <h3 id="test-title" className="tg-set-title">Try it</h3>
        <p className="tg-muted tg-set-help">Send yourself one test to see how a reminder looks.</p>
        <div className="tg-set-buttons">
          <button
            type="button"
            className="btn btn-outline-primary"
            disabled={testBusy !== ''}
            onClick={() => test('email')}
          >
            <i className="bi bi-envelope" aria-hidden="true"></i> Send a test email
          </button>
          {pushOn && data.push.available && (
            <button
              type="button"
              className="btn btn-outline-primary"
              disabled={testBusy !== ''}
              onClick={() => test('push')}
            >
              <i className="bi bi-bell" aria-hidden="true"></i> Send a test notification
            </button>
          )}
        </div>
        <p className="tg-set-note" aria-live="polite">{testNote}</p>
      </section>

      <p className="tg-muted tg-set-privacy">
        <i className="bi bi-lock" aria-hidden="true"></i> Reminders never include anything you wrote. Your reflections belong only to you.
      </p>
    </div>
  )
}

export default Reminders