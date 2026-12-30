import React, { createContext, useContext, useEffect, useState } from 'react'
import { api, getAuthToken, setAuthToken } from '../lib/api'
import type { User } from '../types'

interface AuthContextValue {
  user: User | null
  loading: boolean
  login: (email: string, password: string, portal: 'citizen' | 'staff') => Promise<User>
  logout: () => void
  refreshUser: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  const refreshUser = async () => {
    if (!getAuthToken()) {
      setUser(null)
      setLoading(false)
      return
    }
    try {
      const res = await api.get<User>('/auth/me')
      setUser(res.data)
    } catch {
      setAuthToken(null)
      setUser(null)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    refreshUser()
  }, [])

  const login = async (email: string, password: string, portal: 'citizen' | 'staff') => {
    const res = await api.post<{ access_token: string; user: User }>('/auth/login', {
      email,
      password,
      portal,
    })
    setAuthToken(res.data.access_token)
    setUser(res.data.user)
    return res.data.user
  }

  const logout = () => {
    setAuthToken(null)
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, refreshUser }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}

export function roleHomePath(role: User['role']): string {
  if (role === 'ADMIN') return '/admin/dashboard'
  if (role === 'OFFICER') return '/officer/dashboard'
  return '/citizen/dashboard'
}
