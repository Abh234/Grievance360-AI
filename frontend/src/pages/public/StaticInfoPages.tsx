import React, { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  Bot,
  Building2,
  CheckCircle2,
  Clock,
  FileCheck2,
  Globe,
  Lock,
  Mail,
  MapPin,
  Phone,
  Search,
  Send,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react'
import { PublicLayout } from '../../components/PublicLayout'
import { api, extractApiError } from '../../lib/api'

interface PublicCategory {
  id: string
  code: string
  name: string
  subcategory: string
  default_sla_hours: number
  is_sensitive: boolean
  hide_identity: boolean
}

interface PublicDepartment {
  id: string
  code: string
  name: string
  description: string
  contact_email: string
  jurisdiction_scope: string
  categories: PublicCategory[]
}

export function AboutPage() {
  const pillars = [
    {
      icon: Globe,
      title: 'Multilingual Citizen Access',
      desc: 'Supports English, Marathi (मराठी), and Hindi (हिंदी) via text or voice while preserving the citizen’s original statement alongside editable translations.',
    },
    {
      icon: Bot,
      title: '8-Agent Intelligent Orchestration',
      desc: 'LangGraph coordinates Intake, Classification, RAG Historical Precedents, Duplicate Clustering, Policy Enforcement, SLA Prediction, Action, and Supervisor agents.',
    },
    {
      icon: Lock,
      title: 'Mandatory Human-Review & Privacy Gates',
      desc: 'Sensitive and identity-protected categories are never auto-closed and automatically mask complainant identity from unauthorized roles.',
    },
    {
      icon: FileCheck2,
      title: 'End-to-End Auditability & SLA Governance',
      desc: 'Every AI recommendation and officer action is recorded in an append-only audit trail with policy rule, confidence score, and SLA breach monitoring.',
    },
  ]

  const safeguards = [
    'Sensitive or low-confidence grievances are always held in Awaiting Review for human officer verification.',
    'Every citizen retains a unique grievance tracking reference even when complaints are linked to a common incident cluster.',
    'Citizens retain full control: no grievance is submitted until the citizen explicitly reviews and confirms the draft.',
    'Disputing a proposed or closed resolution automatically reopens the grievance and notifies the department.',
  ]

  return (
    <PublicLayout>
      <div className="max-w-6xl mx-auto px-4 py-10 space-y-8">
        <div className="rounded-2xl bg-gradient-to-br from-[#0B2240] via-[#12345A] to-[#1D4E89] text-white p-8 sm:p-10 shadow-lg">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/10 border border-white/20 text-xs font-semibold text-amber-300 mb-3">
            <ShieldCheck className="w-4 h-4" /> Citizen Charter &amp; Platform Overview
          </div>
          <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight">About Grievance360 AI</h1>
          <p className="text-sm sm:text-base text-blue-100/95 mt-3 max-w-3xl leading-relaxed">
            Grievance360 AI transforms traditional public complaint portals into a proactive, multilingual, and fully auditable citizen-redressal ecosystem—inspired by Maharashtra&apos;s Aaple Sarkar citizen-service experience.
          </p>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mt-6 pt-6 border-t border-white/15">
            <div><div className="text-2xl font-extrabold text-amber-300">20</div><div className="text-xs text-blue-100/80">Connected Departments</div></div>
            <div><div className="text-2xl font-extrabold text-amber-300">30</div><div className="text-xs text-blue-100/80">Official Categories</div></div>
            <div><div className="text-2xl font-extrabold text-amber-300">8 Agents</div><div className="text-xs text-blue-100/80">LangGraph Pipeline</div></div>
            <div><div className="text-2xl font-extrabold text-amber-300">100%</div><div className="text-xs text-blue-100/80">Auditable Actions</div></div>
          </div>
        </div>

        <div className="grid sm:grid-cols-2 gap-5">
          {pillars.map((item) => {
            const Icon = item.icon
            return (
              <div key={item.title} className="gov-card p-6 flex gap-4">
                <div className="w-11 h-11 rounded-xl bg-blue-50 border border-blue-200 text-[#2563EB] flex items-center justify-center shrink-0">
                  <Icon className="w-5 h-5" />
                </div>
                <div>
                  <h2 className="text-base font-bold text-[#12345A]">{item.title}</h2>
                  <p className="text-xs text-[#52607A] mt-1.5 leading-relaxed">{item.desc}</p>
                </div>
              </div>
            )
          })}
        </div>

        <div className="gov-card p-6 sm:p-8 space-y-4">
          <h2 className="text-lg font-bold text-[#12345A] flex items-center gap-2">
            <ShieldAlert className="w-5 h-5 text-[#F59E0B]" /> Mandatory Citizen Safeguards &amp; Governance
          </h2>
          <div className="grid sm:grid-cols-2 gap-3">
            {safeguards.map((rule) => (
              <div key={rule} className="flex items-start gap-2.5 p-3.5 rounded-xl bg-slate-50 border border-slate-200 text-xs text-[#172033]">
                <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                <span>{rule}</span>
              </div>
            ))}
          </div>
          <div className="pt-2 flex flex-wrap gap-3">
            <Link to="/services" className="px-4 py-2 rounded-lg bg-[#12345A] text-white text-xs font-semibold hover:bg-[#1E4976] inline-flex items-center gap-1.5">
              Browse 20 Departments &amp; SLAs <ArrowRight className="w-3.5 h-3.5" />
            </Link>
            <Link to="/register" className="px-4 py-2 rounded-lg bg-[#F59E0B] text-[#0B2240] text-xs font-bold hover:bg-amber-400">
              Register as Citizen
            </Link>
          </div>
        </div>
      </div>
    </PublicLayout>
  )
}

export function ServicesPage() {
  const [departments, setDepartments] = useState<PublicDepartment[]>([])
  const [totalCategories, setTotalCategories] = useState(0)
  const [search, setSearch] = useState('')
  const [onlySensitive, setOnlySensitive] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    api
      .get<{ total_departments: number; total_categories: number; departments: PublicDepartment[] }>('/public/services')
      .then((res) => {
        setDepartments(res.data.departments)
        setTotalCategories(res.data.total_categories)
      })
      .catch((err) => setError(extractApiError(err, 'Unable to load department directory.')))
      .finally(() => setLoading(false))
  }, [])

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase()
    return departments
      .map((d) => {
        const cats = d.categories.filter((c) => {
          if (onlySensitive && !c.is_sensitive && !c.hide_identity) return false
          if (!q) return true
          return (
            d.name.toLowerCase().includes(q) ||
            d.code.toLowerCase().includes(q) ||
            c.name.toLowerCase().includes(q) ||
            c.subcategory.toLowerCase().includes(q) ||
            c.code.toLowerCase().includes(q)
          )
        })
        if (onlySensitive && cats.length === 0) return null
        if (q && cats.length === 0 && !d.name.toLowerCase().includes(q) && !d.code.toLowerCase().includes(q)) return null
        return { ...d, categories: cats }
      })
      .filter((d): d is PublicDepartment => d !== null)
  }, [departments, search, onlySensitive])

  return (
    <PublicLayout>
      <div className="max-w-6xl mx-auto px-4 py-10 space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <div className="text-xs font-bold uppercase tracking-wider text-[#2563EB]">Live Service Charter</div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-[#12345A] mt-0.5">Departments &amp; Service Directory</h1>
            <p className="text-sm text-[#52607A] mt-1">
              Real-time directory of all {departments.length || 20} government departments and {totalCategories || 30} grievance categories with configured SLAs.
            </p>
          </div>
          <Link
            to="/login?portal=citizen"
            className="px-4 py-2.5 rounded-xl bg-[#F59E0B] text-[#0B2240] text-xs font-bold hover:bg-amber-400 inline-flex items-center gap-1.5 shadow-xs"
          >
            Lodge a Grievance <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        <div className="gov-card p-4 flex flex-wrap items-center gap-3 justify-between">
          <div className="relative flex-1 min-w-[240px]">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search department, category code (e.g. C003), or issue..."
              className="w-full pl-9 pr-3.5 py-2 rounded-lg border border-slate-300 text-xs focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30"
            />
          </div>
          <label className="inline-flex items-center gap-2 text-xs font-semibold text-[#12345A] cursor-pointer">
            <input
              type="checkbox"
              checked={onlySensitive}
              onChange={(e) => setOnlySensitive(e.target.checked)}
              className="rounded border-slate-300"
            />
            Sensitive / Identity-Protected Only
          </label>
        </div>

        {error && <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs">{error}</div>}

        <div className="gov-card overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-[#12345A] text-white text-xs uppercase">
              <tr>
                <th className="px-4 py-3">Department</th>
                <th className="px-4 py-3">Categories &amp; Subcategories</th>
                <th className="px-4 py-3">Configured SLA</th>
                <th className="px-4 py-3">Jurisdiction</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {loading && (
                <tr><td colSpan={4} className="px-4 py-8 text-center text-xs text-[#52607A]">Loading official directory...</td></tr>
              )}
              {!loading && filtered.map((dept) => {
                const minSla = dept.categories.length ? Math.min(...dept.categories.map((c) => c.default_sla_hours)) : 72
                const maxSla = dept.categories.length ? Math.max(...dept.categories.map((c) => c.default_sla_hours)) : 72
                const hasSensitive = dept.categories.some((c) => c.is_sensitive || c.hide_identity)
                return (
                  <tr key={dept.id} className="hover:bg-slate-50 align-top">
                    <td className="px-4 py-3.5">
                      <div className="flex items-center gap-2">
                        <Building2 className="w-4 h-4 text-[#2563EB] shrink-0" />
                        <div>
                          <div className="font-bold text-[#12345A] text-xs sm:text-sm">{dept.name}</div>
                          <div className="text-[11px] font-mono text-[#52607A]">{dept.code} · {dept.contact_email}</div>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="flex flex-wrap gap-1.5">
                        {dept.categories.map((c) => (
                          <span
                            key={c.id}
                            className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] border ${
                              c.is_sensitive || c.hide_identity
                                ? 'bg-amber-50 border-amber-300 text-amber-900 font-semibold'
                                : 'bg-slate-50 border-slate-200 text-[#172033]'
                            }`}
                          >
                            <span className="font-mono text-[10px] text-[#2563EB]">{c.code}</span>
                            {c.subcategory}
                            {(c.is_sensitive || c.hide_identity) && ' · Human Review'}
                          </span>
                        ))}
                      </div>
                    </td>
                    <td className="px-4 py-3.5 whitespace-nowrap">
                      <div className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-blue-50 text-[#2563EB] border border-blue-200">
                        <Clock className="w-3 h-3" />
                        {minSla === maxSla ? `${minSla} hrs` : `${minSla}–${maxSla} hrs`}
                      </div>
                      {hasSensitive && (
                        <div className="mt-1 text-[10px] font-semibold text-amber-800">Identity Protected</div>
                      )}
                    </td>
                    <td className="px-4 py-3.5 text-xs text-[#52607A]">{dept.jurisdiction_scope}</td>
                  </tr>
                )
              })}
              {!loading && filtered.length === 0 && (
                <tr><td colSpan={4} className="px-4 py-8 text-center text-xs text-[#52607A]">No departments matched your filter.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </PublicLayout>
  )
}

export function ContactPage() {
  const [form, setForm] = useState({ full_name: '', email: '', subject: '', message: '' })
  const [sent, setSent] = useState('')
  const [error, setError] = useState('')

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSent('')
    setError('')
    try {
      const res = await api.post<{ message: string }>('/public/contact', form)
      setSent(res.data.message)
      setForm({ full_name: '', email: '', subject: '', message: '' })
    } catch (err) {
      setError(extractApiError(err))
    }
  }

  return (
    <PublicLayout>
      <div className="max-w-5xl mx-auto px-4 py-10 grid md:grid-cols-12 gap-6">
        <div className="md:col-span-5 gov-card p-6 space-y-4 h-fit">
          <h1 className="text-xl font-bold text-[#12345A]">Citizen Helpdesk &amp; Contact</h1>
          <p className="text-xs text-[#52607A]">Reach the Grievance360 AI civic support desk for portal assistance.</p>
          <div className="space-y-3 text-sm text-[#172033]">
            <div className="flex items-center gap-3"><Phone className="w-4 h-4 text-[#2563EB]" /> 1800-123-4567 (Toll-Free)</div>
            <div className="flex items-center gap-3"><Mail className="w-4 h-4 text-[#2563EB]" /> support@grievance360.in</div>
            <div className="flex items-center gap-3"><MapPin className="w-4 h-4 text-[#2563EB]" /> Public Grievance Support Desk, Maharashtra</div>
          </div>
        </div>
        <div className="md:col-span-7 gov-card p-6">
          <h2 className="text-lg font-bold text-[#12345A] mb-4">Send a Message</h2>
          {sent && (
            <div className="mb-4 p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-700 text-xs flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4" /> {sent}
            </div>
          )}
          {error && (
            <div className="mb-4 p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-xs">{error}</div>
          )}
          <form onSubmit={handleSubmit} className="space-y-3">
            <div className="grid sm:grid-cols-2 gap-3">
              <input required placeholder="Your Name" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className="px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm" />
              <input required type="email" placeholder="Email Address" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm" />
            </div>
            <input required placeholder="Subject" value={form.subject} onChange={(e) => setForm({ ...form, subject: e.target.value })} className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm" />
            <textarea required rows={4} placeholder="How can we help?" value={form.message} onChange={(e) => setForm({ ...form, message: e.target.value })} className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm" />
            <button type="submit" className="px-5 py-2.5 rounded-lg bg-[#12345A] text-white text-sm font-semibold hover:bg-[#1E4976] inline-flex items-center gap-2 cursor-pointer">
              <Send className="w-4 h-4" /> Submit Inquiry
            </button>
          </form>
        </div>
      </div>
    </PublicLayout>
  )
}
