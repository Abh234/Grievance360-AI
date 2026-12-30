import React, { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Bot, Check, Send, Sparkles } from 'lucide-react'
import type { Grievance } from '../types'

type Tone = 'blue' | 'amber' | 'green' | 'red' | 'purple'

const TONE_MAP: Record<
  Tone,
  { iconBg: string; iconFg: string; stroke: string; fill: string; border: string; cardBg: string }
> = {
  blue: {
    iconBg: 'bg-blue-600 text-white shadow-blue-500/30',
    iconFg: 'text-blue-700',
    stroke: '#2563EB',
    fill: '#DBEAFE',
    border: 'border-blue-100',
    cardBg: 'from-white via-white to-blue-50/70',
  },
  amber: {
    iconBg: 'bg-amber-500 text-white shadow-amber-500/30',
    iconFg: 'text-amber-700',
    stroke: '#F59E0B',
    fill: '#FEF3C7',
    border: 'border-amber-100',
    cardBg: 'from-white via-white to-amber-50/70',
  },
  green: {
    iconBg: 'bg-emerald-600 text-white shadow-emerald-600/30',
    iconFg: 'text-emerald-700',
    stroke: '#16A34A',
    fill: '#DCFCE7',
    border: 'border-emerald-100',
    cardBg: 'from-white via-white to-emerald-50/70',
  },
  red: {
    iconBg: 'bg-rose-500 text-white shadow-rose-500/30',
    iconFg: 'text-rose-700',
    stroke: '#DC2626',
    fill: '#FFE4E6',
    border: 'border-rose-100',
    cardBg: 'from-white via-white to-rose-50/70',
  },
  purple: {
    iconBg: 'bg-violet-600 text-white shadow-violet-600/30',
    iconFg: 'text-violet-700',
    stroke: '#7C3AED',
    fill: '#EDE9FE',
    border: 'border-violet-100',
    cardBg: 'from-white via-white to-violet-50/70',
  },
}

const SPARK_PATHS: Record<Tone, string> = {
  blue: 'M0,22 C20,18 35,24 55,14 C75,6 90,12 110,8 C130,5 145,10 160,4',
  amber: 'M0,24 C22,20 40,14 60,18 C80,22 100,10 120,12 C138,14 148,8 160,6',
  green: 'M0,26 C24,22 45,16 68,14 C90,12 112,8 135,5 C148,4 154,3 160,2',
  red: 'M0,18 C25,22 48,14 70,19 C92,24 115,12 135,14 C148,15 154,10 160,8',
  purple: 'M0,24 C20,16 42,20 64,12 C88,6 110,14 134,8 C148,5 154,6 160,4',
}

