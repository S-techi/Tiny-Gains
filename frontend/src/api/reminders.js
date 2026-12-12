import { request } from './client.js'

// The person's reminder choices, their email address, and whether push is available
export const getReminders = () => request('/reminders/')

// changes can hold: emailEnabled, dailyEnabled, dailyTime ('20:00'), sundayEnabled, sundayTime
export const saveReminders = (changes) => request('/reminders/', { method: 'PUT', body: changes })

// subscription is what the browser gives us: { endpoint, keys: { p256dh, auth } }
export const addPushDevice = ({ endpoint, keys }) =>
  request('/reminders/push/subscribe/', { method: 'POST', body: { endpoint, keys } })

export const removePushDevice = (endpoint) =>
  request('/reminders/push/unsubscribe/', { method: 'POST', body: { endpoint } })

// channel is 'email' or 'push'
export const sendTest = (channel) => request('/reminders/test/', { method: 'POST', body: { channel } })