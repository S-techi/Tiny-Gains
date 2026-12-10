import { useEffect, useRef, useState } from 'react'
import { useAuth } from '../context/AuthContext.jsx'
import { getToday, saveToday, setHabitStatus } from '../api/today.js'
import TodayPlan from '../components/TodayPlan.jsx'

// ---------- Fixed lists used on the page ----------

const STATUSES = [
  { value: 'done', label: 'Done', icon: 'bi-check-lg' },
  { value: 'partly', label: 'Partly', icon: 'bi-circle-half' },
  { value: 'skipped', label: 'Skipped', icon: 'bi-dash-lg' },
]

const REASONS = ['Tired', 'Forgot', 'No time', 'No motivation', 'Other']

const MOODS = [
  { value: 'happy', label: 'Happy', emoji: '😊' },
  { value: 'calm', label: 'Calm', emoji: '😌' },
  { value: 'grateful', label: 'Grateful', emoji: '🙏' },
  { value: 'tired', label: 'Tired', emoji: '😴' },
  { value: 'stressed', label: 'Stressed', emoji: '😟' },
  { value: 'sad', label: 'Sad', emoji: '😢' },
]

// The field names match what Django expects
const QUESTIONS = [
  { field: 'bestPart', label: 'What was the best part of your day?' },
  { field: 'worstPart', label: 'What was the worst part?' },
  { field: 'learned', label: 'What did you learn today?' },
  { field: 'failedToLearn', label: 'What did you fail to learn, or what confused you?' },
  { field: 'doDifferently', label: 'What is one thing you will do differently tomorrow?' },
]

const DAY_NAMES = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

// ---------- Small helpers ----------

function greeting() {
  const hour = new Date().getHours()
  if (hour < 12) return 'Good morning'
  if (hour < 18) return 'Good afternoon'
  return 'Good evening'
}

// '2026-12-07' -> 'Monday 7 December'
function prettyDate(iso) {
  return new Date(iso + 'T00:00:00').toLocaleDateString('en-GB', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  })
}

