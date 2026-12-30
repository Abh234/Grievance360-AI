import axios from 'axios'

const TOKEN_KEY = 'g360_access_token'
const rawBase = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim().replace(/\/+$/, '') || ''
const API_BASE = rawBase ? (rawBase.endsWith('/api/v1') ? rawBase : `${rawBase}/api/v1`) : '/api/v1'

export const api = axios.create({
  baseURL: API_BASE,
  headers: { 'Content-Type': 'application/json' },
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

export function setAuthToken(token: string | null) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token)
  } else {
    localStorage.removeItem(TOKEN_KEY)
  }
}

export function getAuthToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function extractApiError(err: unknown, fallback = 'Something went wrong. Please try again.'): string {
  if (axios.isAxiosError(err)) {
    if (err.response && [502, 503, 504].includes(err.response.status)) {
      return `Backend API server is unreachable (HTTP ${err.response.status}). Ensure FastAPI is running on port 8000.`
    }
    const detail = err.response?.data?.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail) && detail.length > 0) {
      return detail.map((d) => d?.msg || JSON.stringify(d)).join(', ')
    }
    if (err.message) return err.message
  }
  return fallback
}

export function parseUtcDate(iso: string): Date {
  const s = (iso || '').trim()
  if (!s) return new Date()
  // Append 'Z' when backend UTC ISO timestamp has no timezone offset so browser converts to local time
  if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(s) && !/[Z+\-]\d{2}:?\d{2}$/.test(s) && !s.endsWith('Z')) {
    return new Date(`${s}Z`)
  }
  return new Date(s)
}

export function formatDateTime(iso: string): string {
  return parseUtcDate(iso).toLocaleString()
}

export function formatDate(iso: string): string {
  return parseUtcDate(iso).toLocaleDateString()
}

export function downloadGrievanceReceipt(g: {
  reference_number: string
  status: string
  category_name: string | null
  department_name: string | null
  sla_deadline: string | null
  created_at: string
  original_language: string
  original_text: string
  translated_text?: string
  district?: string
  village_ward?: string
}) {
  const lines = [
    '====================================================',
    '        GRIEVANCE360 AI - OFFICIAL RECEIPT          ',
    '====================================================',
    `Reference Number : ${g.reference_number}`,
    `Current Status   : ${g.status}`,
    `Department       : ${g.department_name || 'Pending Review'}`,
    `Category         : ${g.category_name || 'Pending Classification'}`,
    `Location         : ${[g.district, g.village_ward].filter(Boolean).join(', ') || '—'}`,
    `Submitted At     : ${formatDateTime(g.created_at)}`,
    `SLA Deadline     : ${g.sla_deadline ? formatDateTime(g.sla_deadline) : 'As per policy'}`,
    `Language         : ${g.original_language.toUpperCase()}`,
    '----------------------------------------------------',
    'Original Statement:',
    g.original_text,
    ...(g.translated_text && g.translated_text !== g.original_text
      ? ['', 'Confirmed Translation:', g.translated_text]
      : []),
    '====================================================',
    'Keep this reference number to track your grievance.',
  ]
  const blob = new Blob([lines.join('\n')], { type: 'text/plain;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${g.reference_number}-receipt.txt`
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
}
