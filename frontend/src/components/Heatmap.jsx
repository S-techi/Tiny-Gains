// The calendar garden: one small square for every day of the last 17 weeks.
// Weeks run left to right, Monday to Sunday runs top to bottom. Darker means more got done.

const ROW_LABELS = ['Mon', '', 'Wed', '', 'Fri', '', 'Sun']

// 'Tue 14 Oct'
function dayName(iso) {
  return new Date(iso + 'T00:00:00').toLocaleDateString('en-GB', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
  })
}

// What happened on a day, in words, for the little tooltip
function describe(day) {
  const parts = []
  if (day.habitsTotal > 0) parts.push(`${day.habitsDone} of ${day.habitsTotal} habits`)
  if (day.tasksTotal > 0) parts.push(`${day.tasksDone} of ${day.tasksTotal} tasks`)
  if (parts.length === 0) return day.level > 0 ? 'You checked in' : 'Nothing recorded'
  return parts.join(' · ')
}

function Heatmap({ days }) {
  // Cut the list of days into weeks of seven
  const weeks = []
  for (let index = 0; index < days.length; index += 7) {
    weeks.push(days.slice(index, index + 7))
  }

  // A month name above the first week of each month
  const monthLabels = weeks.map((week, index) => {
    const month = new Date(week[0].date + 'T00:00:00').getMonth()
    const before = index > 0 ? new Date(weeks[index - 1][0].date + 'T00:00:00').getMonth() : -1
    return month !== before
      ? new Date(week[0].date + 'T00:00:00').toLocaleDateString('en-GB', { month: 'short' })
      : ''
  })

  const columns = { gridTemplateColumns: `repeat(${weeks.length}, minmax(0, 1fr))` }

  return (
    <div>
      <div className="tg-garden">
        <div></div>
        <div className="tg-garden-months" style={columns} aria-hidden="true">
          {monthLabels.map((label, index) => (
            <span key={index}>{label}</span>
          ))}
        </div>

        <div className="tg-garden-rows" aria-hidden="true">
          {ROW_LABELS.map((label, index) => (
            <span key={index}>{label}</span>
          ))}
        </div>
        <div className="tg-garden-grid" style={columns}>
          {days.map((day) => (
            <div
              key={day.date}
              className={`tg-heat level-${day.level}${day.future ? ' future' : ''}`}
              title={day.future ? dayName(day.date) : `${dayName(day.date)}: ${describe(day)}`}
            ></div>
          ))}
        </div>
      </div>

      <div className="tg-garden-legend" aria-hidden="true">
        <span>Less</span>
        {[0, 1, 2, 3, 4].map((level) => (
          <span key={level} className={`tg-heat level-${level}`}></span>
        ))}
        <span>More</span>
      </div>
    </div>
  )
}

export default Heatmap