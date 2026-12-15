import { request } from './client.js'

// Change your name and/or timezone. Send only what changed, like { name: 'Amina W' }.
export const updateProfile = (changes) => request('/me/', { method: 'PATCH', body: changes })

// image is a small data URL made by utils/image.js
export const saveAvatar = (image) => request('/me/avatar/', { method: 'PUT', body: { image } })

export const removeAvatar = () => request('/me/avatar/', { method: 'DELETE' })

// Step 1 of changing your email: a link is sent to the new address. Answers { sentTo }.
export const requestEmailChange = ({ email, password }) =>
  request('/me/email/', { method: 'POST', body: { email, password } })

// Step 2: the token comes from the link in that email
export const confirmEmailChange = (token) =>
  request('/me/email/confirm/', { method: 'POST', body: { token } })