export function KpiSparkCard({
  label,
  value,
  sublabel,
  icon: Icon,
  tone,
}: {
  label: string
  value: number | string
  sublabel?: string
  icon: React.ComponentType<{ className?: string }>
  tone: Tone
}) {
  const t = TONE_MAP[tone]
  const path = SPARK_PATHS[tone]
  return (
    <div
      className={`relative overflow-hidden rounded-2xl border ${t.border} bg-gradient-to-br ${t.cardBg} p-4 pb-7 shadow-[0_2px_10px_rgba(18,52,90,0.05)] transition-all hover:-translate-y-0.5 hover:shadow-[0_8px_20px_rgba(18,52,90,0.09)]`}
    >
      <div className="flex items-start justify-between gap-2 relative z-10">
        <div className="flex items-center gap-3">
          <div className={`w-11 h-11 rounded-full ${t.iconBg} shadow-md flex items-center justify-center shrink-0`}>
            <Icon className="w-5 h-5" />
          </div>
          <div>
            <div className="text-2xl sm:text-3xl font-extrabold text-[#12345A] leading-none tracking-tight">
              {value}
            </div>
            <div className="text-xs font-semibold text-[#52607A] mt-1">{label}</div>
          </div>
        </div>
        {sublabel && (
          <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full bg-white border ${t.border} ${t.iconFg} shadow-xs`}>
            {sublabel}
          </span>
        )}
      </div>
      <svg
        viewBox="0 0 160 28"
        preserveAspectRatio="none"
        className="w-full h-8 absolute bottom-0 left-0 right-0 pointer-events-none opacity-90"
        aria-hidden="true"
      >
        <path d={`${path} L160,28 L0,28 Z`} fill={t.fill} opacity="0.7" />
        <path d={path} fill="none" stroke={t.stroke} strokeWidth="2.2" strokeLinecap="round" />
      </svg>
    </div>
  )
}

export function HeroBanner({
  greeting,
  subtitle,
  badge,
  children,
  rightContent,
}: {
  greeting: string
  subtitle: string
  badge?: string
  children?: React.ReactNode
  rightContent?: React.ReactNode
}) {
  return (
    <section className="relative overflow-hidden rounded-2xl bg-gradient-to-r from-[#DCEBFF] via-[#EEF5FF] to-[#C8E0FF] border border-blue-200/80 p-6 lg:p-7 shadow-xs">
      <svg
        viewBox="0 0 420 180"
        className="hidden md:block absolute right-0 bottom-0 h-full w-auto opacity-[0.14] text-[#12345A] pointer-events-none"
        fill="currentColor"
        aria-hidden="true"
      >
        <path d="M220 180V105h15V88h32c6-28 24-45 48-49V26h6v13c24 4 42 21 48 49h32v17h19v75H220z" />
        <rect x="160" y="128" width="60" height="52" />
        <rect x="172" y="116" width="36" height="12" />
        <rect x="0" y="160" width="420" height="20" />
      </svg>
      <div className="relative z-10 flex flex-col md:flex-row items-start md:items-center justify-between gap-5">
        <div className="max-w-2xl">
          {badge && (
            <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-white/90 border border-blue-200 text-[#12345A] text-[11px] font-bold mb-2.5 shadow-xs">
              <Sparkles className="w-3.5 h-3.5 text-[#F59E0B]" />
              {badge}
            </div>
          )}
          <h1 className="text-2xl sm:text-3xl font-extrabold text-[#12345A] tracking-tight">
            {greeting}
          </h1>
          <p className="text-sm text-[#355070] mt-1.5 leading-relaxed">{subtitle}</p>
          {children && <div className="flex flex-wrap gap-2.5 mt-4">{children}</div>}
        </div>
        {rightContent && <div className="relative z-10 shrink-0">{rightContent}</div>}
      </div>
    </section>
  )
}

export function AiAssistantPromoCard({ role }: { role: 'CITIZEN' | 'OFFICER' | 'ADMIN' }) {
  const navigate = useNavigate()
  const [query, setQuery] = useState('')
  const linkTo =
    role === 'CITIZEN' ? '/citizen/chat' : role === 'OFFICER' ? '/officer/review' : '/admin/agents'
  const prompts =
    role === 'CITIZEN'
      ? ['Submit a Complaint', 'Check Status', 'Know My Rights']
      : role === 'OFFICER'
        ? ['Review Sensitive Cases', 'Check Duplicates', 'SLA Risk Queue']
        : ['Monitor AI Agents', 'View Redacted Traces', 'Audit Policy Rules']

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    const q = query.trim()
    if (role === 'CITIZEN' && q) {
      navigate(`/citizen/chat?q=${encodeURIComponent(q)}`)
    } else {
      navigate(linkTo)
    }
  }

  return (
    <div className="rounded-2xl bg-gradient-to-br from-[#0F2C52] via-[#12345A] to-[#1D4ED8] text-white p-5 flex flex-col justify-between shadow-sm h-full">
      <div>
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-2 font-bold text-sm">
            <div className="w-8 h-8 rounded-lg bg-white/15 flex items-center justify-center">
              <Bot className="w-4 h-4 text-[#F59E0B]" />
            </div>
            AI Assistant
          </div>
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-400/20 text-emerald-200 text-[10px] font-bold">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
            Online
          </span>
        </div>
        <p className="text-xs text-blue-100/90 leading-relaxed mb-3">
          {role === 'CITIZEN'
            ? 'Hello! Describe your grievance in Marathi, Hindi, or English for guided filing.'
            : role === 'OFFICER'
              ? 'AI recommendations are ready for human verification. No case is auto-closed.'
              : 'Live visibility into agent executions, policy checks, and redacted traces.'}
        </p>
        <div className="space-y-1.5">
          {prompts.map((p) => (
            <Link
              key={p}
              to={linkTo}
              className="block px-3 py-1.5 rounded-lg bg-white/10 hover:bg-white/20 border border-white/10 text-xs font-medium transition-colors"
            >
              + {p}
            </Link>
          ))}
        </div>
      </div>

      <form onSubmit={handleSubmit} className="mt-4 flex items-center gap-1.5 bg-white rounded-xl p-1 pl-3">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={role === 'CITIZEN' ? 'Type your grievance...' : 'Open AI workspace...'}
          className="flex-1 min-w-0 text-xs text-[#172033] bg-transparent focus:outline-none"
        />
        <button
          type="submit"
          className="p-2 rounded-lg bg-[#2563EB] text-white hover:bg-blue-700 transition-colors cursor-pointer shrink-0"
          aria-label="Open AI Assistant"
        >
          <Send className="w-3.5 h-3.5" />
        </button>
      </form>
    </div>
  )
}

const STEP_STAGES = [
  { key: 'SUBMITTED', label: 'Submitted' },
  { key: 'AWAITING_REVIEW', label: 'Under Review' },
  { key: 'ASSIGNED', label: 'Assigned' },
  { key: 'UNDER_INVESTIGATION', label: 'In Progress' },
  { key: 'RESOLVED', label: 'Resolved' },
]

function stageIndex(status: string): number {
  const s = (status || '').toUpperCase()
  if (s === 'RESOLVED') return 4
  if (s === 'RESOLUTION_PROPOSED' || s === 'ACTION_IN_PROGRESS' || s === 'UNDER_INVESTIGATION') return 3
  if (s === 'ASSIGNED') return 2
  if (s === 'AWAITING_REVIEW' || s === 'AI_ANALYSIS') return 1
  return 0
}

export function StatusStepperCard({ latest }: { latest?: Grievance }) {
  const activeIdx = latest ? stageIndex(latest.status) : -1
  return (
    <div className="gov-card p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
        <div>
          <h2 className="text-sm font-bold text-[#12345A]">Latest Complaint Progress</h2>
          <p className="text-[11px] text-[#52607A]">
            {latest
              ? `${latest.reference_number} · ${latest.category_name || 'General'}`
              : 'Submit a grievance to track live workflow stages'}
          </p>
        </div>
        {latest && (
          <Link to={`/citizen/track/${latest.reference_number}`} className="text-xs font-semibold text-[#2563EB] hover:underline">
            View Timeline →
          </Link>
        )}
      </div>

      <div className="grid grid-cols-5 gap-2 items-center">
        {STEP_STAGES.map((st, idx) => {
          const done = idx <= activeIdx
          return (
            <div key={st.key} className="text-center relative">
              <div
                className={`w-8 h-8 mx-auto rounded-full flex items-center justify-center text-xs font-bold border-2 transition-colors ${
                  done
                    ? 'bg-[#2563EB] border-[#2563EB] text-white'
                    : 'bg-slate-50 border-slate-300 text-slate-400'
                }`}
              >
                {done ? <Check className="w-4 h-4" /> : idx + 1}
              </div>
              <div className={`text-[11px] mt-1.5 font-semibold ${done ? 'text-[#12345A]' : 'text-[#52607A]'}`}>
                {st.label}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
