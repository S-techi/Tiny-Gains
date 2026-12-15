import { useRef, useState } from 'react'
import Avatar from '../../components/Avatar.jsx'
import { useAuth } from '../../context/AuthContext.jsx'
import { removeAvatar, requestEmailChange, saveAvatar, updateProfile } from '../../api/profile.js'
import { squarePicture } from '../../utils/image.js'

function errorText(err) {
  return (err && err.message) || 'Something went wrong. Please try again.'
}

// The timezone names for the suggestion box. Older browsers do not have the full list.
function timezoneList() {
  try {
    if (typeof Intl.supportedValuesOf === 'function') return Intl.supportedValuesOf('timeZone')
  } catch {
    // fall through to the short list
  }
  return [
    'Africa/Nairobi', 'Africa/Kampala', 'Africa/Dar_es_Salaam', 'Africa/Lagos',
    'Africa/Johannesburg', 'Europe/London', 'America/New_York', 'Asia/Kolkata', 'UTC',
  ]
}

// ---------- Picture ----------

function PictureCard({ user, onUser }) {
  const fileInput = useRef(null)
  const [busy, setBusy] = useState(false)
  const [note, setNote] = useState('')
  const [failed, setFailed] = useState(false)

  async function choose(event) {
    const file = event.target.files && event.target.files[0]
    event.target.value = '' // so choosing the same file again still works
    if (!file) return
    setBusy(true)
    setNote('')
    setFailed(false)
    try {
      const picture = await squarePicture(file)
      onUser(await saveAvatar(picture))
      setNote('Your picture is updated.')
    } catch (err) {
      setFailed(true)
      setNote(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  async function remove() {
    setBusy(true)
    setNote('')
    setFailed(false)
    try {
      onUser(await removeAvatar())
      setNote('Your picture is removed.')
    } catch (err) {
      setFailed(true)
      setNote(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="tg-card" aria-labelledby="picture-title">
      <h3 id="picture-title" className="tg-set-title">Profile picture</h3>

      <div className="tg-profile-picture">
        <Avatar user={user} size={96} />
        <div>
          <div className="tg-set-buttons tg-profile-buttons">
            <button type="button" className="btn btn-outline-primary" disabled={busy} onClick={() => fileInput.current.click()}>
              <i className="bi bi-camera" aria-hidden="true"></i> {user.avatar ? 'Change picture' : 'Choose a picture'}
            </button>
            {user.avatar && (
              <button type="button" className="btn btn-link" disabled={busy} onClick={remove}>
                Remove picture
              </button>
            )}
          </div>
          <p className="tg-muted tg-set-help">
            Any photo works. It is cropped to a square and made small on your device before it is saved.
          </p>
          <p className={`tg-set-note${failed ? ' tg-profile-failed' : ''}`} aria-live="polite">
            {busy ? 'Working...' : note}
          </p>
        </div>
      </div>

      <input
        ref={fileInput}
        type="file"
        accept="image/*"
        className="visually-hidden"
        tabIndex={-1}
        aria-label="Choose a profile picture"
        onChange={choose}
      />
    </section>
  )
}

// ---------- Name and timezone ----------

function AboutCard({ user, onUser }) {
  const [name, setName] = useState(user.name)
  const [timezone, setTimezone] = useState(user.timezone)
  const [busy, setBusy] = useState(false)
  const [note, setNote] = useState('')
  const [failed, setFailed] = useState(false)

  const changed = name.trim() !== user.name || timezone.trim() !== user.timezone

  async function save(event) {
    event.preventDefault()
    setBusy(true)
    setNote('')
    setFailed(false)
    try {
      const me = await updateProfile({ name, timezone })
      onUser(me)
      setName(me.name)
      setTimezone(me.timezone)
      setNote('Saved.')
    } catch (err) {
      setFailed(true)
      setNote(errorText(err)) // what they typed stays in the boxes
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="tg-card" aria-labelledby="about-title">
      <h3 id="about-title" className="tg-set-title">About you</h3>

      <form onSubmit={save} className="tg-profile-form">
        <div>
          <label htmlFor="profile-name" className="form-label">Name</label>
          <input
            id="profile-name"
            type="text"
            className="form-control"
            maxLength={100}
            autoComplete="name"
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
          <p className="tg-muted tg-set-help">This is how Tiny Gains greets you.</p>
        </div>

        <div>
          <label htmlFor="profile-timezone" className="form-label">Timezone</label>
          <input
            id="profile-timezone"
            type="text"
            list="profile-timezones"
            className="form-control"
            autoComplete="off"
            value={timezone}
            onChange={(event) => setTimezone(event.target.value)}
          />
          <datalist id="profile-timezones">
            {timezoneList().map((zone) => (
              <option key={zone} value={zone} />
            ))}
          </datalist>
          <p className="tg-muted tg-set-help">
            Decides when your day starts and when reminders arrive. Start typing, for example Africa/Nairobi.
          </p>
        </div>

        <div className="tg-set-buttons">
          <button type="submit" className="btn btn-primary" disabled={busy || !changed || !name.trim()}>
            {busy ? 'Saving...' : 'Save changes'}
          </button>
        </div>
        <p className={`tg-set-note${failed ? ' tg-profile-failed' : ''}`} aria-live="polite">{note}</p>
      </form>
    </section>
  )
}

// ---------- Email ----------

function EmailCard({ user }) {
  const [open, setOpen] = useState(false)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [sentTo, setSentTo] = useState('')

  async function send(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const result = await requestEmailChange({ email: email.trim(), password })
      setSentTo(result.sentTo)
      setOpen(false)
      setEmail('')
      setPassword('')
    } catch (err) {
      setError(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="tg-card" aria-labelledby="email-title">
      <h3 id="email-title" className="tg-set-title">Email</h3>

      <p className="mb-2">
        Your email is <strong>{user.email}</strong>. You use it to log in, and reminders go there.
      </p>

      {sentTo && (
        <div className="tg-profile-sent" role="status">
          <i className="bi bi-envelope-check" aria-hidden="true"></i>
          <span>
            We sent a link to <strong>{sentTo}</strong>. Open it to finish. Until then your email stays{' '}
            {user.email}. The link works for 24 hours.
          </span>
        </div>
      )}

      {!open ? (
        <div className="tg-set-buttons">
          <button type="button" className="btn btn-outline-primary" onClick={() => { setOpen(true); setSentTo('') }}>
            <i className="bi bi-envelope" aria-hidden="true"></i> Change email
          </button>
        </div>
      ) : (
        <form onSubmit={send} className="tg-profile-form">
          <div>
            <label htmlFor="new-email" className="form-label">New email</label>
            <input
              id="new-email"
              type="email"
              className="form-control"
              autoComplete="off"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </div>
          <div>
            <label htmlFor="email-password" className="form-label">Your current password</label>
            <input
              id="email-password"
              type="password"
              className="form-control"
              autoComplete="current-password"
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
            <p className="tg-muted tg-set-help">
              We ask so that nobody else can change your email if you leave your screen open.
            </p>
          </div>

          {error && (
            <div className="tg-set-error" role="alert">
              <i className="bi bi-info-circle" aria-hidden="true"></i>
              <span>{error}</span>
            </div>
          )}

          <div className="tg-set-buttons">
            <button type="submit" className="btn btn-primary" disabled={busy || !email.trim() || !password}>
              {busy ? 'Sending...' : 'Send confirmation link'}
            </button>
            <button type="button" className="btn btn-link" onClick={() => { setOpen(false); setError('') }}>
              Cancel
            </button>
          </div>
        </form>
      )}
    </section>
  )
}

// ---------- The page ----------

function Profile() {
  const { user, updateUser } = useAuth()
  if (!user) return null

  return (
    <div className="tg-set-stack">
      <div className="tg-set-head">
        <div>
          <h2>Profile</h2>
          <p className="tg-muted">Your name, picture and email. Only you can see and change them.</p>
        </div>
      </div>

      <PictureCard user={user} onUser={updateUser} />
      <AboutCard user={user} onUser={updateUser} />
      <EmailCard user={user} />
    </div>
  )
}

export default Profile