import React, { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import { AlertCircle, CheckCircle2, Eye, EyeOff, Loader2, ShieldCheck, UserPlus } from 'lucide-react'
import { PublicLayout } from '../../components/PublicLayout'
import { api, extractApiError } from '../../lib/api'

const TALUKAS = [
  'Nanded', 'Ardhapur', 'Mudkhed', 'Bhokar', 'Biloli', 'Degloor', 'Kandhar', 'Loha',
  'Naigaon', 'Hadgaon', 'Kinwat', 'Mahur', 'Dharmabad', 'Umri', 'Himayatnagar', 'Mukhed',
]

export function RegisterPage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    mobile: '',
    password: '',
    district: 'Nanded',
    taluka: 'Nanded',
    village_ward: '',
    preferred_language: 'en',
    consent: false,
  })
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    if (!form.consent) {
      setError('Please accept the data consent declaration before registering.')
      return
    }
    setLoading(true)
    try {
      const res = await api.post<{ message: string; email: string; demo_otp?: string }>('/auth/register', form)
      navigate('/verify-otp', {
        state: {
          email: res.data.email,
          demoOtp: res.data.demo_otp,
          message: res.data.message,
        },
      })
    } catch (err) {
      setError(extractApiError(err, 'Registration failed. Please check the form fields.'))
    } finally {
      setLoading(false)
    }
  }

  return (
    <PublicLayout>
      <div className="max-w-5xl mx-auto px-4 py-10 grid lg:grid-cols-12 gap-8 items-start">
        <div className="lg:col-span-4 space-y-4">
          <div className="rounded-2xl bg-[#12345A] text-white p-6 space-y-4 shadow-sm">
            <div className="w-11 h-11 rounded-xl bg-white/10 border border-white/15 flex items-center justify-center">
              <UserPlus className="w-5 h-5 text-[#F59E0B]" />
            </div>
            <div>
              <h2 className="text-lg font-extrabold">{t('auth.regTitle')}</h2>
              <p className="text-xs text-blue-100/85 mt-1 leading-relaxed">
                {t('auth.regSub')}
              </p>
            </div>
            <ul className="space-y-2.5 text-xs text-blue-100 border-t border-white/15 pt-4">
              <li className="flex items-start gap-2"><CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" /> Unique tracking reference for every grievance</li>
              <li className="flex items-start gap-2"><CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" /> Support for English, Marathi (मराठी), and Hindi (हिंदी)</li>
              <li className="flex items-start gap-2"><CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" /> Identity protection for sensitive complaints</li>
              <li className="flex items-start gap-2"><CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" /> Right to dispute &amp; reopen unsatisfactory closures</li>
            </ul>
          </div>

          <div className="gov-card p-4 text-xs text-[#52607A] flex items-start gap-2.5">
            <ShieldCheck className="w-5 h-5 text-[#2563EB] shrink-0" />
            <span>Your account details are securely stored in the database with bcrypt password hashing.</span>
          </div>
        </div>

        <div className="lg:col-span-8 gov-card overflow-hidden border-t-4 border-t-[#12345A]">
          <div className="px-6 sm:px-8 py-4 bg-[#F8FAFC] border-b border-slate-200 flex items-center justify-between">
            <div>
              <h1 className="text-xl font-extrabold text-[#12345A]">{t('auth.regFormTitle')}</h1>
              <p className="text-xs text-[#52607A] mt-0.5">{t('auth.regFormSub')}</p>
            </div>
            <span className="text-[11px] font-bold px-2.5 py-1 rounded-full bg-blue-50 text-[#2563EB] border border-blue-200">
              Step 1 of 2
            </span>
          </div>

          <div className="p-6 sm:p-8">
            {error && (
              <div className="mb-4 p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-sm flex items-start gap-2">
                <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="grid sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-bold text-[#12345A] mb-1">{t('auth.fullName')}</label>
                  <input
                    required
                    minLength={2}
                    value={form.full_name}
                    onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                    placeholder="Enter your full name"
                    className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30 focus:border-[#2563EB]"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold text-[#12345A] mb-1">{t('auth.mobileNumber')}</label>
                  <input
                    required
                    minLength={10}
                    maxLength={15}
                    value={form.mobile}
                    onChange={(e) => setForm({ ...form, mobile: e.target.value })}
                    placeholder="10-digit mobile number"
                    className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30 focus:border-[#2563EB]"
                  />
                </div>
              </div>

              <div className="grid sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-bold text-[#12345A] mb-1">Email Address *</label>
                  <input
                    type="email"
                    required
                    value={form.email}
                    onChange={(e) => setForm({ ...form, email: e.target.value })}
                    placeholder="you@example.com"
                    className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30 focus:border-[#2563EB]"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold text-[#12345A] mb-1">Password (min 8 chars) *</label>
                  <div className="relative">
                    <input
                      type={showPassword ? 'text' : 'password'}
                      required
                      minLength={8}
                      value={form.password}
                      onChange={(e) => setForm({ ...form, password: e.target.value })}
                      placeholder="Create a strong password"
                      className="w-full pl-3.5 pr-10 py-2.5 rounded-lg border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30 focus:border-[#2563EB]"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword((v) => !v)}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-[#12345A] cursor-pointer"
                      aria-label={showPassword ? 'Hide password' : 'Show password'}
                    >
                      {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                    </button>
                  </div>
                </div>
              </div>

              <div className="grid sm:grid-cols-3 gap-4">
                <div>
                  <label className="block text-xs font-bold text-[#12345A] mb-1">District</label>
                  <input
                    value={form.district}
                    onChange={(e) => setForm({ ...form, district: e.target.value })}
                    className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30 focus:border-[#2563EB]"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold text-[#12345A] mb-1">Taluka</label>
                  <select
                    value={form.taluka}
                    onChange={(e) => setForm({ ...form, taluka: e.target.value })}
                    className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30 focus:border-[#2563EB]"
                  >
                    {TALUKAS.map((tal) => (
                      <option key={tal} value={tal}>{tal}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-bold text-[#12345A] mb-1">Ward / Locality</label>
                  <input
                    value={form.village_ward}
                    onChange={(e) => setForm({ ...form, village_ward: e.target.value })}
                    placeholder="e.g. Ward 12 / Vazirabad"
                    className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30 focus:border-[#2563EB]"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-bold text-[#12345A] mb-1">Preferred Language</label>
                <select
                  value={form.preferred_language}
                  onChange={(e) => setForm({ ...form, preferred_language: e.target.value })}
                  className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30 focus:border-[#2563EB]"
                >
                  <option value="en">English</option>
                  <option value="mr">मराठी (Marathi)</option>
                  <option value="hi">हिंदी (Hindi)</option>
                </select>
              </div>

              <label className="flex items-start gap-2.5 p-3.5 rounded-lg bg-slate-50 border border-slate-200 text-xs text-[#52607A] cursor-pointer">
                <input
                  type="checkbox"
                  checked={form.consent}
                  onChange={(e) => setForm({ ...form, consent: e.target.checked })}
                  className="mt-0.5 accent-[#12345A]"
                />
                <span>
                  I confirm that the details provided are accurate and consent to storing my account information for grievance registration, tracking, and resolution updates.
                </span>
              </label>

              <button
                type="submit"
                disabled={loading}
                className="w-full py-3 rounded-lg bg-[#12345A] text-white text-sm font-bold hover:bg-[#1E4976] disabled:opacity-60 transition-colors flex items-center justify-center gap-2 cursor-pointer shadow-xs"
              >
                {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <CheckCircle2 className="w-4 h-4" />}
                Register &amp; Send Verification OTP
              </button>
            </form>

            <p className="mt-5 text-center text-xs text-[#52607A]">
              Already registered?{' '}
              <Link to="/login" className="text-[#2563EB] font-bold hover:underline">
                Sign in here
              </Link>
            </p>
          </div>
        </div>
      </div>
    </PublicLayout>
  )
}
