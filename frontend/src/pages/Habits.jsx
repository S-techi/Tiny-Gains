import { useCallback, useEffect, useRef, useState } from 'react'
import {
  createGrowthArea,
  createHabit,
  getGrowthAreas,
  getHabits,
  getPromptPacks,
  removeHabit,
  updateHabit,
} from '../api/habits.js'

// ---------- Fixed numbers and examples ----------

const MAX_AREAS = 3          // growth areas, to begin with
const MAX_HABITS = 3         // tiny habits in one growth area

const HABIT_FIELDS = [
  {
    field: 'name',
    label: 'Habit',
    hint: 'For example: Observe my surroundings for 5 minutes',
    required: true,
  },
  {
    field: 'tinyVersion',
    label: 'Two-minute version',
    hint: 'For tired days. For example: Notice 3 things around me',
  },
  {
    field: 'cue',
    label: 'Cue',
    hint: 'The moment that reminds you. For example: After I sit down for lunch',
  },
  {
    field: 'reward',
    label: 'Reward (optional)',
    hint: 'A small good feeling afterwards. For example: A cup of tea',
  },
]

// ---------- Small helpers ----------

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

function habitsWord(count) {
  return count === 1 ? 'habit' : 'habits'
}

// ---------- A window that opens over the page ----------

function Modal({ titleId, onClose, children }) {
  const box = useRef(null)

  // When it opens: focus the first field, stop the page behind from scrolling.
  // When it closes: give focus back to the button that opened it.
  useEffect(() => {
    const opener = document.activeElement
    const first = box.current && box.current.querySelector('input, textarea, select, button')
    if (first) first.focus()
    const overflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.body.style.overflow = overflow
      if (opener && opener.focus) opener.focus()
    }
  }, [])

  // Escape closes it, and Tab stays inside it
  useEffect(() => {
    function onKey(event) {
      if (event.key === 'Escape') {
        onClose()
        return
      }
      if (event.key !== 'Tab' || !box.current) return
      const items = box.current.querySelectorAll('input, textarea, select, button:not(:disabled)')
      if (items.length === 0) return
      const first = items[0]
      const last = items[items.length - 1]
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault()
        last.focus()
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault()
        first.focus()
      }
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <div
      className="tg-modal-backdrop"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose()
      }}
    >
      <div className="tg-modal" role="dialog" aria-modal="true" aria-labelledby={titleId} ref={box}>
        {children}
      </div>
    </div>
  )
}

// ---------- Add or edit one habit ----------

function HabitModal({ habit, areaName, onSave, onClose }) {
  const [form, setForm] = useState({
    name: habit ? habit.name : '',
    tinyVersion: habit ? habit.tinyVersion : '',
    cue: habit ? habit.cue : '',
    reward: habit ? habit.reward : '',
  })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    if (!form.name.trim()) {
      setError('Please give your habit a name.')
      return
    }
    setBusy(true)
    setError('')
    try {
      await onSave({
        name: form.name.trim(),
        tinyVersion: form.tinyVersion.trim(),
        cue: form.cue.trim(),
        reward: form.reward.trim(),
      })
    } catch (err) {
      setError(errorText(err))
      setBusy(false)
    }
  }

  return (
    <Modal titleId="habit-modal-title" onClose={onClose}>
      <h2 id="habit-modal-title" className="tg-heading">
        {habit ? 'Edit habit' : 'Add a habit'}
      </h2>
      <p className="tg-muted">
        {habit ? `In ${areaName}.` : `For ${areaName}. Start tiny: something you could do in two minutes.`}
      </p>

      {error && (
        <div className="tg-form-error" role="alert">
          <i className="bi bi-exclamation-circle" aria-hidden="true"></i> {error}
        </div>
      )}

      <form onSubmit={handleSubmit} noValidate>
        {HABIT_FIELDS.map((item) => (
          <div className="mb-3" key={item.field}>
            <label htmlFor={`habit-${item.field}`} className="form-label tg-label">
              {item.label}
            </label>
            <input
              id={`habit-${item.field}`}
              type="text"
              maxLength={200}
              className="form-control tg-input"
              aria-describedby={`habit-${item.field}-hint`}
              aria-required={item.required ? 'true' : undefined}
              value={form[item.field]}
              onChange={(event) => setForm({ ...form, [item.field]: event.target.value })}
            />
            <div id={`habit-${item.field}-hint`} className="tg-habits-hint">{item.hint}</div>
          </div>
        ))}

        <div className="tg-modal-actions">
          <button type="button" className="btn btn-outline-primary" onClick={onClose} disabled={busy}>
            Cancel
          </button>
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {busy ? 'Saving...' : habit ? 'Save changes' : 'Add habit'}
          </button>
        </div>
      </form>
    </Modal>
  )
}

