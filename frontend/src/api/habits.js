import { request } from './client.js'

// The person's growth areas (each one carries its evening questions)
export const getGrowthAreas = () => request('/growth-areas/')

// The person's habits (removed habits are left out)
export const getHabits = () => request('/habits/')

// The eight built-in growth areas, with a suggested identity statement for each
export const getPromptPacks = () => request('/prompt-packs/')

// packKey is one of the built-in areas, like 'reading'. Leave it empty for "something else".
export const createGrowthArea = ({ title, identityStatement, packKey }) =>
  request('/growth-areas/', {
    method: 'POST',
    body: { title, identityStatement, packKey: packKey || null },
  })

export const createHabit = ({ growthAreaId, name, tinyVersion, cue, reward }) =>
  request('/habits/', {
    method: 'POST',
    body: { growthAreaId, name, tinyVersion, cue, reward },
  })

// changes can hold: name, tinyVersion, cue, reward
export const updateHabit = (habitId, changes) =>
  request(`/habits/${habitId}/`, { method: 'PATCH', body: changes })

// "Removing" hides the habit but keeps its past check-ins
export const removeHabit = (habitId) => request(`/habits/${habitId}/`, { method: 'DELETE' })