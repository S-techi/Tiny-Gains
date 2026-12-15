import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { addTask, carryTask, closeWeek, confirmWeek, deleteTask, getNow, getWeek, updateTask } from '../api/plan.js'
import WeekDays from '../components/WeekDays.jsx'
import { DAY_SHORT, addDays, shortDate, weekdayIndex } from '../utils/dates.js'

// ---------- Fixed lists and small helpers ----------

const ACTIONS = [
  { value: 'keep', label: 'Keep' },
  { value: 'move', label: 'Move' },
  { value: 'smaller', label: 'Make smaller' },
  { value: 'letgo', label: 'Let go' },
]

const REVIEW_QUESTIONS = [
  { field: 'easiest', label: 'Which habit or task was easiest?' },
  { field: 'hardest', label: 'Which was hardest?' },
  { field: 'adjustment', label: 'What will you adjust next week?' },
]

function kindMessage(score) {
  if (score === null) return 'There is no score for this week, because there was no confirmed plan.'
  if (score >= 80) return 'A strong week. You kept most of the promises you made to yourself.'
  if (score >= 50) return 'A solid week. Every finished task is a promise kept.'
  return 'A hard week. That is information, not failure. Let us plan a lighter one.'
}

// ---------- The step buttons at the top ----------

function StepBar({ step, onGo }) {
  const labels = ['Look back', 'Carry over', 'Plan the week']
  return (
    <ol className="tg-steps">
      {labels.map((label, index) => (
        <li key={label}>
          <button
            type="button"
            className={`tg-step${step === index + 1 ? ' current' : ''}`}
            aria-current={step === index + 1 ? 'step' : undefined}
            onClick={() => onGo(index + 1)}
          >
            <span className="tg-step-num">{index + 1}</span>
            {label}
          </button>
        </li>
      ))}
    </ol>
  )
}

// ---------- Step 1: Look back ----------

function LookBack({ week, review, setReview, onNext }) {
  if (week.tasks.length === 0) {
    return (
      <section className="tg-card tg-empty">
        <i className="bi bi-journal-check" aria-hidden="true"></i>
        <h2>Nothing to look back on yet</h2>
        <p>Plan your week, and next Sunday your score will appear here.</p>
        <button type="button" className="btn btn-primary" onClick={onNext}>Plan the week</button>
      </section>
    )
  }

  return (
    <section className="tg-card">
      <h2>Last week, {shortDate(week.weekStart)} to {shortDate(week.weekEnd)}</h2>

      <div className="tg-look">
        <div
          className="tg-ring"
          style={{ '--pct': `${week.score ?? 0}%` }}
          role="img"
          aria-label={week.score === null ? 'No score' : `Score ${week.score} percent`}
        >
          <span>{week.score === null ? '–' : `${week.score}%`}</span>
        </div>
        <div>
          <p className="mb-1">{week.tasksDone} of {week.tasksPlanned} tasks done</p>
          <p className="tg-muted mb-0">{kindMessage(week.score)}</p>
          {!week.ended && (
            <p className="tg-muted mt-2 mb-0">This week is still going, so this is the score so far.</p>
          )}
        </div>
      </div>

      {REVIEW_QUESTIONS.map((question) => (
        <div className="mb-3" key={question.field}>
          <label htmlFor={`review-${question.field}`} className="form-label tg-label">
            {question.label}
          </label>
          <textarea
            id={`review-${question.field}`}
            className="form-control tg-input tg-textarea"
            rows={2}
            disabled={week.closed}
            value={review[question.field] || ''}
            onChange={(event) => setReview((old) => ({ ...old, [question.field]: event.target.value }))}
          />
        </div>
      ))}

      <button type="button" className="btn btn-primary" onClick={onNext}>Next</button>
    </section>
  )
}

// ---------- Step 2: Carry over ----------

