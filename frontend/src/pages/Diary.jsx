import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { getDiaryMonth, getDiaryMonths, saveMonthReview } from '../api/diary.js'
import WeeklyScoreChart from '../components/WeeklyScoreChart.jsx'
import { shortDate } from '../utils/dates.js'
import '../css/diary.css'

// ---------- Fixed labels (every status has colour + icon + word) ----------

const MOOD_LABELS = {
  happy: { label: 'Happy', emoji: '😊' },
  calm: { label: 'Calm', emoji: '😌' },
  grateful: { label: 'Grateful', emoji: '🙏' },
  tired: { label: 'Tired', emoji: '😴' },
  stressed: { label: 'Stressed', emoji: '😟' },
  sad: { label: 'Sad', emoji: '😢' },
}

const HABIT_STATUS = {
  done: { label: 'Done', icon: 'bi-check-lg', tone: 'done' },
  partly: { label: 'Partly', icon: 'bi-circle-half', tone: 'partly' },
  skipped: { label: 'Skipped', icon: 'bi-dash-lg', tone: 'skipped' },
}

const TREND_STYLE = {
  rising: { icon: 'bi-graph-up-arrow', title: 'Rising' },
  steady: { icon: 'bi-arrow-right', title: 'Steady' },
  falling: { icon: 'bi-graph-down-arrow', title: 'Needs a closer look' },
}

const REVIEW_QUESTIONS = [
  {
    field: 'proudestMoment',
    title: 'Proudest moment',
    label: 'What was your proudest moment this month?',
  },
  {
    field: 'biggestLesson',
    title: 'Biggest lesson',
    label: 'What was your biggest lesson?',
  },
  {
    field: 'nextFocus',
    title: 'Focus for next month',
    label: 'What is one focus for next month?',
  },
]

function hasReviewText(review) {
  if (!review) return false
  return Boolean(
    review.proudestMoment?.trim() ||
    review.biggestLesson?.trim() ||
    review.nextFocus?.trim()
  )
}

function trendSummary({ verdict, from, to }) {
  if (verdict === 'rising') {
    return `Your weekly score climbed from ${from}% to ${to}%. You are keeping more of the promises you make to yourself.`
  }
  if (verdict === 'steady') {
    if (to >= 80) return `You held a strong ${to}% across recent weeks. That is real consistency.`
    return `Your weekly score stayed around ${to}%. Small, finished plans build confidence.`
  }
  if (to >= 80) {
    return `Your weekly score eased from ${from}% to ${to}%, which is still a very strong level.`
  }
  return `Your weekly score slipped from ${from}% to ${to}%. That is information, not failure.`
}

// Highlight matching search words inside diary text without using raw HTML
function HighlightText({ text, query }) {
  const term = query.trim()
  if (!term || !text) return text

  const escaped = term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  const parts = String(text).split(new RegExp(`(${escaped})`, 'gi'))
  return parts.map((part, index) =>
    part.toLowerCase() === term.toLowerCase() ? (
      <mark key={index} className="tg-diary-mark">{part}</mark>
    ) : (
      part
    )
  )
}

// ---------- Left column: search & months ----------

function MonthSidebar({ months, activeMonth, query, onQueryChange, searching }) {
  return (
    <aside className="tg-diary-sidebar" aria-label="Months in your diary">
      <div className="tg-card tg-diary-nav-card">
        <label htmlFor="diary-search" className="form-label tg-label">
          Search your diary
        </label>
        <div className="tg-diary-search-wrap">
          <i className="bi bi-search" aria-hidden="true"></i>
          <input
            id="diary-search"
            type="search"
            className="form-control tg-input tg-diary-search"
            placeholder="Search diary..."
            value={query}
            onChange={(event) => onQueryChange(event.target.value)}
          />
        </div>

        <h2 className="h6 tg-diary-nav-heading mt-4 mb-2">
          {query.trim() ? 'Matching months' : 'Months'}
        </h2>

        {searching ? (
          <p className="tg-muted mb-0">Searching...</p>
        ) : months.length === 0 ? (
          <p className="tg-muted mb-0">
            No months mention &ldquo;{query.trim()}&rdquo;. Try another word.
          </p>
        ) : (
          <ul className="tg-diary-months">
            {months.map((item) => {
              const caption = [
                `${item.checkIns} ${item.checkIns === 1 ? 'check-in' : 'check-ins'}`,
                item.score !== null ? `${item.score}%` : null,
              ]
                .filter(Boolean)
                .join(' · ')
              const isCurrent = item.month === activeMonth
              return (
                <li key={item.month}>
                  <Link
                    to={`/diary/${item.month}`}
                    className={`tg-diary-month-link${isCurrent ? ' active' : ''}`}
                    aria-current={isCurrent ? 'page' : undefined}
                  >
                    <span className="tg-diary-month-top">
                      <span className="tg-diary-month-name">{item.label}</span>
                      {item.inProgress && (
                        <span className="tg-diary-month-tag">Active</span>
                      )}
                    </span>
                    <span className="tg-diary-month-meta">{caption}</span>
                  </Link>
                </li>
              )
            })}
          </ul>
        )}
      </div>
    </aside>
  )
}