// ---------- Add a growth area ----------

function AreaModal({ packs, usedKeys, onSave, onClose }) {
  const available = packs.filter((pack) => !usedKeys.includes(pack.key))
  const [choice, setChoice] = useState(null) // a pack key, or 'other'
  const [title, setTitle] = useState('')
  const [identity, setIdentity] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  function choose(key) {
    setChoice(key)
    setError('')
    if (key === 'other') {
      setTitle('')
      setIdentity('')
    } else {
      const pack = packs.find((item) => item.key === key)
      setTitle(pack.title)
      setIdentity(pack.identitySuggestion)
    }
  }

  async function handleSubmit(event) {
    event.preventDefault()
    if (!choice) {
      setError('Please choose a growth area, or pick "Something else".')
      return
    }
    if (!title.trim()) {
      setError('Please name your growth area.')
      return
    }
    setBusy(true)
    setError('')
    try {
      await onSave({
        title: title.trim(),
        identityStatement: identity.trim(),
        packKey: choice === 'other' ? null : choice,
      })
    } catch (err) {
      setError(errorText(err))
      setBusy(false)
    }
  }

  return (
    <Modal titleId="area-modal-title" onClose={onClose}>
      <h2 id="area-modal-title" className="tg-heading">Add a growth area</h2>
      <p className="tg-muted">Where would you like to grow? Pick one, and you can add habits to it next.</p>

      {error && (
        <div className="tg-form-error" role="alert">
          <i className="bi bi-exclamation-circle" aria-hidden="true"></i> {error}
        </div>
      )}

      <form onSubmit={handleSubmit} noValidate>
        <div className="tg-area-choices" role="group" aria-label="Growth areas">
          {available.map((pack) => (
            <button
              key={pack.key}
              type="button"
              className={`tg-area-choice${choice === pack.key ? ' selected' : ''}`}
              aria-pressed={choice === pack.key}
              onClick={() => choose(pack.key)}
            >
              {choice === pack.key && <i className="bi bi-check-lg" aria-hidden="true"></i>}
              {pack.title}
            </button>
          ))}
          <button
            type="button"
            className={`tg-area-choice${choice === 'other' ? ' selected' : ''}`}
            aria-pressed={choice === 'other'}
            onClick={() => choose('other')}
          >
            {choice === 'other' && <i className="bi bi-check-lg" aria-hidden="true"></i>}
            Something else
          </button>
        </div>

        {choice && (
          <>
            {choice === 'other' && (
              <div className="mb-3">
                <label htmlFor="area-title" className="form-label tg-label">Name of your growth area</label>
                <input
                  id="area-title"
                  type="text"
                  maxLength={100}
                  className="form-control tg-input"
                  value={title}
                  onChange={(event) => setTitle(event.target.value)}
                />
              </div>
            )}
            <div className="mb-3">
              <label htmlFor="area-identity" className="form-label tg-label">Who are you becoming?</label>
              <input
                id="area-identity"
                type="text"
                maxLength={200}
                className="form-control tg-input"
                aria-describedby="area-identity-hint"
                placeholder="I am becoming someone who..."
                value={identity}
                onChange={(event) => setIdentity(event.target.value)}
              />
              <div id="area-identity-hint" className="tg-habits-hint">
                One sentence about the person you are growing into. You can change it.
              </div>
            </div>
          </>
        )}

        <div className="tg-modal-actions">
          <button type="button" className="btn btn-outline-primary" onClick={onClose} disabled={busy}>
            Cancel
          </button>
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {busy ? 'Adding...' : 'Add growth area'}
          </button>
        </div>
      </form>
    </Modal>
  )
}

// ---------- Remove a habit (asks first, kindly) ----------