function CarryOver({ week, planStart, decisions, onChange, busy, onFinish }) {
  const unfinished = week.tasks.filter((task) => task.status === 'planned')

  if (week.tasks.length === 0 || week.closed || !week.ended || unfinished.length === 0) {
    let message = 'Nothing was left unfinished. Lovely.'
    if (week.tasks.length === 0) message = 'There is nothing to carry over yet.'
    if (week.closed) message = 'That week is already closed. Anything unfinished was carried over or let go.'
    if (!week.closed && !week.ended && week.tasks.length > 0) {
      message = 'That week is still going. You can carry over what is unfinished once it is over, on Sunday.'
    }
    return (
      <section className="tg-card tg-empty">
        <i className="bi bi-arrow-right-circle" aria-hidden="true"></i>
        <h2>Carry over</h2>
        <p>{message}</p>
        <button type="button" className="btn btn-primary" disabled={busy} onClick={onFinish}>
          {busy ? 'Saving...' : 'Plan the week'}
        </button>
      </section>
    )
  }

  return (
    <section className="tg-card">
      <h2>Carry over</h2>
      <p className="tg-muted">
        These tasks were not finished. Choose what happens to each one. Letting go is a kind choice, and it
        will not count against your score.
      </p>

      {unfinished.map((task) => {
        const choice = decisions[task.id] || { action: 'keep' }
        const sameDayNextWeek = addDays(planStart, weekdayIndex(task.plannedDate))
        return (
          <div className="tg-carry" key={task.id}>
            <div>
              <strong>{task.title}</strong>{' '}
              <span className="tg-muted">({DAY_SHORT[weekdayIndex(task.plannedDate)]})</span>{' '}
              {task.carryCount > 0 && (
                <span className="tg-badge carried">
                  <i className="bi bi-arrow-right-short" aria-hidden="true"></i>Carried ×{task.carryCount}
                </span>
              )}
            </div>

            {task.carryCount >= 2 && (
              <p className="tg-muted mt-1 mb-0">
                This keeps moving. Make it smaller, move it to a better day, or let it go?
              </p>
            )}

            <div className="tg-chips mt-2" role="group" aria-label={`What to do with ${task.title}`}>
              {ACTIONS.map((action) => (
                <button
                  key={action.value}
                  type="button"
                  className={`tg-chip${choice.action === action.value ? ' selected' : ''}`}
                  aria-pressed={choice.action === action.value}
                  onClick={() => {
                    if (action.value === 'move') onChange(task, { action: 'move', date: sameDayNextWeek })
                    else if (action.value === 'smaller') onChange(task, { action: 'smaller', title: task.title })
                    else onChange(task, { action: action.value })
                  }}
                >
                  {action.label}
                </button>
              ))}
            </div>

            {choice.action === 'move' && (
              <select
                className="form-select tg-input"
                aria-label="Move to which day?"
                value={choice.date}
                onChange={(event) => onChange(task, { date: event.target.value })}
              >
                {DAY_SHORT.map((name, index) => (
                  <option key={name} value={addDays(planStart, index)}>
                    {name} {shortDate(addDays(planStart, index))}
                  </option>
                ))}
              </select>
            )}

            {choice.action === 'smaller' && (
              <input
                type="text"
                className="form-control tg-input"
                aria-label="A smaller version of this task"
                value={choice.title}
                onChange={(event) => onChange(task, { title: event.target.value })}
              />
            )}
          </div>
        )
      })}

      <button type="button" className="btn btn-primary mt-3" disabled={busy} onClick={onFinish}>
        {busy ? 'Saving...' : 'Finish and plan the week'}
      </button>
    </section>
  )
}

// ---------- The page ----------

