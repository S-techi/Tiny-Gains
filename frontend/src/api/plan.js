import { request } from './client.js'

// Which weeks matter today (this week, next week, and which one to plan)
export const getNow = () => request('/weeks/now/')

// One week with all its tasks. Weeks are named by their Monday, like '2026-12-07'.
export const getWeek = (weekStart) => request(`/weeks/${weekStart}/`)

export const addTask = (weekStart, { title, plannedDate }) =>
  request(`/weeks/${weekStart}/tasks/`, { method: 'POST', body: { title, plannedDate } })

// changes can hold: title, plannedDate, status ('planned' or 'done'), isWin
export const updateTask = (taskId, changes) =>
  request(`/tasks/${taskId}/`, { method: 'PATCH', body: changes })

export const deleteTask = (taskId) => request(`/tasks/${taskId}/`, { method: 'DELETE' })

export const confirmWeek = (weekStart) => request(`/weeks/${weekStart}/confirm/`, { method: 'POST' })

// body holds: decisions (what to do with unfinished tasks) and review (the 3 answers)
export const closeWeek = (weekStart, body) =>
  request(`/weeks/${weekStart}/close/`, { method: 'POST', body })