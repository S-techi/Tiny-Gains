// The last 14 days as bars: how much of what you set out to do (habits and tasks) got done each day.
// It is drawn with plain SVG, so no extra package is needed.

const WIDTH = 960
const HEIGHT = 260
const LEFT = 48
const RIGHT = 16
const TOP = 28
const BOTTOM = 56

// 'Wed' and '9 Dec' for a date like '2026-12-09'
function dayParts(iso) {
  const date = new Date(iso + 'T00:00:00')
  return {
    weekday: date.toLocaleDateString('en-GB', { weekday: 'short' }),
    label: date.toLocaleDateString('en-GB', { day: 'numeric', month: 'short' }),
  }
}

function summarise(days, counted) {
  const average = Math.round(counted.reduce((sum, day) => sum + day.percent, 0) / counted.length)
  const best = counted.reduce((top, day) => (day.percent > top.percent ? day : top))
  const parts = dayParts(best.date)
  const dayWord = counted.length === 1 ? 'day had' : 'days had'
  return `Over the last ${days.length} days, ${counted.length} ${dayWord} something planned, and you finished ${average}% of it on average. Your best day was ${parts.weekday} ${parts.label} at ${best.percent}%.`
}

function DailyProgressChart({ days, today }) {
  const counted = days.filter((day) => day.percent !== null)

  if (counted.length === 0) {
    return (
      <p className="tg-muted mb-0">
        Your daily progress will appear here as you tick off tasks and habits. Every day gets its own bar.
      </p>
    )
  }

  const innerWidth = WIDTH - LEFT - RIGHT
  const innerHeight = HEIGHT - TOP - BOTTOM
  const slot = innerWidth / days.length
  const barWidth = slot * 0.56

  const y = (percent) => TOP + innerHeight - (innerHeight * percent) / 100
  const summary = summarise(days, counted)

  return (
    <div>
      <svg className="tg-chart" viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={summary}>
        {[0, 50, 100].map((value) => (
          <g key={value}>
            <line className="tg-chart-grid" x1={LEFT} x2={WIDTH - RIGHT} y1={y(value)} y2={y(value)} />
            <text x={LEFT - 10} y={y(value) + 4} textAnchor="end">{value}%</text>
          </g>
        ))}

        {days.map((day, index) => {
          const x = LEFT + slot * index + (slot - barWidth) / 2
          const middle = x + barWidth / 2
          const parts = dayParts(day.date)
          const isToday = day.date === today

          let bar
          if (day.percent === null) {
            // Nothing was planned, so there is no bar, only a dashed place-holder
            bar = (
              <rect className="tg-bar none" x={x} y={y(0) - 8} width={barWidth} height="8" rx="4">
                <title>{`${parts.weekday} ${parts.label}: nothing planned`}</title>
              </rect>
            )
          } else {
            const height = Math.max((innerHeight * day.percent) / 100, 4)
            bar = (
              <>
                <rect
                  className={`tg-bar${day.percent === 0 ? ' zero' : ''}`}
                  x={x}
                  y={y(0) - height}
                  width={barWidth}
                  height={height}
                  rx="6"
                >
                  <title>{`${parts.weekday} ${parts.label}: ${day.percent}% done`}</title>
                </rect>
                <text className="tg-chart-value" x={middle} y={y(0) - height - 8} textAnchor="middle">
                  {day.percent}%
                </text>
              </>
            )
          }

          return (
            <g key={day.date}>
              {bar}
              <text className={isToday ? 'tg-today-label' : ''} x={middle} y={HEIGHT - 30} textAnchor="middle">
                {isToday ? 'Today' : parts.weekday}
              </text>
              <text x={middle} y={HEIGHT - 12} textAnchor="middle">{parts.label}</text>
            </g>
          )
        })}
      </svg>
      <p className="tg-muted mb-0">{summary}</p>
    </div>
  )
}

export default DailyProgressChart