import { request } from './client.js'

// Which weeks matter today (this week, next week, and which one to plan)
export const getNow = () => request('/weeks/now/')

// One week with all its tasks. Weeks are named by their Monday, like '2026-12-07'.
export const getWeek = (weekStart) => request(`/weeks/${weekStart}/`)

// Add a task to any day. plannedTime is optional ('08:30').
// status can be 'done' for something you have already done.
export const addTask = ({ title, plannedDate, plannedTime, status }) =>
  request('/tasks/', {
    method: 'POST',
    body: { title, plannedDate, plannedTime: plannedTime || null, status },
  })

// changes can hold: title, plannedDate, plannedTime, status ('planned' or 'done'), isWin
export const updateTask = (taskId, changes) =>
  request(`/tasks/${taskId}/`, { method: 'PATCH', body: changes })

export const deleteTask = (taskId) => request(`/tasks/${taskId}/`, { method: 'DELETE' })

// The end-of-day choice for an unfinished task. to is 'tomorrow', 'nextweek' or 'delete'.
export const carryTask = (taskId, to) =>
  request(`/tasks/${taskId}/carry/`, { method: 'POST', body: { to } })

export const confirmWeek = (weekStart) => request(`/weeks/${weekStart}/confirm/`, { method: 'POST' })

// body holds: decisions (what to do with unfinished tasks) and review (the 3 answers)
export const closeWeek = (weekStart, body) =>
  request(`/weeks/${weekStart}/close/`, { method: 'POST', body })