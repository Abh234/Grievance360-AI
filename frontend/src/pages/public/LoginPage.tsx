import React, { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import {
  AlertCircle,
  Building2,
  CheckCircle2,
  Eye,
  EyeOff,
  Loader2,
  Lock,
  Mail,
  Search,
  ShieldCheck,
  User,
} from 'lucide-react'
import { PublicLayout } from '../../components/PublicLayout'
import { useAuth, roleHomePath } from '../../context/AuthContext'
import { extractApiError } from '../../lib/api'

const DEMO_ACCOUNTS = [
  { label: 'Citizen Portal', email: 'citizen@grievance360.demo', portal: 'citizen' as const, role: 'Citizen — Meera Jadhav', badge: 'Citizen' },
  { label: 'Administrator (Sole Admin)', email: 'admin@grievance360.demo', portal: 'staff' as const, role: 'Admin — Asha Kulkarni', badge: 'Admin' },
  { label: 'D001 · Public Works Department', email: 'd001.officer@grievance360.demo', portal: 'staff' as const, role: 'Junior Engineer — Sneha Patil', badge: 'Officer' },
  { label: 'D002 · Water Supply Department', email: 'officer@grievance360.demo', portal: 'staff' as const, role: 'Assistant Engineer — Rahul Deshmukh', badge: 'Officer' },
  { label: 'D003 · Sanitation Department', email: 'd003.officer@grievance360.demo', portal: 'staff' as const, role: 'Sanitary Inspector — Mahesh Wagh', badge: 'Officer' },
  { label: 'D004 · Public Health Department', email: 'd004.officer@grievance360.demo', portal: 'staff' as const, role: 'Medical Officer — Dr. Priya Kale', badge: 'Officer' },
  { label: 'D005 · Electricity Distribution', email: 'd005.officer@grievance360.demo', portal: 'staff' as const, role: 'Substation Officer — Vikram Shinde', badge: 'Officer' },
  { label: 'D006 · Revenue Department', email: 'd006.officer@grievance360.demo', portal: 'staff' as const, role: 'Naib Tahsildar — Anjali More', badge: 'Officer' },
  { label: 'D011 · Education Department', email: 'd011.officer@grievance360.demo', portal: 'staff' as const, role: 'Education Officer — Prakash Sawant', badge: 'Officer' },
  { label: 'D013 · Agriculture Department', email: 'd013.officer@grievance360.demo', portal: 'staff' as const, role: 'Agriculture Officer — Ramesh Chavan', badge: 'Officer' },
  { label: 'D016 · Police / Public Safety', email: 'd016.officer@grievance360.demo', portal: 'staff' as const, role: 'Sensitive Review — Inspector Ajay Rane', badge: 'Officer' },
  { label: 'D017 · Women Support Cell', email: 'd017.officer@grievance360.demo', portal: 'staff' as const, role: 'Sensitive Review — Savita Deshpande', badge: 'Officer' },
  { label: 'D018 · Child Protection Unit', email: 'd018.officer@grievance360.demo', portal: 'staff' as const, role: 'Sensitive Review — Neha Kulkarni', badge: 'Officer' },
  { label: 'D020 · District Coordination', email: 'd020.officer@grievance360.demo', portal: 'staff' as const, role: 'Coordination — Sanjay Kulkarni', badge: 'Officer' },
]

export function LoginPage() {
  const { t } = useTranslation()
  const [params] = useSearchParams()
  const initialPortal = params.get('portal') === 'staff' ? 'staff' : 'citizen'
  const [portal, setPortal] = useState<'citizen' | 'staff'>(initialPortal)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [roleFilter, setRoleFilter] = useState<'ALL' | 'Citizen' | 'Admin' | 'Officer'>('ALL')
  const [dirSearch, setDirSearch] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const { login } = useAuth()
  const navigate = useNavigate()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const user = await login(email.trim(), password, portal)
      navigate(roleHomePath(user.role), { replace: true })
    } catch (err) {
      setError(extractApiError(err, 'Unable to sign in. Check your email, password, and portal selection.'))
    } finally {
      setLoading(false)
    }
  }

  const fillDemo = (acc: (typeof DEMO_ACCOUNTS)[number]) => {
    setPortal(acc.portal)
    setEmail(acc.email)
    setPassword('Demo@12345')
    setError('')
  }

  const filteredAccounts = DEMO_ACCOUNTS.filter((acc) => {
    const matchesRole = roleFilter === 'ALL' || acc.badge === roleFilter
    const q = dirSearch.trim().toLowerCase()
    const matchesQuery =
      !q ||
      acc.label.toLowerCase().includes(q) ||
      acc.role.toLowerCase().includes(q) ||
      acc.email.toLowerCase().includes(q)
    return matchesRole && matchesQuery
  })

  return (
    <PublicLayout>
      <div className="max-w-6xl mx-auto px-4 py-10 grid lg:grid-cols-12 gap-8 items-start">
        <div className="lg:col-span-7 gov-card overflow-hidden border-t-4 border-t-[#12345A]">
          <div className="px-6 sm:px-8 pt-6 pb-4 bg-[#F8FAFC] border-b border-slate-200 flex items-center justify-between gap-3">
            <div>
              <h1 className="text-2xl font-extrabold text-[#12345A]">{t('auth.signInTitle')}</h1>
              <p className="text-xs text-[#52607A] mt-1">
                {t('auth.signInSub')}
              </p>
            </div>
            <span className="hidden sm:inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-700 text-[11px] font-bold">
              <ShieldCheck className="w-3.5 h-3.5" /> JWT Secured
            </span>
          </div>

          <div className="p-6 sm:p-8">
            <div className="grid grid-cols-2 gap-2 p-1 rounded-xl bg-slate-100 border border-slate-200 mb-6">
              <button
                type="button"
                onClick={() => { setPortal('citizen'); setError('') }}
                className={`flex items-center justify-center gap-2 py-2.5 rounded-lg text-sm font-semibold transition-colors cursor-pointer ${
                  portal === 'citizen' ? 'bg-[#12345A] text-white shadow-sm' : 'text-[#52607A] hover:text-[#12345A]'
                }`}
              >
                <User className="w-4 h-4" />
                {t('auth.citizenTab')}
              </button>
              <button
                type="button"
                onClick={() => { setPortal('staff'); setError('') }}
                className={`flex items-center justify-center gap-2 py-2.5 rounded-lg text-sm font-semibold transition-colors cursor-pointer ${
                  portal === 'staff' ? 'bg-[#12345A] text-white shadow-sm' : 'text-[#52607A] hover:text-[#12345A]'
                }`}
              >
                <Building2 className="w-4 h-4" />
                {t('auth.staffTab')}
              </button>
            </div>

            {error && (
              <div className="mb-4 p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-sm flex items-start gap-2">
                <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-[#12345A] mb-1.5">{t('auth.emailLabel')}</label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="name@example.com"
                    className="w-full pl-9 pr-3 py-2.5 rounded-lg border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30 focus:border-[#2563EB]"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-bold text-[#12345A] mb-1.5">{t('auth.passwordLabel')}</label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                  <input
                    type={showPassword ? 'text' : 'password'}
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter your password"
                    className="w-full pl-9 pr-10 py-2.5 rounded-lg border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30 focus:border-[#2563EB]"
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

              <button
                type="submit"
                disabled={loading}
                className="w-full py-3 rounded-lg bg-[#2563EB] text-white text-sm font-bold hover:bg-blue-700 disabled:opacity-60 transition-colors flex items-center justify-center gap-2 cursor-pointer shadow-xs"
              >
                {loading && <Loader2 className="w-4 h-4 animate-spin" />}
                {portal === 'citizen' ? t('auth.signInCitizen') : t('auth.signInStaff')}
              </button>
            </form>

            <div className="mt-5 pt-5 border-t border-slate-200 flex flex-wrap items-center justify-between gap-2 text-xs text-[#52607A]">
              <span>
                {t('auth.newCitizen')}{' '}
                <Link to="/register" className="text-[#2563EB] font-bold hover:underline">
                  {t('auth.createAccount')}
                </Link>
              </span>
              <Link to="/verify-otp" className="text-[#12345A] font-semibold hover:underline">
                {t('auth.verifyOtp')}
              </Link>
            </div>
          </div>
        </div>

        {/* Role Directory Quick-Fill */}
        <div className="lg:col-span-5 space-y-4">
          <div className="gov-card overflow-hidden">
            <div className="px-5 py-3.5 bg-[#12345A] text-white flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-bold">
                <ShieldCheck className="w-4 h-4 text-[#F59E0B]" />
                {t('auth.directoryTitle')}
              </div>
              <span className="text-[10px] font-mono bg-white/15 px-2 py-0.5 rounded">Demo@12345</span>
            </div>

            <div className="p-3 border-b border-slate-200 bg-slate-50 space-y-2">
              <div className="relative">
                <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={dirSearch}
                  onChange={(e) => setDirSearch(e.target.value)}
                  placeholder="Search department or officer..."
                  className="w-full pl-8 pr-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs focus:outline-none focus:ring-2 focus:ring-[#2563EB]/25"
                />
              </div>
              <div className="flex gap-1.5">
                {(['ALL', 'Citizen', 'Admin', 'Officer'] as const).map((tab) => (
                  <button
                    key={tab}
                    type="button"
                    onClick={() => setRoleFilter(tab)}
                    className={`px-2.5 py-1 rounded-md text-[11px] font-semibold cursor-pointer transition-colors ${
                      roleFilter === tab
                        ? 'bg-[#12345A] text-white'
                        : 'bg-white border border-slate-200 text-[#52607A] hover:bg-slate-100'
                    }`}
                  >
                    {tab === 'ALL' ? 'All Roles' : tab}
                  </button>
                ))}
              </div>
            </div>

            <div className="p-3 space-y-2 max-h-[340px] overflow-y-auto">
              {filteredAccounts.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  onClick={() => fillDemo(acc)}
                  className="w-full text-left p-3 rounded-xl border border-slate-200 hover:border-[#2563EB] hover:bg-blue-50/40 transition-colors cursor-pointer"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold text-[#12345A]">{acc.label}</span>
                    <span className={`text-[10px] px-2 py-0.5 rounded-full font-bold ${
                      acc.badge === 'Admin'
                        ? 'bg-amber-100 text-amber-800'
                        : acc.badge === 'Officer'
                          ? 'bg-blue-50 text-[#2563EB]'
                          : 'bg-emerald-50 text-emerald-700'
                    }`}>
                      {acc.badge}
                    </span>
                  </div>
                  <div className="text-[11px] text-[#52607A] mt-0.5">{acc.role}</div>
                  <div className="text-[11px] text-[#2563EB] font-mono mt-0.5">{acc.email}</div>
                </button>
              ))}
              {filteredAccounts.length === 0 && (
                <div className="py-6 text-center text-xs text-[#52607A]">No matching role accounts.</div>
              )}
            </div>
          </div>

          <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-900 space-y-1">
            <div className="font-bold flex items-center gap-1.5">
              <CheckCircle2 className="w-4 h-4 text-emerald-600" />
              Role-Based Access Control Active
            </div>
            <p className="text-[11px] text-emerald-800 leading-relaxed">
              Protected by bcrypt hashing, signed JWT authentication, and server-side department/role authorization.
            </p>
          </div>
        </div>
      </div>
    </PublicLayout>
  )
}
