import React, { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import {
  ArrowRight,
  Bot,
  Building2,
  CheckCircle2,
  ClipboardCheck,
  Droplets,
  FilePlus2,
  HeartPulse,
  Lightbulb,
  Lock,
  Route,
  Search,
  ShieldCheck,
  Trash2,
  Users,
  Wallet,
} from 'lucide-react'
import { PublicLayout } from '../../components/PublicLayout'
import { BolnaCallButton } from '../../components/BolnaCallButton'

const SERVICES = [
  { icon: Droplets, name: 'Water Supply (D002)', desc: 'Pipeline leakage, irregular supply, water quality checks', sla: '2–5 Days', color: 'bg-sky-50 text-sky-700 border-sky-200' },
  { icon: Route, name: 'Public Works (D001)', desc: 'Potholes, damaged roads, footpaths & civic infrastructure', sla: '5–7 Days', color: 'bg-amber-50 text-amber-700 border-amber-200' },
  { icon: Lightbulb, name: 'Electricity (D005)', desc: 'Streetlights not working, exposed wires & electrical hazards', sla: '1–5 Days', color: 'bg-yellow-50 text-yellow-700 border-yellow-200' },
  { icon: HeartPulse, name: 'Public Health (D004)', desc: 'Health centre facilities, public sanitation, confidential care', sla: '2–5 Days', color: 'bg-rose-50 text-rose-700 border-rose-200' },
  { icon: Trash2, name: 'Sanitation (D003)', desc: 'Waste collection, open dumping, blocked drainage', sla: '2–4 Days', color: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  { icon: Wallet, name: 'Revenue & Land (D006)', desc: 'Certificate delays, land record & 7/12 correction requests', sla: '10–15 Days', color: 'bg-indigo-50 text-indigo-700 border-indigo-200' },
  { icon: ShieldCheck, name: 'Safety & Support (D016–D018)', desc: 'Women safety, child protection & public safety (Identity Protected)', sla: 'Human Review', color: 'bg-purple-50 text-purple-700 border-purple-200' },
  { icon: Building2, name: '13 More Departments', desc: 'Education, Agriculture, Transport, Ration, Disaster & Coordination', sla: 'Policy SLA', color: 'bg-slate-100 text-slate-700 border-slate-200' },
]

const STEPS = [
  { num: '01', title: 'Register / Sign In', desc: 'Create a verified citizen account using OTP verification.', icon: Users },
  { num: '02', title: 'Lodge Grievance', desc: 'Describe your issue in English, Marathi, or Hindi via form or AI chat.', icon: FilePlus2 },
  { num: '03', title: 'AI & Policy Gate', desc: 'Automated classification, RAG precedent lookup, and safety checks.', icon: Bot },
  { num: '04', title: 'Officer Redressal', desc: 'Routed to the right department officer to resolve within SLA.', icon: ClipboardCheck },
  { num: '05', title: 'Track & Feedback', desc: 'Monitor every status update, rate resolution, or reopen via dispute.', icon: CheckCircle2 },
]

export function HomePage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [refInput, setRefInput] = useState('')

  const handleQuickTrack = (e: React.FormEvent) => {
    e.preventDefault()
    if (refInput.trim()) {
      navigate(`/track?ref=${encodeURIComponent(refInput.trim().toUpperCase())}`)
    } else {
      navigate('/track')
    }
  }

  return (
    <PublicLayout>
      {/* Civic Hero Section */}
      <section className="relative bg-gradient-to-br from-[#0B2240] via-[#12345A] to-[#1D4E89] text-white overflow-hidden">
        <svg
          viewBox="0 0 600 220"
          className="hidden lg:block absolute right-0 bottom-0 h-[250px] w-auto opacity-[0.08] text-white pointer-events-none"
          fill="currentColor"
          aria-hidden="true"
        >
          <path d="M260 220V115h24V94h44c8-36 32-58 64-64V14h8v16c32 6 56 28 64 64h44v21h28v105H260z" />
          <rect x="120" y="145" width="140" height="75" />
          <rect x="0" y="195" width="600" height="25" />
        </svg>

        <div className="relative z-10 max-w-7xl mx-auto px-4 py-12 lg:py-16 grid lg:grid-cols-12 gap-8 items-center">
          <div className="lg:col-span-7 space-y-5">
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white/10 border border-white/20 text-xs font-semibold text-amber-300">
              <ShieldCheck className="w-4 h-4" />
              {t('hero.badge')}
            </div>
            <h1 className="text-3xl sm:text-5xl font-extrabold tracking-tight leading-[1.12]">
              {t('hero.title')}
            </h1>
            <p className="text-blue-100/95 text-base sm:text-lg max-w-2xl leading-relaxed">
              {t('hero.subtitle')}
            </p>
            <div className="flex flex-wrap gap-3 pt-1">
              <Link
                to="/login?portal=citizen"
                className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-[#F59E0B] text-[#0B2240] font-bold text-sm hover:bg-amber-400 transition-colors shadow-md"
              >
                <FilePlus2 className="w-4 h-4" />
                {t('hero.submitCta')}
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                to="/track"
                className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-white/12 border border-white/30 text-white font-semibold text-sm hover:bg-white/20 transition-colors"
              >
                <Search className="w-4 h-4" />
                {t('hero.trackCta')}
              </Link>
              <BolnaCallButton
                phone="+919511841275"
                label="Get AI Call Now (9511841275)"
                className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-emerald-500 text-white font-bold text-sm hover:bg-emerald-600 transition-colors shadow-md cursor-pointer disabled:opacity-60"
              />
            </div>
            <div className="grid grid-cols-4 gap-4 max-w-lg pt-4 border-t border-white/15">
              <div>
                <div className="text-2xl font-extrabold text-amber-300">20</div>
                <div className="text-[11px] text-blue-100/80">Departments</div>
              </div>
              <div>
                <div className="text-2xl font-extrabold text-amber-300">30</div>
                <div className="text-[11px] text-blue-100/80">Categories</div>
              </div>
              <div>
                <div className="text-2xl font-extrabold text-amber-300">3</div>
                <div className="text-[11px] text-blue-100/80">Languages</div>
              </div>
              <div>
                <div className="text-2xl font-extrabold text-amber-300">24×7</div>
                <div className="text-[11px] text-blue-100/80">Online Access</div>
              </div>
            </div>
          </div>

          {/* Right Quick Track + Portal Access Card */}
          <div className="lg:col-span-5">
            <div className="bg-white text-[#172033] rounded-2xl shadow-2xl border border-slate-200 overflow-hidden">
              <div className="bg-[#F8FAFC] border-b border-slate-200 px-6 py-4 flex items-center gap-2.5">
                <div className="w-9 h-9 rounded-lg bg-[#12345A] text-white flex items-center justify-center">
                  <Search className="w-4 h-4" />
                </div>
                <div>
                  <h2 className="text-base font-bold text-[#12345A]">{t('home.quickTrackTitle')}</h2>
                  <p className="text-[11px] text-[#52607A]">{t('home.quickTrackSub')}</p>
                </div>
              </div>
              <div className="p-6 space-y-5">
                <form onSubmit={handleQuickTrack} className="space-y-3">
                  <div>
                    <label className="block text-xs font-semibold text-[#12345A] mb-1">{t('home.refLabel')}</label>
                    <input
                      type="text"
                      value={refInput}
                      onChange={(e) => setRefInput(e.target.value)}
                      placeholder="e.g. GRV-2026-001001"
                      className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30 focus:border-[#2563EB]"
                    />
                  </div>
                  <button
                    type="submit"
                    className="w-full py-2.5 rounded-lg bg-[#2563EB] text-white text-sm font-bold hover:bg-blue-700 transition-colors flex items-center justify-center gap-2 cursor-pointer"
                  >
                    <Search className="w-4 h-4" />
                    {t('home.trackBtn')}
                  </button>
                </form>

                <div className="border-t border-slate-200 pt-4">
                  <div className="text-[11px] font-bold text-[#52607A] uppercase tracking-wider mb-2.5">
                    {t('home.selectPortal')}
                  </div>
                  <div className="grid grid-cols-3 gap-2">
                    <Link
                      to="/login?portal=citizen"
                      className="p-2.5 rounded-xl bg-blue-50/70 border border-blue-200 hover:bg-blue-100 text-center transition-colors"
                    >
                      <div className="text-xs font-bold text-[#12345A]">Citizen</div>
                      <div className="text-[10px] text-[#52607A]">Lodge &amp; Track</div>
                    </Link>
                    <Link
                      to="/login?portal=staff"
                      className="p-2.5 rounded-xl bg-slate-50 border border-slate-200 hover:border-[#12345A] text-center transition-colors"
                    >
                      <div className="text-xs font-bold text-[#12345A]">Officer</div>
                      <div className="text-[10px] text-[#52607A]">Review &amp; Act</div>
                    </Link>
                    <Link
                      to="/login?portal=staff"
                      className="p-2.5 rounded-xl bg-amber-50/70 border border-amber-200 hover:bg-amber-100 text-center transition-colors"
                    >
                      <div className="text-xs font-bold text-[#12345A]">Admin</div>
                      <div className="text-[10px] text-[#52607A]">Govern &amp; Audit</div>
                    </Link>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section className="max-w-7xl mx-auto px-4 py-12">
        <div className="text-center max-w-2xl mx-auto mb-8">
          <span className="text-xs font-bold uppercase tracking-wider text-[#2563EB]">Citizen Workflow</span>
          <h2 className="text-2xl sm:text-3xl font-extrabold text-[#12345A] mt-1">{t('home.howTitle')}</h2>
          <p className="text-sm text-[#52607A] mt-1.5">
            {t('home.howSub')}
          </p>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
          {STEPS.map((step) => {
            const Icon = step.icon
            return (
              <div key={step.num} className="gov-card gov-card-hover p-5 border-t-4 border-t-[#12345A] relative">
                <div className="flex items-center justify-between mb-3">
                  <div className="w-10 h-10 rounded-xl bg-blue-50 text-[#2563EB] flex items-center justify-center">
                    <Icon className="w-5 h-5" />
                  </div>
                  <span className="text-xl font-extrabold text-slate-200">{step.num}</span>
                </div>
                <h3 className="text-sm font-bold text-[#12345A]">{step.title}</h3>
                <p className="text-xs text-[#52607A] mt-1.5 leading-relaxed">{step.desc}</p>
              </div>
            )
          })}
        </div>
      </section>

      {/* Departments & Service Directory */}
      <section className="max-w-7xl mx-auto px-4 py-4">
        <div className="flex flex-wrap items-end justify-between gap-4 mb-6">
          <div>
            <span className="text-xs font-bold uppercase tracking-wider text-[#F59E0B]">Service Directory</span>
            <h2 className="text-2xl sm:text-3xl font-extrabold text-[#12345A] mt-0.5">{t('home.dirTitle')}</h2>
            <p className="text-xs text-[#52607A] mt-1">
              Connected to 20 departments (D001–D020) and 30 categories (C001–C030) with transparent SLA timelines.
            </p>
          </div>
          <Link
            to="/services"
            className="px-4 py-2 rounded-lg bg-white border border-slate-200 text-xs font-bold text-[#12345A] hover:border-[#2563EB] inline-flex items-center gap-1.5 shadow-xs"
          >
            {t('home.dirCta')} <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {SERVICES.map((svc) => {
            const Icon = svc.icon
            return (
              <div key={svc.name} className="gov-card gov-card-hover p-5 flex flex-col">
                <div className="flex items-center justify-between mb-3.5">
                  <div className={`w-11 h-11 rounded-xl border flex items-center justify-center ${svc.color}`}>
                    <Icon className="w-5 h-5" />
                  </div>
                  <span className="text-[11px] font-bold px-2.5 py-1 rounded-full bg-slate-100 text-[#12345A]">
                    SLA: {svc.sla}
                  </span>
                </div>
                <h3 className="text-sm font-bold text-[#12345A]">{svc.name}</h3>
                <p className="text-xs text-[#52607A] mt-1 flex-1 leading-relaxed">{svc.desc}</p>
              </div>
            )
          })}
        </div>
      </section>

      {/* Citizen Charter & Safeguards */}
      <section className="max-w-7xl mx-auto px-4 pt-10">
        <div className="rounded-2xl bg-gradient-to-r from-[#12345A] via-[#184475] to-[#2563EB] text-white p-7 lg:p-9 flex flex-col md:flex-row items-center justify-between gap-6 shadow-lg">
          <div className="space-y-2 max-w-2xl">
            <div className="inline-flex items-center gap-1.5 text-xs font-bold text-amber-300 uppercase tracking-wider">
              <Lock className="w-3.5 h-3.5" /> Citizen Charter &amp; Safeguards
            </div>
            <h3 className="text-2xl font-extrabold">{t('home.charterHeadline')}</h3>
            <p className="text-sm text-blue-100 leading-relaxed">
              Sensitive complaints are never auto-closed and complainant identity is protected from unauthorized roles. Every grievance receives a unique tracking ID, and citizens may dispute and reopen unsatisfactory resolutions.
            </p>
          </div>
          <Link
            to="/register"
            className="shrink-0 px-6 py-3 rounded-xl bg-[#F59E0B] text-[#0B2240] font-bold text-sm hover:bg-amber-400 transition-colors shadow-md"
          >
            {t('home.registerCta')}
          </Link>
        </div>
      </section>
    </PublicLayout>
  )
}
