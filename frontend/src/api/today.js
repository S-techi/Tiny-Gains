import { request } from './client.js'

// Ask Django for everything on the Today page.
// With a date (like '2026-12-06') it gives you that past day instead.
export const getToday = (date) => request(date ? `/today/?date=${date}` : '/today/')

// Save the reflection and the answers to the questions
export const saveToday = (payload) => request('/today/', { method: 'PUT', body: payload })

// Set one habit to done, partly or skipped
export const setHabitStatus = ({ habitId, date, status, reason }) =>
  request('/habit-logs/', { method: 'PUT', body: { habitId, date, status, reason } })