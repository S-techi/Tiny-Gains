import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext.jsx'
import { getProgress } from '../api/progress.js'
import DailyProgressChart from '../components/DailyProgressChart.jsx'
import Heatmap from '../components/Heatmap.jsx'
import WeeklyScoreChart from '../components/WeeklyScoreChart.jsx'

// ---------- Words for the page ----------

const TREND_STYLE = {
  rising: { icon: 'bi-graph-up-arrow', title: 'Rising' },
  steady: { icon: 'bi-arrow-right', title: 'Steady' },
  falling: { icon: 'bi-graph-down-arrow', title: 'Needs a closer look' },
}

function trendMessage({ verdict, from, to }) {
  if (verdict === 'rising') {
    return `Your weekly score climbed from ${from}% to ${to}% this month. You are keeping more of the promises you make to yourself. This is exactly how habits are built. Keep going!`
  }
  if (verdict === 'steady') {
    if (to >= 80) return `You held a strong ${to}% all month. That is real consistency. Ready to add a small challenge?`
    return `Your score stayed around ${to}%. Try planning fewer tasks next week and finish them all. Small, finished plans build confidence.`
  }
  // Falling. If the level is still very good, say so.
  if (to >= 80) {
    return `Your weekly score eased from ${from}% to ${to}% this month. That is still an excellent level, so this is only a gentle nudge to notice what changed.`
  }
  return `Your weekly score slipped from ${from}% to ${to}% this month. That is information, not failure. Let's find what changed.`
}

function suggestionText(item) {
  if (item.key === 'tooMany') {
    return `You planned about ${item.perWeek} tasks a week. Try about ${item.suggest} next week, which is around 25% fewer.`
  }
  if (item.key === 'hardDay') {
    return `${item.day} is the day most tasks were left unfinished (${item.misses} so far). Try giving that day fewer tasks.`
  }
  if (item.key === 'carried') {
    return `${item.count} ${item.count === 1 ? 'task keeps' : 'tasks keep'} being carried over. Make ${item.count === 1 ? 'it' : 'them'} smaller, or let ${item.count === 1 ? 'it' : 'them'} go.`
  }
  return `Your days have felt heavier lately, with an average of ${item.average} out of 5. Be gentle with yourself and plan a lighter week.`
}

// How this week compares with the same point last week, said kindly
function compareText(now, before) {
  if (now > before) return `, up from ${before} at this point last week`
  if (now < before) return `. Last week at this point it was ${before}, and every week is different`
  if (before > 0) return ', the same as at this point last week'
  return ''
}

function weekSentence(week) {
  const last = week.lastSoFar
  if (week.habitsPossible > 0) {
    return `You completed ${week.habitsDone} of ${week.habitsPossible} habits this week${compareText(week.habitsDone, last.habitsDone)}.`
  }
  if (week.tasksFinished > 0 || last.tasksFinished > 0) {
    const count = week.tasksFinished
    return `You finished ${count} ${count === 1 ? 'task' : 'tasks'} this week${compareText(count, last.tasksFinished)}.`
  }
  return 'Your weekly summary appears once you have checked in for a few days.'
}

// The biggest milestone already celebrated in this browser (0 if none, or if storage is blocked)
function readSeen(key) {
  try {
    return Number(localStorage.getItem(key)) || 0
  } catch {
    return 0
  }
}

// A milestone is celebrated once. We remember the biggest one already shown in this browser.
function newMilestone(userId, reached) {
  const top = reached.length > 0 ? Math.max(...reached) : 0
  if (top === 0) return 0

  const key = `tg-milestone-seen-${userId}`
  if (top <= readSeen(key)) return 0

  try {
    localStorage.setItem(key, String(top))
  } catch {
    // The celebration still shows, it just might show again next time
  }
  return top
}

// ---------- Small pieces ----------

function StatCard({ label, value, caption }) {
  return (
    <div className="tg-card tg-stat">
      <div className="tg-stat-label">{label}</div>
      <div className="tg-stat-value">{value}</div>
      <div className="tg-stat-caption">{caption}</div>
    </div>
  )
}

function TrendBanner({ trend }) {
  const style = TREND_STYLE[trend.verdict]
  return (
    <div className={`tg-trend ${trend.verdict}`}>
      <i className={`bi ${style.icon}`} aria-hidden="true"></i>
      <div>
        <strong>{style.title}</strong>
        <p className="mb-0">{trendMessage(trend)}</p>
      </div>
    </div>
  )
}

function NeedsChange({ items }) {
  return (
    <section className="tg-card mb-4">
      <h2>What needs to change?</h2>
      <p className="tg-muted">
        A slower few weeks is information, not failure. Here is what your own plans suggest.
      </p>
      <ul className="tg-needs">
        {items.length === 0 ? (
          <li>
            <i className="bi bi-lightbulb" aria-hidden="true"></i>
            <span>Life gets busy and weeks vary. A lighter plan that you finish is a good place to start.</span>
          </li>
        ) : (
          items.map((item) => (
            <li key={item.key}>
              <i className="bi bi-lightbulb" aria-hidden="true"></i>
              <span>{suggestionText(item)}</span>
            </li>
          ))
        )}
      </ul>
      <Link to="/plan?step=3" className="btn btn-primary">Plan a lighter week</Link>
    </section>
  )
}

