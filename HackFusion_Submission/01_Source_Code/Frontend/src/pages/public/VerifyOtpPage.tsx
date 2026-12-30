import React, { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { CheckCircle2, AlertCircle, KeyRound, Loader2 } from 'lucide-react'
import { PublicLayout } from '../../components/PublicLayout'
import { api, extractApiError } from '../../lib/api'

interface LocationState {
  email?: string
  demoOtp?: string
  message?: string
}

export function VerifyOtpPage() {
  const location = useLocation()
  const navigate = useNavigate()
  const state = (location.state || {}) as LocationState
  const [email, setEmail] = useState(state.email || '')
  const [otp, setOtp] = useState(state.demoOtp || '')
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setSuccess('')
    setLoading(true)
    try {
      const res = await api.post<{ message: string }>('/auth/verify-otp', {
        email: email.trim(),
        otp: otp.trim(),
      })
      setSuccess(res.data.message)
      setTimeout(() => navigate('/login'), 1200)
    } catch (err) {
      setError(extractApiError(err, 'OTP verification failed.'))
    } finally {
      setLoading(false)
    }
  }

  return (
    <PublicLayout>
      <div className="max-w-md mx-auto px-4 py-12">
        <div className="gov-card p-6 sm:p-8">
          <div className="w-11 h-11 rounded-xl bg-amber-100 text-[#D97706] flex items-center justify-center mb-4">
            <KeyRound className="w-5 h-5" />
          </div>
          <h1 className="text-2xl font-bold text-[#12345A]">Verify OTP</h1>
          <p className="text-xs text-[#52607A] mt-1 mb-5">
            Enter the 6-digit verification code sent after registration.
          </p>

          {state.demoOtp && (
            <div className="mb-4 p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900">
              <strong>Demo Mode OTP:</strong>{' '}
              <span className="font-mono font-bold text-sm">{state.demoOtp}</span>
              <div className="text-[11px] mt-0.5 text-amber-800">
                Shown only because <code>DEMO_MODE=true</code>. Never exposed in production.
              </div>
            </div>
          )}

          {error && (
            <div className="mb-4 p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-start gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {success && (
            <div className="mb-4 p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-700 text-xs flex items-start gap-2">
              <CheckCircle2 className="w-4 h-4 shrink-0" />
              <span>{success} Redirecting to login...</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-[#12345A] mb-1">Registered Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full px-3 py-2.5 rounded-lg border border-slate-300 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#12345A] mb-1">6-Digit OTP</label>
              <input
                required
                value={otp}
                onChange={(e) => setOtp(e.target.value)}
                placeholder="123456"
                className="w-full px-3 py-2.5 rounded-lg border border-slate-300 text-sm font-mono tracking-widest"
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 rounded-lg bg-[#2563EB] text-white text-sm font-bold hover:bg-blue-700 disabled:opacity-60 flex items-center justify-center gap-2 cursor-pointer"
            >
              {loading && <Loader2 className="w-4 h-4 animate-spin" />}
              Verify Account
            </button>
          </form>

          <p className="mt-4 text-center text-xs text-[#52607A]">
            <Link to="/login" className="text-[#2563EB] font-semibold hover:underline">
              Back to Login
            </Link>
          </p>
        </div>
      </div>
    </PublicLayout>
  )
}