// ---------- Section 1: Month at a glance ----------

function GlanceSection({ glance }) {
  const { checkIns, longestStreak, habitsDone, tasksDone, tasksPlanned, score, weeklyScores, trend } = glance
  const trendStyle = trend ? TREND_STYLE[trend.verdict] : null

  return (
    <section className="tg-diary-section" aria-labelledby="diary-glance">
      <h2 id="diary-glance">Month at a glance</h2>

      <div className="row g-3 mb-4">
        <div className="col-sm-6 col-xl-3">
          <div className="tg-diary-stat">
            <div className="tg-stat-label">Days checked in</div>
            <div className="tg-diary-stat-value">{checkIns}</div>
          </div>
        </div>
        <div className="col-sm-6 col-xl-3">
          <div className="tg-diary-stat">
            <div className="tg-stat-label">Best streak</div>
            <div className="tg-diary-stat-value">
              {longestStreak} {longestStreak === 1 ? 'day' : 'days'}
            </div>
          </div>
        </div>
        <div className="col-sm-6 col-xl-3">
          <div className="tg-diary-stat">
            <div className="tg-stat-label">Habits completed</div>
            <div className="tg-diary-stat-value">{habitsDone}</div>
          </div>
        </div>
        <div className="col-sm-6 col-xl-3">
          <div className="tg-diary-stat">
            <div className="tg-stat-label">Tasks finished</div>
            <div className="tg-diary-stat-value">
              {tasksPlanned > 0 ? `${tasksDone} of ${tasksPlanned}` : '–'}
              {score !== null && <span className="tg-diary-stat-sub"> · {score}%</span>}
            </div>
          </div>
        </div>
      </div>

      {trend && trendStyle && (
        <div className={`tg-trend ${trend.verdict}`}>
          <i className={`bi ${trendStyle.icon}`} aria-hidden="true"></i>
          <div>
            <strong>{trendStyle.title}</strong>
            <p className="mb-0">{trendSummary(trend)}</p>
          </div>
        </div>
      )}

      {weeklyScores.length > 0 && (
        <div className="tg-diary-chart-box">
          <WeeklyScoreChart entries={weeklyScores} />
        </div>
      )}
    </section>
  )
}

 
// ---------- Section 2: One day entry ----------

 
    // Tidy what the person typed: no blank lines at the start or end,
// and at most one blank line between paragraphs
const tidy = (text) =>
  String(text || '').replace(/\r\n/g, '\n').trim().replace(/(\n[ \t]*){3,}/g, '\n\n')

