import { useState } from 'react'
import { Link } from 'react-router-dom'
import { addTask, carryTask, updateTask } from '../api/plan.js'

// The three end-of-day choices for a task that was not finished
const CHOICES = [
  { to: 'tomorrow', label: 'Tomorrow', icon: 'bi-arrow-right' },
  { to: 'nextweek', label: 'Next week', icon: 'bi-calendar-week' },
  { to: 'delete', label: 'Delete', icon: 'bi-trash' },
]

function TodayPlan({ tasks, date, isToday, onChanged }) {
  const [title, setTitle] = useState('')   // the "something else I did" box
  const [time, setTime] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [wrapOpen, setWrapOpen] = useState(false)

  const open = tasks.filter((task) => task.status === 'planned')
  const evening = isToday && new Date().getHours() >= 18
  // The wrap-up opens by itself after 6 pm, and for days that have already passed
  const showWrapUp = open.length > 0 && (wrapOpen || evening || !isToday)

  // Run a change, then ask the page to refresh. Returns true when it worked.
  async function run(action) {
    setError('')
    setBusy(true)
    try {
      await action()
      await onChanged()
      return true
    } catch (err) {
      setError(err.message)
      return false
    } finally {
      setBusy(false)
    }
  }

  async function addExtra(event) {
    event.preventDefault()
    if (!title.trim()) return
    const added = await run(() =>
      addTask({ title: title.trim(), plannedDate: date, plannedTime: time, status: 'done' })
    )
    if (added) {
      setTitle('')
      setTime('')
    }
  }

  return (
    <section className="tg-card mb-4">
      <h2>{isToday ? "Today's plan" : "That day's plan"}</h2>

      {error && (
        <div className="tg-form-error" role="alert">
          <i className="bi bi-exclamation-circle" aria-hidden="true"></i> {error}
        </div>
      )}

      {tasks.length === 0 ? (
        <p className="tg-muted">
          No plan for this day yet. <Link to="/plan">Plan your week</Link>, or add something below.
        </p>
      ) : (
        <ul className="tg-today-tasks">
          {tasks.map((task) => (
            <li key={task.id} className={`tg-today-task${task.status === 'done' ? ' done' : ''}`}>
              <input
                type="checkbox"
                className="form-check-input"
                checked={task.status === 'done'}
                disabled={busy || task.status === 'notDone'}
                onChange={() =>
                  run(() => updateTask(task.id, { status: task.status === 'done' ? 'planned' : 'done' }))
                }
                aria-label={`Mark done: ${task.title}`}
              />
              <div className="tg-today-task-text">
                <div className="tg-today-title">{task.title}</div>
                <div className="tg-today-meta">
                  {task.plannedTime && (
                    <span>
                      <i className="bi bi-clock" aria-hidden="true"></i> {task.plannedTime}
                    </span>
                  )}
                  {task.carryCount > 0 && (
                    <span className="tg-badge carried">
                      <i className="bi bi-arrow-right-short" aria-hidden="true"></i>Carried ×{task.carryCount}
                    </span>
                  )}
                  {task.addedLater && (
                    <span className="tg-badge later">
                      <i className="bi bi-plus" aria-hidden="true"></i>Added later
                    </span>
                  )}
                  {task.status === 'notDone' && (
                    <span className="tg-badge missed">
                      <i className="bi bi-dash" aria-hidden="true"></i>Moved on
                    </span>
                  )}
                </div>
              </div>
              <button
                type="button"
                className={`tg-tool${task.isWin ? ' win' : ''}`}
                aria-label={task.isWin ? `Remove the win star from ${task.title}` : `Mark ${task.title} as a win`}
                aria-pressed={task.isWin}
                disabled={busy}
                onClick={() => run(() => updateTask(task.id, { isWin: !task.isWin }))}
              >
                <i className={`bi ${task.isWin ? 'bi-star-fill' : 'bi-star'}`} aria-hidden="true"></i>
              </button>
            </li>
          ))}
        </ul>
      )}

      {open.length > 0 && !showWrapUp && (
        <button type="button" className="btn btn-outline-primary mt-3" onClick={() => setWrapOpen(true)}>
          Wrap up my day
        </button>
      )}

      {showWrapUp && (
        <div className="tg-wrap">
          <h3 className="h5 tg-heading">Wrap up {isToday ? 'your day' : 'that day'}</h3>
          <p className="tg-muted">
            These were not finished. Choose what happens to each one. There is no pressure, and letting go is a
            kind choice.
          </p>
          {open.map((task) => (
            <div className="tg-wrap-row" key={task.id}>
              <div className="mb-2">
                <strong>{task.title}</strong>
                {task.plannedTime && <span className="tg-muted"> · {task.plannedTime}</span>}
              </div>
              <div className="tg-chips" role="group" aria-label={`What to do with ${task.title}`}>
                {CHOICES.map((choice) => (
                  <button
                    key={choice.to}
                    type="button"
                    className="tg-chip"
                    disabled={busy}
                    onClick={() => run(() => carryTask(task.id, choice.to === 'tomorrow' && !isToday ? 'next' : choice.to))}
                  >
                    <i className={`bi ${choice.icon}`} aria-hidden="true"></i>{' '}
                    {choice.to === 'tomorrow' && !isToday ? 'Next open day' : choice.label}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      <form className="tg-quick-add" onSubmit={addExtra}>
        <label htmlFor="quick-title" className="form-label tg-label">
          {isToday ? 'Add something else I did today' : 'Add something else I did that day'}
        </label>
        <div className="tg-quick-row">
          <input
            id="quick-title"
            type="text"
            className="form-control tg-input"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
          />
          <input
            type="time"
            className="form-control tg-input tg-time"
            aria-label="Time (optional)"
            value={time}
            onChange={(event) => setTime(event.target.value)}
          />
          <button type="submit" className="btn btn-outline-primary" disabled={busy || !title.trim()}>
            Add
          </button>
        </div>
      </form>
    </section>
  )
}

export default TodayPlan