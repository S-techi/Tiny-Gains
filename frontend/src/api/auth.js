import { request } from './client.js'

// Asks Django to put the CSRF cookie in the browser
export const getCsrf = () => request('/auth/csrf/')

export async function register({ name, email, password }) {
  await getCsrf()
  return request('/auth/register/', { method: 'POST', body: { name, email, password } })
}

export async function login({ email, password }) {
  await getCsrf()
  return request('/auth/login/', { method: 'POST', body: { email, password } })
}

export const logout = () => request('/auth/logout/', { method: 'POST' })

export const getMe = () => request('/me/')