function RemoveModal({ habit, onConfirm, onClose }) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function handleConfirm() {
    setBusy(true)
    setError('')
    try {
      await onConfirm()
    } catch (err) {
      setError(errorText(err))
      setBusy(false)
    }
  }

  return (
    <Modal titleId="remove-modal-title" onClose={onClose}>
      <h2 id="remove-modal-title" className="tg-heading">Remove this habit?</h2>
      <p>
        <strong>{habit.name}</strong> will stop appearing on your Today page. Everything you have already
        checked in stays in your diary. You can always add it again later.
      </p>

      {error && (
        <div className="tg-form-error" role="alert">
          <i className="bi bi-exclamation-circle" aria-hidden="true"></i> {error}
        </div>
      )}

      <div className="tg-modal-actions">
        <button type="button" className="btn btn-primary" onClick={onClose} disabled={busy}>
          Keep it
        </button>
        <button type="button" className="btn btn-outline-primary" onClick={handleConfirm} disabled={busy}>
          {busy ? 'Removing...' : 'Remove habit'}
        </button>
      </div>
    </Modal>
  )
}

// ---------- One habit card ----------

function HabitCard({ habit, onEdit, onRemove }) {
  return (
    <li className="tg-habit-card">
      <h3 className="tg-habit-card-name">{habit.name}</h3>

      <dl className="tg-habit-card-details">
        <div>
          <dt><i className="bi bi-stopwatch" aria-hidden="true"></i> Two-minute version</dt>
          <dd>{habit.tinyVersion || <span className="tg-muted">Not set yet</span>}</dd>
        </div>
        <div>
          <dt><i className="bi bi-bell" aria-hidden="true"></i> Cue</dt>
          <dd>{habit.cue || <span className="tg-muted">Not set yet</span>}</dd>
        </div>
        {habit.reward && (
          <div>
            <dt><i className="bi bi-gift" aria-hidden="true"></i> Reward</dt>
            <dd>{habit.reward}</dd>
          </div>
        )}
      </dl>

      <div className="tg-habit-card-actions">
        <button type="button" className="btn btn-link" onClick={() => onEdit(habit)}>
          <i className="bi bi-pencil" aria-hidden="true"></i> Edit
          <span className="visually-hidden"> {habit.name}</span>
        </button>
        <button type="button" className="btn btn-link" onClick={() => onRemove(habit)}>
          <i className="bi bi-x-lg" aria-hidden="true"></i> Remove
          <span className="visually-hidden"> {habit.name}</span>
        </button>
      </div>
    </li>
  )
}

// ---------- The page ----------

