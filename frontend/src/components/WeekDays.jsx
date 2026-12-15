import { useState } from 'react'
import { DAY_LONG, addDays, shortDate } from '../utils/dates.js'

// The week as seven wide rows, one under the other.
// Each row shows a short summary. "View my activities" opens the tasks of that day.
function WeekDays({ week, planStart, today, onAdd, onToggle, onMove, onTime, onDelete, onConfirm, onCarry, onCarryAll }) {
  const days = DAY_LONG.map((name, index) => ({ name, date: addDays(planStart, index) }))

  const [openDays, setOpenDays] = useState(() => days.filter((day) => day.date === today).map((day) => day.date))
  const [drafts, setDrafts] = useState({})            // what is being typed, kept for each day
  const [editingTime, setEditingTime] = useState(null) // the task whose time is being changed

  const locked = week.closed
  const visible = week.tasks.filter((task) => task.status !== 'dropped')

  // Where an unfinished task goes when it is carried over: the day after its own day,
  // but never a day that has already passed. Past the end of the week it goes to next week.
  function nextOpenDay(date) {
    const next = addDays(date, 1)
    const target = next < today ? today : next
    const found = days.find((day) => day.date === target)
    return found ? found.name : 'next week'
  }

  function toggleDay(date) {
    setOpenDays((old) => (old.includes(date) ? old.filter((d) => d !== date) : [...old, date]))
  }

  function draftFor(date) {
    return drafts[date] || { title: '', time: '' }
  }

  function changeDraft(date, changes) {
    setDrafts((old) => ({ ...old, [date]: { ...(old[date] || { title: '', time: '' }), ...changes } }))
  }

  async function submit(date) {
    const draft = draftFor(date)
    const title = draft.title.trim()
    if (!title) return
    const added = await onAdd(title, date, draft.time)
    if (added) changeDraft(date, { title: '', time: '' }) // the day stays open so you can add more
  }

  return (
    <>
      {locked && <div className="tg-notice">This week is closed, so it can only be read.</div>}

      {!locked && !week.confirmed && (
        <div className="tg-notice">
          Add as many tasks as you like to each day, with a time if you want one. You do not need to fill
          every day. Add what you know, then press Confirm plan.
        </div>
      )}

      {week.confirmed && !locked && (
        <div className="tg-notice">
          Your plan is confirmed. You can keep adding tasks for days that have not started yet, and they
          still count. Tasks you add for today or earlier days are marked Added later, and they do not change
          your score.
        </div>
      )}

      <div className="tg-daytools">
        <button type="button" className="btn btn-link" onClick={() => setOpenDays(days.map((day) => day.date))}>
          Open all days
        </button>
        <button type="button" className="btn btn-link" onClick={() => setOpenDays([])}>
          Close all days
        </button>
      </div>

      <div className="tg-days">
        {days.map(({ name, date }) => {
          const tasks = visible.filter((task) => task.plannedDate === date)
          const done = tasks.filter((task) => task.status === 'done').length
          const isToday = date === today
          const isPast = date < today
          const isOpen = openDays.includes(date)
          const unfinished = week.confirmed && !locked && date <= today ? tasks.filter((task) => task.status === 'planned') : []
          const draft = draftFor(date)

          let summary = 'No tasks yet'
          if (tasks.length > 0) {
            summary = `${tasks.length} ${tasks.length === 1 ? 'task' : 'tasks'}`
            if (week.confirmed) summary += ` · ${done} done`
          }

          return (
            <section
              key={date}
              className={`tg-dayrow${isToday ? ' today' : ''}${isPast ? ' past' : ''}`}
              aria-label={`${name} ${shortDate(date)}`}
            >
              <div className="tg-dayhead">
                <div className="tg-daydate">
                  <strong>{name}</strong>
                  <span>{shortDate(date)}</span>
                </div>

                <div>
                  <div className="tg-dayline">
                    {isToday && <span className="tg-daytag now">Today</span>}
                    {isPast && <span className="tg-daytag">Passed</span>}
                    {!isToday && !isPast && <span className="tg-daytag next">Coming up</span>}
                    <span className="tg-daycount">{summary}</span>
                  </div>
                  {tasks.length > 0 && week.confirmed && (
                    <div
                      className="tg-daybar"
                      role="img"
                      aria-label={`${done} of ${tasks.length} tasks done on ${name}`}
                    >
                      <span style={{ width: `${Math.round((done / tasks.length) * 100)}%` }}></span>
                    </div>
                  )}
                </div>

                <button
                  type="button"
                  className="btn btn-outline-primary tg-dayopen"
                  aria-expanded={isOpen}
                  aria-controls={`day-${date}`}
                  onClick={() => toggleDay(date)}
                >
                  <i className={`bi ${isOpen ? 'bi-chevron-up' : 'bi-chevron-down'}`} aria-hidden="true"></i>
                  {isOpen ? 'Hide activities' : 'View my activities'}
                </button>
              </div>

              {isOpen && (
                <div className="tg-daybody" id={`day-${date}`}>
                  {week.confirmed && date <= today && !locked && (
                    <p className="tg-daynote">
                      Anything you add for this day is marked Added later and does not change your score.
                    </p>
                  )}

                  {unfinished.length > 1 && (
                    <div className="tg-carrybar">
                      <span>{unfinished.length} not finished</span>
                      <button type="button" className="btn btn-outline-primary" onClick={() => onCarryAll(unfinished)}>
                        <i className="bi bi-arrow-right-circle" aria-hidden="true"></i> Carry all to {nextOpenDay(date)}
                      </button>
                    </div>
                  )}

                  {tasks.length > 7 && (
                    <p className="tg-warn">This is a lot. A smaller plan you finish beats a big plan you abandon.</p>
                  )}

                  {tasks.length === 0 ? (
                    <p className="tg-muted tg-dayempty">
                      Nothing planned for {name} yet.{!locked && ' Add your first task below.'}
                    </p>
                  ) : (
                    <ul className="tg-tasklist">
                      {tasks.map((task) => {
                        const movedOn = task.status === 'notDone'
                        return (
                          <li
                            key={task.id}
                            className={`tg-taskrow${task.status === 'done' ? ' done' : ''}${movedOn ? ' moved' : ''}`}
                          >
                            <div className="tg-taskmain">
                              {week.confirmed && (
                                <input
                                  type="checkbox"
                                  className="form-check-input"
                                  checked={task.status === 'done'}
                                  disabled={locked || movedOn}
                                  onChange={() => onToggle(task)}
                                  aria-label={`Mark done: ${task.title}`}
                                />
                              )}
                              <div className="tg-tasktext">
                                <span className="tg-task-title">{task.title}</span>
                                <div className="tg-taskmeta">
                                  {editingTime === task.id ? (
                                    <input
                                      type="time"
                                      className="form-control tg-input tg-time"
                                      autoFocus
                                      defaultValue={task.plannedTime || ''}
                                      aria-label={`Time for ${task.title}`}
                                      onBlur={(event) => {
                                        if ((event.target.value || null) !== task.plannedTime) {
                                          onTime(task, event.target.value)
                                        }
                                        setEditingTime(null)
                                      }}
                                      onKeyDown={(event) => {
                                        if (event.key === 'Enter') event.target.blur()
                                      }}
                                    />
                                  ) : (
                                    task.plannedTime && (
                                      <span>
                                        <i className="bi bi-clock" aria-hidden="true"></i> {task.plannedTime}
                                      </span>
                                    )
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
                                  {movedOn && (
                                    <span className="tg-badge missed">
                                      <i className="bi bi-dash" aria-hidden="true"></i>Not done
                                    </span>
                                  )}
                                </div>
                              </div>
                            </div>

                            {!locked && !movedOn && (
                              <div className="tg-taskactions">
                                {week.confirmed && task.status === 'planned' && task.plannedDate <= today && (
                                  <button
                                    type="button"
                                    className="tg-act carry"
                                    aria-label={`Carry ${task.title} over to ${nextOpenDay(task.plannedDate)}`}
                                    onClick={() => onCarry(task)}
                                  >
                                    <i className="bi bi-arrow-right-circle" aria-hidden="true"></i> Carry to {nextOpenDay(task.plannedDate)}
                                  </button>
                                )}
                                <button
                                  type="button"
                                  className="tg-act"
                                  aria-label={`Move ${task.title} to the day before`}
                                  disabled={task.plannedDate === planStart}
                                  onClick={() => onMove(task, -1)}
                                >
                                  <i className="bi bi-chevron-left" aria-hidden="true"></i> Earlier
                                </button>
                                <button
                                  type="button"
                                  className="tg-act"
                                  aria-label={`Move ${task.title} to the day after`}
                                  disabled={task.plannedDate === addDays(planStart, 6)}
                                  onClick={() => onMove(task, 1)}
                                >
                                  Later <i className="bi bi-chevron-right" aria-hidden="true"></i>
                                </button>
                                <button
                                  type="button"
                                  className="tg-act"
                                  aria-label={`${task.plannedTime ? 'Change' : 'Set'} the time for ${task.title}`}
                                  onClick={() => setEditingTime(task.id)}
                                >
                                  <i className="bi bi-clock" aria-hidden="true"></i>{' '}
                                  {task.plannedTime ? 'Change time' : 'Set time'}
                                </button>
                                {(!week.confirmed || task.addedLater || task.plannedDate > today) && (
                                  <button
                                    type="button"
                                    className="tg-act"
                                    aria-label={`Remove ${task.title}`}
                                    onClick={() => onDelete(task)}
                                  >
                                    <i className="bi bi-x-lg" aria-hidden="true"></i> Remove
                                  </button>
                                )}
                              </div>
                            )}
                          </li>
                        )
                      })}
                    </ul>
                  )}

                  {!locked && (
                    <form
                      className="tg-dayadd"
                      onSubmit={(event) => {
                        event.preventDefault()
                        submit(date)
                      }}
                    >
                      <label htmlFor={`add-${date}`} className="form-label tg-label">
                        Add a task for {name}
                      </label>
                      <div className="tg-dayadd-row">
                        <input
                          id={`add-${date}`}
                          type="text"
                          className="form-control tg-input tg-dayadd-title"
                          placeholder="What will you do?"
                          value={draft.title}
                          onChange={(event) => changeDraft(date, { title: event.target.value })}
                        />
                        <input
                          type="time"
                          className="form-control tg-input tg-time"
                          aria-label={`Time for the new ${name} task (optional)`}
                          value={draft.time}
                          onChange={(event) => changeDraft(date, { time: event.target.value })}
                        />
                        <button type="submit" className="btn btn-primary" disabled={!draft.title.trim()}>
                          Add task
                        </button>
                      </div>
                    </form>
                  )}
                </div>
              )}
            </section>
          )
        })}
      </div>

      <div className="tg-card tg-board-footer">
        <div>
          <strong>{visible.length} {visible.length === 1 ? 'task' : 'tasks'}</strong> planned for the week
          {week.confirmed && week.tasksPlanned > 0 && (
            <span className="tg-muted">
              {' '}· {week.tasksDone} of {week.tasksPlanned} done{week.score !== null && ` · ${week.score}%`}
            </span>
          )}
        </div>
        {!week.confirmed && !locked && (
          <button type="button" className="btn btn-primary" disabled={visible.length === 0} onClick={onConfirm}>
            Confirm plan
          </button>
        )}
        {week.confirmed && (
          <span className="tg-confirmed">
            <i className="bi bi-check-circle" aria-hidden="true"></i> Plan confirmed
          </span>
        )}
      </div>
    </>
  )
}

export default WeekDays