// The date a few days before another date, written like '2026-12-04'
function daysBefore(iso, days) {
  const date = new Date(iso + 'T00:00:00')
  date.setDate(date.getDate() - days)
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${month}-${day}`
}

// One question with a big writing box
function Question({ id, label, value, onChange, onBlur }) {
  return (
    <div className="mb-3">
      <label htmlFor={id} className="form-label tg-label">{label}</label>
      <textarea
        id={id}
        className="form-control tg-input tg-textarea"
        rows={3}
        value={value || ''}
        onChange={(event) => onChange(event.target.value)}
        onBlur={onBlur}
      />
    </div>
  )
}

// The save status and a Save button, shown right under the writing boxes
function SaveRow({ state, message, onSave }) {
  let text = 'Everything you write here is saved for you as you type.'
  let icon = 'bi-cloud-check'
  if (state === 'saving') {
    text = 'Saving...'
    icon = 'bi-arrow-repeat'
  }
  if (state === 'saved') {
    text = 'Saved just now'
    icon = 'bi-check-circle'
  }
  if (state === 'error') {
    text = `Could not save. ${message}`
    icon = 'bi-exclamation-circle'
  }

  return (
    <div className={`tg-saverow ${state}`}>
      <span className="tg-saverow-text">
        <i className={`bi ${icon}`} aria-hidden="true"></i> {text}
      </span>
      <button type="button" className="btn btn-primary" onClick={onSave} disabled={state === 'saving'}>
        {state === 'error' ? 'Try again' : 'Save my day'}
      </button>
    </div>
  )
}

// One habit with its Done / Partly / Skipped buttons
function HabitRow({ habit, onChoose }) {
  const details = [habit.cue, habit.tinyVersion && `Tiny version: ${habit.tinyVersion}`]
    .filter(Boolean)
    .join(' · ')

  return (
    <div className="tg-habit">
      <div>
        <div className="tg-habit-name">{habit.name}</div>
        {details && <div className="tg-habit-meta">{details}</div>}
      </div>

      <div className="tg-status-group" role="group" aria-label={`Status for ${habit.name}`}>
        {STATUSES.map((status) => (
          <button
            key={status.value}
            type="button"
            className={`tg-status ${status.value}${habit.status === status.value ? ' selected' : ''}`}
            aria-pressed={habit.status === status.value}
            onClick={() => onChoose(habit, status.value, null)}
          >
            <i className={`bi ${status.icon}`} aria-hidden="true"></i>
            {status.label}
          </button>
        ))}
      </div>

      {habit.status === 'skipped' && (
        <div className="tg-reasons">
          <span className="tg-habit-meta">Why? (optional)</span>
          {REASONS.map((reason) => (
            <button
              key={reason}
              type="button"
              className={`tg-chip${habit.reason === reason ? ' selected' : ''}`}
              onClick={() => onChoose(habit, 'skipped', reason)}
            >
              {reason}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

// ---------- The page ----------

function Today() {
  const { user, setStreak } = useAuth()

  const [data, setData] = useState(null)        // everything Django sent for this day
  const [entry, setEntry] = useState(null)      // the reflection, as you are typing it
  const [answers, setAnswers] = useState({})    // answers to the growth-area questions
  const [viewDate, setViewDate] = useState('')  // '' means today, otherwise a past day
  const [todayDate, setTodayDate] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [saveState, setSaveState] = useState('') // '', 'saving', 'saved' or 'error'
  const [saveMessage, setSaveMessage] = useState('') // why the last save failed

  const timer = useRef(null)                     // the "save in a moment" timer
  const pending = useRef({ entry: {}, answers: {} }) // changes not sent to Django yet
  const retries = useRef(0)                       // how many times we tried again after a failure
  const flushRef = useRef(null)                   // always points to the newest save function

  // Load the day whenever we open the page or pick another day
  useEffect(() => {
    let active = true
    setLoading(true)
    setError('')

    getToday(viewDate)
      .then((result) => {
        if (!active) return
        setData(result)
        setEntry(result.entry)
        setAnswers(Object.fromEntries((result.area?.prompts || []).map((p) => [p.id, p.answer])))
        setStreak(result.streak)
        if (result.isToday) setTodayDate(result.date)
        setSaveState('')
        setLoading(false)
      })
      .catch((err) => {
        if (!active) return
        setError(err.message)
        setLoading(false)
      })

    return () => {
      active = false
    }
  }, [viewDate, setStreak])

  // ----- Saving the reflection -----

  // Send every change that is waiting to Django
  async function flush() {
    clearTimeout(timer.current)
    const changedEntry = pending.current.entry
    const changedAnswers = pending.current.answers
    if (Object.keys(changedEntry).length === 0 && Object.keys(changedAnswers).length === 0) return

    pending.current = { entry: {}, answers: {} }
    try {
      const result = await saveToday({
        date: data.date,
        entry: changedEntry,
        answers: Object.entries(changedAnswers).map(([promptId, answer]) => ({
          promptId: Number(promptId),
          answer,
        })),
      })
      setData((old) => ({
        ...old,
        streak: result.streak,
        dayNumber: result.dayNumber,
        progress: result.progress,
      }))
      setStreak(result.streak)
      retries.current = 0
      setSaveMessage('')
      setSaveState('saved')
    } catch (err) {
      // Your words stay on the page. Keep them waiting so the next save sends them too.
      pending.current = {
        entry: { ...changedEntry, ...pending.current.entry },
        answers: { ...changedAnswers, ...pending.current.answers },
      }
      setSaveMessage(err.message || 'Something went wrong. Please try again.')
      setSaveState('error')

      // Try again by itself a few times, in case the server was only busy for a moment
      if (retries.current < 3) {
        retries.current += 1
        timer.current = setTimeout(flush, 5000)
      }
    }
  }

  // Save about one second after you stop typing
  function queueSave() {
    setSaveState('saving')
    clearTimeout(timer.current)
    timer.current = setTimeout(flush, 800)
  }

  function changeEntry(field, value) {
    setEntry((old) => ({ ...old, [field]: value }))
    pending.current.entry[field] = value
    queueSave()
  }

  function changeAnswer(promptId, value) {
    setAnswers((old) => ({ ...old, [promptId]: value }))
    pending.current.answers[promptId] = value
    queueSave()
  }

  // The "Save my day" button
  async function saveNow() {
    const waiting = Object.keys(pending.current.entry).length + Object.keys(pending.current.answers).length
    if (waiting === 0) {
      setSaveState('saved') // nothing is waiting, so everything is already saved
      return
    }
    retries.current = 0
    setSaveState('saving')
    await flush()
  }

  // Keep a pointer to the newest save function, so the effects below always call the latest one
  useEffect(() => {
    flushRef.current = flush
  })

  // Save what is waiting when you leave the page or switch to another tab
  useEffect(() => {
    function waiting() {
      return Object.keys(pending.current.entry).length + Object.keys(pending.current.answers).length
    }
    function onHide() {
      if (document.visibilityState === 'hidden' && flushRef.current) flushRef.current()
    }
    function onLeave(event) {
      if (waiting() > 0) {
        event.preventDefault() // the browser asks "Leave site?", so nothing is lost by accident
        event.returnValue = ''
      }
    }
    document.addEventListener('visibilitychange', onHide)
    window.addEventListener('beforeunload', onLeave)
    return () => {
      document.removeEventListener('visibilitychange', onHide)
      window.removeEventListener('beforeunload', onLeave)
      if (flushRef.current) flushRef.current() // leaving this page: send anything still waiting
    }
  }, [])

  // ----- Habits -----

  async function chooseHabit(habit, status, reason) {
    setNotice('')
    // Show the new choice straight away, then tell Django
    setData((old) => ({
      ...old,
      habits: old.habits.map((h) => (h.id === habit.id ? { ...h, status, reason } : h)),
    }))

    try {
      await setHabitStatus({ habitId: habit.id, date: data.date, status, reason })
      // Ask again, so the streak and the progress line are up to date
      const fresh = await getToday(viewDate)
      setData((old) => ({
        ...old,
        habits: fresh.habits,
        streak: fresh.streak,
        dayNumber: fresh.dayNumber,
        progress: fresh.progress,
      }))
      setStreak(fresh.streak)
    } catch (err) {
      setNotice(err.message)
      // Put the old choice back
      setData((old) => ({
        ...old,
        habits: old.habits.map((h) => (h.id === habit.id ? habit : h)),
      }))
    }
  }

  // ----- Tasks: ask Django again for the tasks, the progress line, the week and the streak -----

  async function refreshPlan() {
    const fresh = await getToday(viewDate)
    setData((old) => ({
      ...old,
      tasks: fresh.tasks,
      week: fresh.week,
      streak: fresh.streak,
      dayNumber: fresh.dayNumber,
      progress: fresh.progress,
    }))
    setStreak(fresh.streak)
  }

  // ----- Picking another day -----

  async function changeDay(newDate) {
    await flush() // save anything waiting for the day we are leaving
    setViewDate(newDate)
  }

  // ----- What to show -----

  if (!data) {
    if (error) {
      return (
        <div className="tg-card tg-empty">
          <i className="bi bi-cloud-slash" aria-hidden="true"></i>
          <h2>We could not load your day</h2>
          <p>{error}</p>
          <button className="btn btn-primary" onClick={() => window.location.reload()}>
            Try again
          </button>
        </div>
      )
    }
    return <div className="tg-card tg-empty"><p>Loading your day...</p></div>
  }

  const { habits, progress, area } = data
  const weekdayIndex = (new Date(data.date + 'T00:00:00').getDay() + 6) % 7 // Monday = 0
  const saveText = {
    saving: 'Saving...',
    saved: 'Saved just now',
    error: 'Could not save yet. Your words are kept here.',
  }[saveState]

  // The choices for "fill in a past day": today and up to 7 days back
  const dayOptions = todayDate
    ? [0, 1, 2, 3, 4, 5, 6, 7].map((back) => ({
        value: back === 0 ? '' : daysBefore(todayDate, back),
        label: back === 0 ? 'Today' : back === 1 ? 'Yesterday' : prettyDate(daysBefore(todayDate, back)),
      }))
    : []

  return (
    <>
      <div className="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-3">
        <h2 className="tg-heading m-0">
          {greeting()}, {user.name}
        </h2>
        {dayOptions.length > 0 && (
          <select
            className="form-select tg-day-picker"
            aria-label="Choose a day to fill in"
            value={viewDate}
            onChange={(event) => changeDay(event.target.value)}
          >
            {dayOptions.map((option) => (
              <option key={option.label} value={option.value}>{option.label}</option>
            ))}
          </select>
        )}
      </div>

      {!data.isToday && (
        <div className="tg-notice">
          You are filling in {prettyDate(data.date)}.
          <button type="button" className="btn btn-link" onClick={() => changeDay('')}>
            Back to today
          </button>
        </div>
      )}

      {notice && (
        <div className="tg-form-error" role="alert">
          <i className="bi bi-exclamation-circle" aria-hidden="true"></i> {notice}
        </div>
      )}

      {/* The progress line */}
      <div className="tg-progress">
        <i className="bi bi-flower2" aria-hidden="true"></i>
        <span>
          {data.isToday && `Day ${data.dayNumber} · `}
          {progress.habitsDone} of {progress.habitsTotal} habits done
          {progress.tasksTotal > 0 && ` · ${progress.tasksDone} of ${progress.tasksTotal} tasks done`}
        </span>
        <span className="tg-saved" aria-live="polite">{saveText}</span>
      </div>

      <div className="row g-4">
        {/* ----- Left column ----- */}
        <div className="col-lg-8">
          <TodayPlan
            tasks={data.tasks}
            date={data.date}
            isToday={data.isToday}
            onChanged={refreshPlan}
          />

          <section className="tg-card mb-4">
            <h2>Your habits</h2>
            {habits.length === 0 ? (
              <p className="tg-muted m-0">
                Your habits will appear here once you have set up your growth area.
              </p>
            ) : (
              habits.map((habit) => (
                <HabitRow key={habit.id} habit={habit} onChoose={chooseHabit} />
              ))
            )}
          </section>

          <section className="tg-card mb-4">
            <h2>Your day</h2>
            <p className="tg-muted">Every question is optional. Write as much or as little as you like.</p>

            <div className="mb-4">
              <div className="tg-label mb-2" id="rating-label">How did your day go?</div>
              <div className="tg-rating" role="group" aria-labelledby="rating-label">
                {[1, 2, 3, 4, 5].map((number) => (
                  <button
                    key={number}
                    type="button"
                    className={`tg-rating-btn${entry.rating === number ? ' selected' : ''}`}
                    aria-pressed={entry.rating === number}
                    aria-label={`${number} out of 5`}
                    onClick={() => { changeEntry('rating', number); flush() }}
                  >
                    {number}
                  </button>
                ))}
              </div>
            </div>

            <div className="mb-4">
              <div className="tg-label mb-2" id="mood-label">How are you feeling?</div>
              <div className="tg-moods" role="group" aria-labelledby="mood-label">
                {MOODS.map((mood) => (
                  <button
                    key={mood.value}
                    type="button"
                    className={`tg-chip${entry.mood === mood.value ? ' selected' : ''}`}
                    aria-pressed={entry.mood === mood.value}
                    onClick={() => { changeEntry('mood', mood.value); flush() }}
                  >
                    <span aria-hidden="true">{mood.emoji}</span> {mood.label}
                  </button>
                ))}
              </div>
            </div>

            {QUESTIONS.map((question) => (
              <Question
                key={question.field}
                id={question.field}
                label={question.label}
                value={entry[question.field]}
                onChange={(value) => changeEntry(question.field, value)}
                onBlur={flush}
              />
            ))}

            <SaveRow state={saveState} message={saveMessage} onSave={saveNow} />
          </section>

          {area && (
            <section className="tg-card mb-4">
              <h2>Questions for {area.name}</h2>
              {area.prompts.map((prompt) => (
                <Question
                  key={prompt.id}
                  id={`prompt-${prompt.id}`}
                  label={prompt.text}
                  value={answers[prompt.id]}
                  onChange={(value) => changeAnswer(prompt.id, value)}
                  onBlur={flush}
                />
              ))}

              <SaveRow state={saveState} message={saveMessage} onSave={saveNow} />
            </section>
          )}
        </div>

        {/* ----- Right column ----- */}
        <div className="col-lg-4">
          <div className="tg-sticky">
            <section className="tg-card tg-streak-card mb-4">
              <div className="tg-streak-number">{data.streak}</div>
              <div>{data.streak === 1 ? 'day in a row' : 'days in a row'}</div>
              <p className="tg-muted mt-2 mb-0">
                {data.streak === 0
                  ? 'Check in today to start your streak.'
                  : "Missing once is fine. Let's not miss twice."}
              </p>
            </section>

            <section className="tg-card mb-4">
              <h2>This week</h2>
              <div className="tg-week">
                {['M', 'T', 'W', 'T', 'F', 'S', 'S'].map((letter, index) => (
                  <span
                    key={index}
                    className={`tg-day${index === weekdayIndex ? ' today' : ''}`}
                    aria-label={DAY_NAMES[index] + (index === weekdayIndex ? ' (this day)' : '')}
                  >
                    {letter}
                  </span>
                ))}
              </div>
              <p className="tg-muted mb-0">
                {data.week.tasksPlanned > 0
                  ? `${data.week.tasksDone} of ${data.week.tasksPlanned} planned tasks done${
                      data.week.scoreSoFar !== null ? ` · ${data.week.scoreSoFar}%` : ''
                    }`
                  : 'Your weekly score appears once you have planned your week.'}
              </p>
            </section>

            {area?.identityStatement && (
              <section className="tg-card tg-identity">{area.identityStatement}</section>
            )}
          </div>
        </div>
      </div>
    </>
  )
}

export default Today