function Plan() {
  const [params, setParams] = useSearchParams() // keeps ?step=2 and ?week=... in the address
  const [info, setInfo] = useState(null)        // today, this week, next week, which week to plan
  const [reviewWeek, setReviewWeek] = useState(null) // the week before the one we plan
  const [planWeek, setPlanWeek] = useState(null)     // the week we are planning
  const [review, setReview] = useState({ easiest: '', hardest: '', adjustment: '' })
  const [decisions, setDecisions] = useState({})     // what to do with each unfinished task
  const [reloadKey, setReloadKey] = useState(0)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const planStart = params.get('week') || info?.planWeek

  // Ask Django which weeks matter today
  useEffect(() => {
    getNow().then(setInfo).catch((err) => setError(err.message))
  }, [])

  // Load the week we plan and the week before it
  useEffect(() => {
    if (!planStart) return
    let active = true
    setReviewWeek(null)
    setPlanWeek(null)
    setDecisions({})

    Promise.all([getWeek(addDays(planStart, -7)), getWeek(planStart)])
      .then(([reviewData, planData]) => {
        if (!active) return
        setReviewWeek(reviewData)
        setPlanWeek(planData)
        setReview(reviewData.review)
        setError('')
      })
      .catch((err) => {
        if (active) setError(err.message)
      })

    return () => {
      active = false
    }
  }, [planStart, reloadKey])

  function goStep(number) {
    const next = new URLSearchParams(params)
    next.set('step', number)
    setParams(next)
  }

  // Run a change on the server, then show the updated week. Returns true when it worked.
  async function run(action) {
    setError('')
    try {
      setPlanWeek(await action())
      return true
    } catch (err) {
      setError(err.message)
      return false
    }
  }

  function changeDecision(task, changes) {
    setDecisions((old) => ({ ...old, [task.id]: { ...(old[task.id] || { action: 'keep' }), ...changes } }))
  }

  // The end of step 2: close last week (if it can be closed), then go and plan
  async function finishCarryOver() {
    const needsClosing = reviewWeek.ended && !reviewWeek.closed && reviewWeek.tasks.length > 0
    if (!needsClosing) {
      goStep(3)
      return
    }

    setBusy(true)
    setError('')
    try {
      await closeWeek(reviewWeek.weekStart, {
        decisions: Object.entries(decisions).map(([taskId, choice]) => ({ taskId: Number(taskId), ...choice })),
        review,
      })
      setReloadKey((key) => key + 1) // load both weeks again, now with the carried tasks
      goStep(3)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  // ----- What to show -----

  if (!planWeek || !reviewWeek || !info) {
    if (error) {
      return (
        <div className="tg-card tg-empty">
          <i className="bi bi-cloud-slash" aria-hidden="true"></i>
          <h2>We could not load your plan</h2>
          <p>{error}</p>
          <button className="btn btn-primary" onClick={() => window.location.reload()}>Try again</button>
        </div>
      )
    }
    return <div className="tg-card tg-empty"><p>Loading your plan...</p></div>
  }

  const requested = Number(params.get('step'))
  const step = [1, 2, 3].includes(requested) ? requested : reviewWeek.tasks.length > 0 ? 1 : 3
  const isSunday = new Date(info.today + 'T00:00:00').getDay() === 0

  return (
    <>
      <div className="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-3">
        <div>
          <h2 className="tg-heading m-0">Review and plan</h2>
          <div className="tg-muted">
            Planning {shortDate(planWeek.weekStart)} to {shortDate(planWeek.weekEnd)}
          </div>
        </div>
        <div className="tg-chips" role="group" aria-label="Which week to plan">
          <button
            type="button"
            className={`tg-chip${planStart === info.thisWeek ? ' selected' : ''}`}
            onClick={() => setParams({ week: info.thisWeek })}
          >
            This week
          </button>
          <button
            type="button"
            className={`tg-chip${planStart === info.nextWeek ? ' selected' : ''}`}
            onClick={() => setParams({ week: info.nextWeek })}
          >
            Next week
          </button>
        </div>
      </div>

      {isSunday && (
        <div className="tg-notice">It is Sunday, a good day to look back and plan the week ahead.</div>
      )}

      {error && (
        <div className="tg-form-error" role="alert">
          <i className="bi bi-exclamation-circle" aria-hidden="true"></i> {error}
        </div>
      )}

      <StepBar step={step} onGo={goStep} />

      {step === 1 && (
        <LookBack week={reviewWeek} review={review} setReview={setReview} onNext={() => goStep(2)} />
      )}

      {step === 2 && (
        <CarryOver
          week={reviewWeek}
          planStart={planStart}
          decisions={decisions}
          onChange={changeDecision}
          busy={busy}
          onFinish={finishCarryOver}
        />
      )}

      {step === 3 && (
        <WeekDays
          key={planStart}
          week={planWeek}
          planStart={planStart}
          today={info.today}
          onAdd={(title, plannedDate, plannedTime) => run(() => addTask({ title, plannedDate, plannedTime }))}
          onToggle={(task) => run(() => updateTask(task.id, { status: task.status === 'done' ? 'planned' : 'done' }))}
          onMove={(task, days) => run(() => updateTask(task.id, { plannedDate: addDays(task.plannedDate, days) }))}
          onTime={(task, value) => run(() => updateTask(task.id, { plannedTime: value || null }))}
          onDelete={(task) => run(() => deleteTask(task.id))}
          onConfirm={() => run(() => confirmWeek(planStart))}
          onCarry={(task) => run(() => carryTask(task.id, 'next'))}
          onCarryAll={(tasks) =>
            run(async () => {
              let latest
              for (const task of tasks) latest = await carryTask(task.id, 'next')
              return latest
            })
          }
        />
      )}
    </>
  )
}

export default Plan