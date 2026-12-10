// Small date helpers shared by the Plan page and the day-by-day list.
// Dates are written like '2026-12-07' (year-month-day), the same way Django sends them.

export const DAY_SHORT = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
export const DAY_LONG = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

// '2026-12-07' plus 7 days gives '2026-12-14'
export function addDays(iso, days) {
  const date = new Date(iso + 'T00:00:00')
  date.setDate(date.getDate() + days)
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${month}-${day}`
}

// '2026-12-07' gives '7 Dec'
export function shortDate(iso) {
  return new Date(iso + 'T00:00:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'short' })
}

// Which day of the week: Monday is 0 and Sunday is 6
export function weekdayIndex(iso) {
  return (new Date(iso + 'T00:00:00').getDay() + 6) % 7
}