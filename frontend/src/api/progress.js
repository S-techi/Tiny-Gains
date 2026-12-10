import { request } from './client.js'

// Ask Django for everything on the Progress page:
// streaks, this week's numbers, weekly scores, the trend, the garden and the milestones
export const getProgress = () => request('/progress/')