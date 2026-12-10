import { shortDate } from '../utils/dates.js'

// The weekly scores as a line chart. It is drawn with plain SVG, so no extra package is needed.
// The week that is still going is shown as an open circle, because its score is not final yet.

const WIDTH = 960
const HEIGHT = 270
const LEFT = 48
const RIGHT = 32
const TOP = 28
const BOTTOM = 52

function summarise(entries) {
  // The week that is still going is left out, so this sentence agrees with the trend message
  const finished = entries.filter((entry) => !entry.inProgress)
  if (finished.length < 2) return `Your score so far this week is ${entries[entries.length - 1].score}%.`

  const first = finished[0]
  const last = finished[finished.length - 1]
  const weeks = `${finished.length} finished weeks`
  if (last.score > first.score) return `Your weekly score rose from ${first.score}% to ${last.score}% over ${weeks}.`
  if (last.score < first.score) return `Your weekly score fell from ${first.score}% to ${last.score}% over ${weeks}.`
  return `Your weekly score stayed at ${last.score}% over ${weeks}.`
}

function WeeklyScoreChart({ entries }) {
  const innerWidth = WIDTH - LEFT - RIGHT
  const innerHeight = HEIGHT - TOP - BOTTOM

  const x = (index) =>
    entries.length === 1 ? LEFT + innerWidth / 2 : LEFT + (innerWidth * index) / (entries.length - 1)
  const y = (score) => TOP + innerHeight - (innerHeight * score) / 100

  const line = entries.map((entry, index) => `${x(index)},${y(entry.score)}`).join(' ')
  const summary = summarise(entries)

  return (
    <div>
      <svg className="tg-chart" viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={summary}>
        {[0, 50, 100].map((value) => (
          <g key={value}>
            <line className="tg-chart-grid" x1={LEFT} x2={WIDTH - RIGHT} y1={y(value)} y2={y(value)} />
            <text x={LEFT - 10} y={y(value) + 4} textAnchor="end">{value}%</text>
          </g>
        ))}

        <line className="tg-chart-goal" x1={LEFT} x2={WIDTH - RIGHT} y1={y(80)} y2={y(80)} />
        <text className="tg-chart-goal-label" x={WIDTH - RIGHT} y={y(80) - 8} textAnchor="end">80% goal</text>

        {entries.length > 1 && <polyline className="tg-chart-line" points={line} />}

        {entries.map((entry, index) => (
          <g key={entry.weekStart}>
            <circle
              className={`tg-chart-dot${entry.inProgress ? ' open' : ''}`}
              cx={x(index)}
              cy={y(entry.score)}
              r="6"
            />
            <text className="tg-chart-value" x={x(index)} y={y(entry.score) - 14} textAnchor="middle">
              {entry.score}%
            </text>
            <text x={x(index)} y={HEIGHT - 26} textAnchor="middle">{shortDate(entry.weekStart)}</text>
            {entry.inProgress && (
              <text x={x(index)} y={HEIGHT - 8} textAnchor="middle">so far</text>
            )}
          </g>
        ))}
      </svg>
      <p className="tg-muted mb-0">{summary}</p>
    </div>
  )
}

export default WeeklyScoreChart