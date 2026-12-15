import { createContext, useContext, useEffect, useMemo, useState } from 'react'
import * as authApi from '../api/auth.js'
import { getToday } from '../api/today.js'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const [streak, setStreak] = useState(0)

  // 1. When the site opens, ask Django: is someone already logged in?
  useEffect(() => {
    let active = true
    authApi
      .getMe()
      .then((me) => {
        if (!active) return
        setUser(me)
        authApi.getCsrf().catch(() => {}) // makes sure the security cookie is in the browser
      })
      .catch(() => {
        if (active) setUser(null)
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  // 2. Whenever someone is logged in, fetch their streak for the top bar
  useEffect(() => {
    if (!user) {
      setStreak(0)
      return
    }
    getToday()
      .then((data) => setStreak(data.streak))
      .catch(() => {})
  }, [user])

  const value = useMemo(
    () => ({
      user,
      loading,
      streak,
      setStreak,
      updateUser: setUser, // lets the profile page show a change straight away
      async login(credentials) {
        const me = await authApi.login(credentials)
        setUser(me)
        return me
      },
      async register(details) {
        const me = await authApi.register(details)
        setUser(me)
        return me
      },
      async logout() {
        await authApi.logout()
        setUser(null)
      },
    }),
    [user, loading, streak]
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  return useContext(AuthContext)
}