function DayEntryCard({ day, query }) {
  const { entry, tasks, habits, areaAnswers } = day
  const mood = entry.mood ? MOOD_LABELS[entry.mood] : null
  const reflectionRows = [
    { label: 'Best part', text: entry.bestPart },
    { label: 'Worst part', text: entry.worstPart },
    { label: 'What I learned', text: entry.learned },
    { label: 'What confused me', text: entry.failedToLearn },
    { label: 'Do differently tomorrow', text: entry.doDifferently },
  ]
    .map((row) => ({ ...row, text: tidy(row.text) }))
    .filter((row) => row.text)

  const groupedAreas = []
  areaAnswers.forEach((item) => {
    let group = groupedAreas.find((g) => g.areaName === item.areaName)
    if (!group) {
      group = { areaName: item.areaName, items: [] }
      groupedAreas.push(group)
    }
    group.items.push(item)
  })

  const hasTasks = tasks.done.length > 0 || tasks.missed.length > 0 || tasks.dropped.length > 0

  return (
    <article id={`day-${day.date}`} className="tg-diary-day">
      <header className="tg-diary-day-head">
        <h3 className="tg-diary-day-title">{day.weekday}, {day.dateLabel}</h3>
        <div className="tg-diary-day-pills">
          {entry.rating && (
            <span className="tg-diary-pill">
              <i className="bi bi-star-fill" aria-hidden="true"></i>
              <span>{entry.rating} / 5</span>
            </span>
          )}
          {mood && (
            <span className="tg-diary-pill">
              <span aria-hidden="true">{mood.emoji}</span>
              <span>{mood.label}</span>
            </span>
          )}
        </div>
      </header>

      <div className="tg-diary-day-body">
        {hasTasks && (
          <div className="tg-diary-block">
            <div className="tg-diary-subhead">Plan and tasks</div>
            <ul className="tg-diary-items">
              {tasks.done.map((task) => (
                <li key={task.id} className="tg-diary-item">
                  <span className="tg-diary-status done">
                    <i className="bi bi-check-lg" aria-hidden="true"></i> Done
                  </span>
                  <span className="tg-diary-item-text">
                    <HighlightText text={task.title} query={query} />
                    {task.isWin && (
                      <span className="tg-diary-inline-badge win">
                        <i className="bi bi-star-fill" aria-hidden="true"></i> Win
                      </span>
                    )}
                    {task.addedLater && (
                      <span className="tg-diary-inline-badge later">
                        <i className="bi bi-plus" aria-hidden="true"></i> Added later
                      </span>
                    )}
                  </span>
                </li>
              ))}
              {tasks.missed.map((task) => (
                <li key={task.id} className="tg-diary-item">
                  <span className="tg-diary-status skipped">
                    <i className="bi bi-dash-lg" aria-hidden="true"></i>{' '}
                    {task.status === 'notDone' ? 'Moved on' : 'Not finished'}
                  </span>
                  <span className="tg-diary-item-text">
                    <HighlightText text={task.title} query={query} />
                    {task.carryCount > 0 && (
                      <span className="tg-diary-inline-badge carried">
                        <i className="bi bi-arrow-right-short" aria-hidden="true"></i> Carried ×{task.carryCount}
                      </span>
                    )}
                  </span>
                </li>
              ))}
              {tasks.dropped.map((task) => (
                <li key={task.id} className="tg-diary-item">
                  <span className="tg-diary-status neutral">
                    <i className="bi bi-arrow-right" aria-hidden="true"></i> Let go
                  </span>
                  <span className="tg-diary-item-text">
                    <HighlightText text={task.title} query={query} />
                  </span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {habits.length > 0 && (
          <div className="tg-diary-block">
            <div className="tg-diary-subhead">Habits</div>
            <ul className="tg-diary-items">
              {habits.map((habit) => {
                const info = HABIT_STATUS[habit.status] || HABIT_STATUS.skipped
                return (
                  <li key={habit.id} className="tg-diary-item">
                    <span className={`tg-diary-status ${info.tone}`}>
                      <i className={`bi ${info.icon}`} aria-hidden="true"></i> {info.label}
                    </span>
                    <span className="tg-diary-item-text">
                      <HighlightText text={habit.name} query={query} />
                      {habit.reason && (
                        <span className="tg-muted"> — <HighlightText text={habit.reason} query={query} /></span>
                      )}
                    </span>
                  </li>
                )
              })}
            </ul>
          </div>
        )}

        {reflectionRows.length > 0 && (
          <div className="tg-diary-block tg-diary-prose">
            <div className="tg-diary-subhead">Evening reflection</div>
            <div className="tg-diary-qa-list">
              {reflectionRows.map((row) => (
                <div key={row.label} className="tg-diary-qa">
                  <div className="tg-diary-qa-q">{row.label}</div>
                  <div className="tg-diary-qa-a">
                    <HighlightText text={row.text} query={query} />
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {groupedAreas.map((group) => (
          <div key={group.areaName} className="tg-diary-block tg-diary-prose">
            <div className="tg-diary-subhead">{group.areaName}</div>
            <div className="tg-diary-qa-list">
              {group.items.map((item, idx) => (
                <div key={idx} className="tg-diary-qa">
                  <div className="tg-diary-qa-q">{item.question}</div>
                  <div className="tg-diary-qa-a">
                    <HighlightText text={tidy(item.answer)} query={query} />
                  </div>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </article>
  )
}
// ---------- Section 3: Wins ----------

function WinsSection({ wins, query }) {
  const hasWins =
    wins.milestones.length > 0 ||
    wins.highWeeks.length > 0 ||
    wins.winTasks.length > 0 ||
    wins.extraDone.length > 0

  return (
    <section className="tg-diary-section" aria-labelledby="diary-wins">
      <h2 id="diary-wins">Wins</h2>
      {!hasWins ? (
        <p className="tg-muted mb-0">
          Star a task on Today, reach a streak milestone, or finish a strong week and it will gather here.
        </p>
      ) : (
        <ul className="tg-diary-bullets">
          {wins.milestones.map((m) => (
            <li key={`m-${m.days}`}>
              <i className="bi bi-award-fill tg-icon-win" aria-hidden="true"></i>
              <span>
                Reached <strong>{m.days} check-in days</strong> on {shortDate(m.date)}.
              </span>
            </li>
          ))}
          {wins.highWeeks.map((w) => (
            <li key={`w-${w.weekStart}`}>
              <i className="bi bi-graph-up-arrow tg-icon-done" aria-hidden="true"></i>
              <span>
                Strong week of {shortDate(w.weekStart)}: <strong>{w.score}%</strong> ({w.tasksDone} of {w.tasksPlanned} tasks).
              </span>
            </li>
          ))}
          {wins.winTasks.map((t) => (
            <li key={`t-${t.id}`}>
              <i className="bi bi-star-fill tg-icon-win" aria-hidden="true"></i>
              <span>
                <HighlightText text={t.title} query={query} />{' '}
                <span className="tg-muted">· {shortDate(t.date)}</span>
              </span>
            </li>
          ))}
          {wins.extraDone.map((t) => (
            <li key={`e-${t.id}`}>
              <i className="bi bi-plus-circle tg-icon-plan" aria-hidden="true"></i>
              <span>
                <span className="tg-muted">Extra finished:</span>{' '}
                <HighlightText text={t.title} query={query} />{' '}
                <span className="tg-muted">· {shortDate(t.date)}</span>
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

// ---------- Section 4: Misses and lessons ----------

function MissesSection({ misses, query }) {
  const hasMisses =
    misses.skippedHabits.length > 0 ||
    misses.droppedTasks.length > 0 ||
    misses.carriedTasks.length > 0 ||
    misses.confusedTopics.length > 0

  return (
    <section className="tg-diary-section" aria-labelledby="diary-misses">
      <h2 id="diary-misses">Misses and lessons</h2>
      <p className="tg-muted mb-3">
        Everything left unfinished is recorded without shame, so you can learn from it and adjust gently.
      </p>

      {!hasMisses ? (
        <p className="tg-muted mb-0">Nothing to unpack here yet.</p>
      ) : (
        <div className="tg-diary-misses-list">
          {misses.skippedHabits.map((h) => (
            <div key={h.habitId} className="tg-diary-lesson-box">
              <i className="bi bi-lightbulb" aria-hidden="true"></i>
              <div>
                <HighlightText text={h.lesson} query={query} />
              </div>
            </div>
          ))}

          {misses.carriedTasks.length > 0 && (
            <div>
              <div className="tg-diary-subhead">Carried more than once</div>
              <ul className="tg-diary-bullets">
                {misses.carriedTasks.map((t) => (
                  <li key={`c-${t.id}`}>
                    <i className="bi bi-arrow-right-circle tg-icon-win" aria-hidden="true"></i>
                    <span>
                      <HighlightText text={t.title} query={query} />{' '}
                      <span className="tg-muted">· carried ×{t.carryCount}</span>
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {misses.droppedTasks.length > 0 && (
            <div>
              <div className="tg-diary-subhead">Let go on purpose</div>
              <ul className="tg-diary-bullets">
                {misses.droppedTasks.map((t) => (
                  <li key={`d-${t.id}`}>
                    <i className="bi bi-dash-circle tg-icon-skipped" aria-hidden="true"></i>
                    <span>
                      <HighlightText text={t.title} query={query} />{' '}
                      <span className="tg-muted">· {shortDate(t.date)}</span>
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {misses.confusedTopics.length > 0 && (
            <div className="tg-diary-prose">
              <div className="tg-diary-subhead">What confused you or felt hard to learn</div>
              <ul className="tg-diary-bullets">
                {misses.confusedTopics.map((item, idx) => (
                  <li key={idx}>
                    <i className="bi bi-question-circle tg-icon-skipped" aria-hidden="true"></i>
                    <span>
                      <strong>{shortDate(item.date)}:</strong>{' '}
                      <HighlightText text={item.text} query={query} />
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </section>
  )
}

// ---------- Section 7: Month review (visible saved entry + edit mode) ----------

function MonthReviewSection({ month, monthLabel, initialReview, query, onSaved }) {
  const [review, setReview] = useState(initialReview)
  const [editing, setEditing] = useState(!hasReviewText(initialReview))
  const [saveState, setSaveState] = useState('idle') // idle | saving | saved | error
  const [saveError, setSaveError] = useState('')
  const timerRef = useRef(null)
  const latestRef = useRef(initialReview)

  useEffect(() => {
    setReview(initialReview)
    latestRef.current = initialReview
    setEditing(!hasReviewText(initialReview))
    setSaveState('idle')
    setSaveError('')
    return () => clearTimeout(timerRef.current)
  }, [month, initialReview])

  async function persist(nextReview, closeAfter = false) {
    clearTimeout(timerRef.current)
    setSaveState('saving')
    setSaveError('')
    try {
      const saved = await saveMonthReview(month, nextReview)
      latestRef.current = saved
      setReview(saved)
      setSaveState('saved')
      if (onSaved) onSaved(saved)
      if (closeAfter && hasReviewText(saved)) {
        setEditing(false)
      }
    } catch (err) {
      setSaveError(err.message)
      setSaveState('error')
    }
  }

  function handleChange(field, value) {
    const next = { ...latestRef.current, [field]: value }
    latestRef.current = next
    setReview(next)
    setSaveState('idle')
    clearTimeout(timerRef.current)
    timerRef.current = setTimeout(() => persist(latestRef.current, false), 800)
  }

  let statusText = 'Your answers save automatically as you type.'
  let statusIcon = 'bi-cloud-check'
  if (saveState === 'saving') {
    statusText = 'Saving...'
    statusIcon = 'bi-arrow-repeat'
  } else if (saveState === 'saved') {
    statusText = `Saved to your ${monthLabel} diary`
    statusIcon = 'bi-check-circle'
  } else if (saveState === 'error') {
    statusText = `Could not save. ${saveError}`
    statusIcon = 'bi-exclamation-circle'
  }

  const filledQuestions = REVIEW_QUESTIONS.filter((q) => review[q.field]?.trim())

  return (
    <section className="tg-diary-section tg-diary-review" aria-labelledby="diary-review">
      <div className="tg-diary-review-head">
        <div>
          <h2 id="diary-review">Month review</h2>
          <p className="tg-muted tg-diary-prose mb-0">
            Three optional questions to close {monthLabel} in your own words.
          </p>
        </div>

        {!editing && filledQuestions.length > 0 && (
          <button
            type="button"
            className="btn btn-outline-primary tg-diary-edit-btn"
            onClick={() => {
              setSaveState('idle')
              setEditing(true)
            }}
          >
            <i className="bi bi-pencil" aria-hidden="true"></i> Edit review
          </button>
        )}
      </div>

      {!editing && filledQuestions.length > 0 ? (
        <div className="tg-diary-saved-review">
          <div className="tg-diary-saved-badge">
            <i className="bi bi-journal-check" aria-hidden="true"></i>
            <span>Saved in your {monthLabel} diary</span>
          </div>

          <div className="tg-diary-qa-list tg-diary-prose">
            {filledQuestions.map((q) => (
              <div key={q.field} className="tg-diary-qa">
                <div className="tg-diary-qa-q">{q.title}</div>
                <div className="tg-diary-qa-a">
                  <HighlightText text={review[q.field]} query={query} />
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <>
          <div className="tg-diary-prose mt-3">
            {REVIEW_QUESTIONS.map((q) => (
              <div className="mb-4" key={q.field}>
                <label htmlFor={`review-${q.field}`} className="form-label tg-label">
                  {q.label}
                </label>
                <textarea
                  id={`review-${q.field}`}
                  className="form-control tg-input tg-textarea"
                  rows={3}
                  value={review[q.field] || ''}
                  onChange={(event) => handleChange(q.field, event.target.value)}
                  onBlur={() => {
                    clearTimeout(timerRef.current)
                    persist(latestRef.current, false)
                  }}
                />
              </div>
            ))}
          </div>

          <div className={`tg-saverow ${saveState}`}>
            <span className="tg-saverow-text">
              <i className={`bi ${statusIcon}`} aria-hidden="true"></i> {statusText}
            </span>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => persist(latestRef.current, true)}
              disabled={saveState === 'saving'}
            >
              {saveState === 'error' ? 'Try again' : 'Save review'}
            </button>
          </div>
        </>
      )}

      <p className="tg-diary-privacy">
        <i className="bi bi-lock" aria-hidden="true"></i> Your reflections belong only to you.
      </p>
    </section>
  )
}

// ---------- The Diary page ----------

function Diary() {
  const { month: routeMonth } = useParams()
  const navigate = useNavigate()

  const [monthsInfo, setMonthsInfo] = useState(null)
  const [query, setQuery] = useState('')
  const [searching, setSearching] = useState(false)
  const [diary, setDiary] = useState(null)
  const [error, setError] = useState('')
  const routeMonthRef = useRef(routeMonth)
  routeMonthRef.current = routeMonth

  // Redirect /diary to the latest month as soon as we know what it is
  useEffect(() => {
    if (!routeMonth && monthsInfo?.latestMonth) {
      navigate(`/diary/${monthsInfo.latestMonth}`, { replace: true })
    }
  }, [routeMonth, monthsInfo, navigate])

  // Load the list of months (and re-run when the search word changes)
  useEffect(() => {
    let active = true
    const delay = query.trim() ? 250 : 0
    if (query.trim()) setSearching(true)

    const timer = setTimeout(() => {
      getDiaryMonths(query)
        .then((result) => {
          if (!active) return
          setMonthsInfo(result)
          setSearching(false)
          if (!routeMonthRef.current && result.latestMonth) {
            navigate(`/diary/${result.latestMonth}`, { replace: true })
          }
        })
        .catch((err) => {
          if (!active) return
          setSearching(false)
          setError(err.message)
        })
    }, delay)

    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [query, navigate])

  // Load the selected month's diary
  useEffect(() => {
    if (!routeMonth) return
    let active = true
    setDiary(null)
    setError('')

    getDiaryMonth(routeMonth)
      .then((result) => {
        if (active) setDiary(result)
      })
      .catch((err) => {
        if (active) setError(err.message)
      })

    return () => {
      active = false
    }
  }, [routeMonth])

  function jumpToDay(dateValue) {
    if (!dateValue) return
    const target = document.getElementById(`day-${dateValue}`)
    if (target) {
      const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
      target.scrollIntoView({ behavior: reduced ? 'auto' : 'smooth', block: 'start' })
    }
  }

  if (error && !diary) {
    return (
      <div className="tg-card tg-empty">
        <i className="bi bi-cloud-slash" aria-hidden="true"></i>
        <h2>We could not open your diary</h2>
        <p>{error}</p>
        <button type="button" className="btn btn-primary" onClick={() => window.location.reload()}>
          Try again
        </button>
      </div>
    )
  }

  if (!monthsInfo || (!routeMonth && monthsInfo.latestMonth) || !diary) {
    return (
      <div className="tg-card tg-empty">
        <p className="mb-0">Opening your monthly diary...</p>
      </div>
    )
  }

  return (
    <div className="row g-4 tg-diary-layout">
      <div className="col-lg-3">
        <MonthSidebar
          months={monthsInfo.months}
          activeMonth={diary.month}
          query={query}
          onQueryChange={setQuery}
          searching={searching}
        />
      </div>

      <div className="col-lg-9">
        <article className="tg-card tg-diary-paper">
          <header className="tg-diary-toolbar">
            <div className="tg-diary-toolbar-main">
              <div className="tg-diary-title-row">
                <h2 className="tg-diary-heading">{diary.label}</h2>
                {diary.inProgress && (
                  <span className="tg-diary-writing-badge">
                    <i className="bi bi-pencil" aria-hidden="true"></i> Still being written
                  </span>
                )}
              </div>
              <p className="tg-muted mb-0">
                {diary.inProgress
                  ? 'This month is still being written. New check-ins appear here automatically.'
                  : 'Written from your own plans, habits and evening check-ins.'}
              </p>
            </div>

            <div className="tg-diary-actions">
              {diary.days.length > 0 && (
                <div>
                  <label htmlFor="jump-to-day" className="visually-hidden">
                    Jump to day
                  </label>
                  <select
                    key={diary.month}
                    id="jump-to-day"
                    className="form-select tg-day-picker"
                    defaultValue=""
                    onChange={(event) => jumpToDay(event.target.value)}
                  >
                    <option value="">Jump to day...</option>
                    {diary.days.map((day) => (
                      <option key={day.date} value={day.date}>
                        {day.weekday}, {day.dateLabel}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <button
                type="button"
                className="btn btn-outline-primary"
                onClick={() => window.print()}
              >
                <i className="bi bi-printer" aria-hidden="true"></i> Download PDF
              </button>
            </div>
          </header>

          {diary.isEmpty ? (
            <div className="tg-empty">
              <i className="bi bi-journal-richtext" aria-hidden="true"></i>
              <h3>This month has no entries yet</h3>
              <p>
                Check in on the Today page or plan your week, and your monthly diary will take shape here.
              </p>
              <Link to="/today" className="btn btn-primary">Go to Today</Link>
            </div>
          ) : (
            <>
              <GlanceSection glance={diary.glance} />

              <section className="tg-diary-section" aria-labelledby="diary-days">
                <h2 id="diary-days">Day by day</h2>
                {diary.days.length === 0 ? (
                  <p className="tg-muted mb-0">No daily entries recorded in this month yet.</p>
                ) : (
                  <div className="tg-diary-days">
                    {diary.days.map((day) => (
                      <DayEntryCard key={day.date} day={day} query={query} />
                    ))}
                  </div>
                )}
              </section>

              <WinsSection wins={diary.wins} query={query} />

              <MissesSection misses={diary.missesAndLessons} query={query} />

              <section className="tg-diary-section" aria-labelledby="diary-learned">
                <h2 id="diary-learned">What I learned this month</h2>
                {diary.learned.length === 0 ? (
                  <p className="tg-muted mb-0">
                    Anything you write under &ldquo;What did you learn today?&rdquo; will collect here as a dated list.
                  </p>
                ) : (
                  <ul className="tg-diary-bullets tg-diary-prose">
                    {diary.learned.map((item) => (
                      <li key={item.date}>
                        <i className="bi bi-journal-check tg-icon-done" aria-hidden="true"></i>
                        <span>
                          <strong>{item.label}:</strong>{' '}
                          <HighlightText text={item.text} query={query} />
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </section>

              {diary.lookBack && (
                <section className="tg-diary-section" aria-labelledby="diary-lookback">
                  <h2 id="diary-lookback">Looking back</h2>
                  <p className="tg-diary-lookback tg-diary-prose mb-0">{diary.lookBack}</p>
                </section>
              )}

              <MonthReviewSection
                month={diary.month}
                monthLabel={diary.label}
                initialReview={diary.review}
                query={query}
                onSaved={(savedReview) =>
                  setDiary((prev) => (prev ? { ...prev, review: savedReview } : prev))
                }
              />
            </>
          )}
        </article>
      </div>
    </div>
  )
}

export default Diary