function Habits() {
  const [areas, setAreas] = useState(null)
  const [habits, setHabits] = useState([])
  const [packs, setPacks] = useState([])
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [modal, setModal] = useState(null) // { type: 'area' | 'habit' | 'remove', ... }

  useEffect(() => {
    let active = true
    Promise.all([getGrowthAreas(), getHabits(), getPromptPacks()])
      .then(([areaList, habitList, packList]) => {
        if (!active) return
        setAreas(areaList)
        setHabits(habitList)
        setPacks(packList)
      })
      .catch((err) => {
        if (active) setError(err.message)
      })
    return () => {
      active = false
    }
  }, [])

  const closeModal = useCallback(() => setModal(null), [])

  // ----- Changes. Each one throws if Django says no, so the window can show why. -----

  async function saveArea(details) {
    const area = await createGrowthArea(details)
    setAreas((old) => [...old, area])
    setModal(null)
    setNotice(`${area.title} is added. Add your first habit when you are ready.`)
  }

  async function saveHabit(details) {
    if (modal.habit) {
      const updated = await updateHabit(modal.habit.id, details)
      setHabits((old) => old.map((item) => (item.id === updated.id ? updated : item)))
      setNotice('Your habit is saved.')
    } else {
      const created = await createHabit({ growthAreaId: modal.area.id, ...details })
      setHabits((old) => [...old, created])
      setNotice('Habit added. It will be waiting for you on the Today page.')
    }
    setModal(null)
  }

  async function confirmRemove() {
    await removeHabit(modal.habit.id)
    setHabits((old) => old.filter((item) => item.id !== modal.habit.id))
    setModal(null)
    setNotice('Habit removed. Your past check-ins are kept.')
  }

  // ----- What to show -----

  if (!areas) {
    if (error) {
      return (
        <div className="tg-card tg-empty">
          <i className="bi bi-cloud-slash" aria-hidden="true"></i>
          <h2>We could not load your habits</h2>
          <p>{error}</p>
          <button className="btn btn-primary" onClick={() => window.location.reload()}>Try again</button>
        </div>
      )
    }
    return <div className="tg-card tg-empty"><p>Loading your habits...</p></div>
  }

  const atAreaLimit = areas.length >= MAX_AREAS
  const usedKeys = areas.map((area) => area.packKey).filter(Boolean)

  return (
    <>
      <div className="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-3">
        <div>
          <h2 className="tg-heading m-0">Your habits</h2>
          <div className="tg-muted">Tiny actions, repeated every day, become who you are.</div>
        </div>
        {areas.length > 0 && (
          <button
            type="button"
            className="btn btn-outline-primary"
            disabled={atAreaLimit}
            onClick={() => setModal({ type: 'area' })}
          >
            <i className="bi bi-plus-lg" aria-hidden="true"></i> Add growth area
          </button>
        )}
      </div>

      {atAreaLimit && (
        <p className="tg-muted tg-habits-limit">
          Three growth areas is plenty to begin with. Grow in these first.
        </p>
      )}

      <div className="tg-habits-status" role="status" aria-live="polite">
        {notice && (
          <div className="tg-notice">
            <i className="bi bi-check-circle" aria-hidden="true"></i> {notice}
          </div>
        )}
      </div>

      {areas.length === 0 ? (
        <section className="tg-card tg-empty">
          <i className="bi bi-flower2" aria-hidden="true"></i>
          <h2>Let's choose where to grow</h2>
          <p>
            Pick a growth area, like reading or fitness, then add one tiny habit. You can start with
            something that takes two minutes.
          </p>
          <button type="button" className="btn btn-primary" onClick={() => setModal({ type: 'area' })}>
            Add growth area
          </button>
        </section>
      ) : (
        areas.map((area) => {
          const areaHabits = habits.filter((habit) => habit.growthAreaId === area.id)
          const full = areaHabits.length >= MAX_HABITS
          return (
            <section key={area.id} className="tg-card tg-area mb-4" aria-labelledby={`area-${area.id}`}>
              <div className="tg-area-head">
                <div>
                  <h2 id={`area-${area.id}`}>{area.title}</h2>
                  {area.identityStatement && <p className="tg-identity-line">{area.identityStatement}</p>}
                </div>
                <span className="tg-area-count">
                  {areaHabits.length} of {MAX_HABITS} {habitsWord(MAX_HABITS)}
                </span>
              </div>

              {areaHabits.length === 0 ? (
                <p className="tg-muted tg-area-empty">
                  No habits here yet. Start with one you could finish in two minutes.
                </p>
              ) : (
                <ul className="tg-habit-cards">
                  {areaHabits.map((habit) => (
                    <HabitCard
                      key={habit.id}
                      habit={habit}
                      onEdit={(item) => setModal({ type: 'habit', area, habit: item })}
                      onRemove={(item) => setModal({ type: 'remove', habit: item })}
                    />
                  ))}
                </ul>
              )}

              <div className="tg-area-foot">
                <button
                  type="button"
                  className="btn btn-primary"
                  disabled={full}
                  onClick={() => setModal({ type: 'habit', area, habit: null })}
                >
                  <i className="bi bi-plus-lg" aria-hidden="true"></i> Add habit
                </button>
                {full && (
                  <span className="tg-muted">
                    Three tiny habits is plenty. Remove one if you want to swap it.
                  </span>
                )}
              </div>
            </section>
          )
        })
      )}

      {modal && modal.type === 'area' && (
        <AreaModal packs={packs} usedKeys={usedKeys} onSave={saveArea} onClose={closeModal} />
      )}
      {modal && modal.type === 'habit' && (
        <HabitModal habit={modal.habit} areaName={modal.area.title} onSave={saveHabit} onClose={closeModal} />
      )}
      {modal && modal.type === 'remove' && (
        <RemoveModal habit={modal.habit} onConfirm={confirmRemove} onClose={closeModal} />
      )}
    </>
  )
}

export default Habits