function Milestones({ milestones }) {
  const { days, reached, next } = milestones
  return (
    <section className="tg-card mb-4">
      <h2>Milestones</h2>
      <p className="tg-muted">
        You have shown up on {days} {days === 1 ? 'day' : 'days'}.{' '}
        {next ? `Your next milestone is ${next} days.` : 'You have reached every milestone. Wonderful.'}
      </p>
      <div className="tg-milestones">
        {milestones.all.map((number) => {
          const done = reached.includes(number)
          return (
            <div key={number} className={`tg-milestone${done ? ' reached' : ''}`}>
              <i className={`bi ${done ? 'bi-award-fill' : 'bi-lock'}`} aria-hidden="true"></i>
              <strong>{number} days</strong>
              <span>{done ? 'Reached' : 'Still to come'}</span>
            </div>
          )
        })}
      </div>
    </section>
  )
}

// ---------- The page ----------

function Progress() {
  const { user } = useAuth()
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [celebrate, setCelebrate] = useState(0) // the milestone to celebrate now, or 0

  useEffect(() => {
    let active = true
    getProgress()
      .then((result) => {
        if (!active) return
        setData(result)
        setCelebrate(newMilestone(user?.id ?? 'me', result.milestones.reached))
      })
      .catch((err) => {
        if (active) setError(err.message)
      })
    return () => {
      active = false
    }
  }, [user?.id])

  if (!data) {
    if (error) {
      return (
        <div className="tg-card tg-empty">
          <i className="bi bi-cloud-slash" aria-hidden="true"></i>
          <h2>We could not load your progress</h2>
          <p>{error}</p>
          <button className="btn btn-primary" onClick={() => window.location.reload()}>Try again</button>
        </div>
      )
    }
    return <div className="tg-card tg-empty"><p>Loading your progress...</p></div>
  }

  const { streak, week, weeklyScores, trend, needsChange, garden, milestones } = data
  const falling = trend && trend.verdict === 'falling'
  const recentDays = garden.days.filter((day) => !day.future).slice(-14) // the last 14 days up to today

  return (
    <>
      <h2 className="tg-heading mb-3">Your progress</h2>

      {celebrate > 0 && (
        <div className="tg-celebrate" role="status">
          <i className="bi bi-stars" aria-hidden="true"></i>
          <span>
            You have shown up on {celebrate} days. That is a real milestone, and it belongs to you.
          </span>
          <button type="button" className="btn btn-link" onClick={() => setCelebrate(0)}>Close</button>
        </div>
      )}

      <div className="row g-3 mb-4">
        <div className="col-md-6 col-xl-3">
          <StatCard
            label="Current streak"
            value={`${streak.current} ${streak.current === 1 ? 'day' : 'days'}`}
            caption="Missing once is fine. Let's not miss twice."
          />
        </div>
        <div className="col-md-6 col-xl-3">
          <StatCard
            label="Longest streak"
            value={`${streak.longest} ${streak.longest === 1 ? 'day' : 'days'}`}
            caption={streak.longest > 0 && streak.current === streak.longest ? 'You are on your best run.' : 'Your best run so far'}
          />
        </div>
        <div className="col-md-6 col-xl-3">
          <StatCard
            label="Habits this week"
            value={week.habitsPossible > 0 ? `${week.habitsDone} of ${week.habitsPossible}` : '–'}
            caption={week.habitsPossible > 0 ? 'Done so far this week' : 'Add habits to see this'}
          />
        </div>
        <div className="col-md-6 col-xl-3">
          <StatCard
            label="This week's score so far"
            value={week.scoreSoFar !== null ? `${week.scoreSoFar}%` : '–'}
            caption={
              week.scoreSoFar !== null
                ? `${week.tasksDone} of ${week.tasksPlanned} planned tasks`
                : 'Plan your week to see this'
            }
          />
        </div>
      </div>

      <section className="tg-card mb-4">
        <h2>This week in a sentence</h2>
        <p className="mb-0">{weekSentence(week)}</p>
      </section>

      <section className="tg-card mb-4">
        <h2>Your last 14 days</h2>
        <p className="tg-muted">
          Each bar shows how much of what you planned, your habits and your tasks, got done that day.
        </p>
        <DailyProgressChart days={recentDays} today={data.today} />
        {data.daysShownUp === 0 && (
          <Link to="/today" className="btn btn-primary mt-3">Go to Today</Link>
        )}
      </section>

      <section className="tg-card mb-4">
        <h2>Weekly score</h2>
        {weeklyScores.length >= 3 ? (
          <>
            {trend && <TrendBanner trend={trend} />}
            <WeeklyScoreChart entries={weeklyScores} />
          </>
        ) : (
          <p className="tg-muted mb-0">Your trend appears after about a month. Keep going.</p>
        )}
      </section>

      {falling && <NeedsChange items={needsChange} />}

      <section className="tg-card mb-4">
        <h2>Your garden</h2>
        <p className="tg-muted">
          Each square is one day of the last {garden.weeks} weeks. The darker the square, the more got done.
        </p>
        <Heatmap days={garden.days} />
      </section>

      <Milestones milestones={milestones} />
    </>
  )
}

export default Progress