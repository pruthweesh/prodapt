import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import {
  getCurrentUser,
  loginUser,
  logoutUser,
  registerUser,
  updateProfile as updateProfileApi,
  updateUserSettings as updateSettingsApi,
} from '../api/endpoints'

const AuthContext = createContext(null)

export function useOptionalAuth() {
  return useContext(AuthContext)
}

function applyThemePreference(settings) {
  if (typeof document === 'undefined') return
  const pref = settings?.theme || 'light'
  let resolved = pref
  if (pref === 'system' && typeof window !== 'undefined' && window.matchMedia) {
    resolved = window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
  }
  document.documentElement.dataset.theme = resolved
  document.documentElement.classList.toggle('compact-ui', Boolean(settings?.compact_mode))
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [settings, setSettings] = useState(null)
  const [loading, setLoading] = useState(true)

  const refreshProfile = useCallback(async () => {
    try {
      const data = await getCurrentUser()
      setUser(data?.user || null)
      setSettings(data?.settings || null)
      applyThemePreference(data?.settings || null)
      return data?.user || null
    } catch {
      setUser(null)
      setSettings(null)
      applyThemePreference(null)
      return null
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    refreshProfile()
  }, [refreshProfile])

  useEffect(() => {
    if (typeof window === 'undefined') return undefined
    const handleExpired = () => {
      setUser(null)
      setSettings(null)
      applyThemePreference(null)
    }
    window.addEventListener('prodapt:auth-expired', handleExpired)
    return () => window.removeEventListener('prodapt:auth-expired', handleExpired)
  }, [])

  const login = useCallback(async (credentials) => {
    const data = await loginUser(credentials)
    setUser(data.user)
    setSettings(data.settings)
    applyThemePreference(data.settings)
    return data
  }, [])

  const register = useCallback(async (payload) => {
    const data = await registerUser(payload)
    setUser(data.user)
    setSettings(data.settings)
    applyThemePreference(data.settings)
    return data
  }, [])

  const logout = useCallback(async () => {
    try {
      await logoutUser()
    } finally {
      setUser(null)
      setSettings(null)
      applyThemePreference(null)
    }
  }, [])

  const updateProfile = useCallback(async (payload) => {
    const data = await updateProfileApi(payload)
    setUser(data.user)
    if (data.settings) {
      setSettings(data.settings)
      applyThemePreference(data.settings)
    }
    return data
  }, [])

  const updateSettings = useCallback(async (payload) => {
    const updated = await updateSettingsApi(payload)
    setSettings(updated)
    applyThemePreference(updated)
    return updated
  }, [])

  const value = useMemo(
    () => ({
      user,
      settings,
      loading,
      isAuthenticated: Boolean(user),
      login,
      register,
      logout,
      refreshProfile,
      updateProfile,
      updateSettings,
    }),
    [user, settings, loading, login, register, logout, refreshProfile, updateProfile, updateSettings],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used inside AuthProvider')
  }
  return ctx
}
