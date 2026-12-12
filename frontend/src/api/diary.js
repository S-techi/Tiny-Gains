import { request } from './client.js'

export function getDiaryMonths(query = '') {
  const trimmed = query.trim()
  const qs = trimmed ? `?q=${encodeURIComponent(trimmed)}` : ''
  return request(`/diary/${qs}`)
}

export const getDiaryMonth = (month) => request(`/diary/${month}/`)

export const saveMonthReview = (month, review) =>
  request(`/diary/${month}/`, { method: 'PUT', body: review })