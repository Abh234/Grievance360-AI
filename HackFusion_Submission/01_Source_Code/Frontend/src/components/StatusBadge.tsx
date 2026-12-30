const STATUS_STYLES: Record<string, string> = {
  RESOLVED: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  SUBMITTED: 'bg-blue-50 text-blue-700 border-blue-200',
  AI_ANALYSIS: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  AWAITING_REVIEW: 'bg-amber-50 text-amber-800 border-amber-200',
  ASSIGNED: 'bg-sky-50 text-sky-700 border-sky-200',
  UNDER_INVESTIGATION: 'bg-orange-50 text-orange-700 border-orange-200',
  ACTION_IN_PROGRESS: 'bg-orange-50 text-orange-700 border-orange-200',
  RESOLUTION_PROPOSED: 'bg-teal-50 text-teal-700 border-teal-200',
  DISPUTED: 'bg-rose-50 text-rose-700 border-rose-200',
  REOPENED: 'bg-rose-50 text-rose-700 border-rose-200',
  ESCALATED: 'bg-red-50 text-red-700 border-red-200',
  CANDIDATE: 'bg-amber-50 text-amber-800 border-amber-200',
  CONFIRMED: 'bg-blue-50 text-blue-700 border-blue-200',
  SEPARATED: 'bg-slate-100 text-slate-700 border-slate-200',
  FALSE_POSITIVE: 'bg-slate-100 text-slate-600 border-slate-200',
}

const PRIORITY_STYLES: Record<string, string> = {
  CRITICAL: 'bg-red-100 text-red-700 border-red-200',
  HIGH: 'bg-amber-100 text-amber-800 border-amber-200',
  MEDIUM: 'bg-blue-50 text-blue-700 border-blue-200',
  LOW: 'bg-emerald-50 text-emerald-700 border-emerald-200',
}

const SLA_STYLES: Record<string, string> = {
  BREACHED: 'bg-red-100 text-red-700 border-red-200',
  HIGH: 'bg-rose-50 text-rose-700 border-rose-200',
  MEDIUM: 'bg-amber-50 text-amber-700 border-amber-200',
  LOW: 'bg-emerald-50 text-emerald-700 border-emerald-200',
}

function humanize(value: string) {
  return value.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase()).toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase())
}

export function StatusBadge({ status }: { status: string }) {
  const key = status.toUpperCase()
  const cls = STATUS_STYLES[key] || 'bg-slate-100 text-slate-700 border-slate-200'
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border whitespace-nowrap ${cls}`}>
      {humanize(status)}
    </span>
  )
}

export function PriorityBadge({ priority }: { priority: string }) {
  const key = priority.toUpperCase()
  const cls = PRIORITY_STYLES[key] || 'bg-slate-100 text-slate-700 border-slate-200'
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold border whitespace-nowrap ${cls}`}>
      {humanize(priority)}
    </span>
  )
}

export function SlaBadge({ risk }: { risk: string }) {
  const key = (risk || 'LOW').toUpperCase()
  const cls = SLA_STYLES[key] || 'bg-slate-100 text-slate-700 border-slate-200'
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold border whitespace-nowrap ${cls}`}>
      {key === 'BREACHED' ? 'Overdue' : `${humanize(key)} Risk`}
    </span>
  )
}

export function LanguageSwitcher({ compact = false }: { compact?: boolean }) {
  const current = localStorage.getItem('g360_lang') || 'en'
  const langs = [
    { code: 'en', label: 'English' },
    { code: 'mr', label: 'मराठी' },
    { code: 'hi', label: 'हिंदी' },
  ]
  return (
    <div className="inline-flex items-center rounded-lg border border-slate-200 bg-white overflow-hidden">
      {langs.map((l) => (
        <button
          key={l.code}
          type="button"
          onClick={() => {
            localStorage.setItem('g360_lang', l.code)
            window.dispatchEvent(new CustomEvent('g360-lang', { detail: l.code }))
          }}
          className={`px-2.5 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
            current === l.code
              ? 'bg-[#12345A] text-white'
              : 'text-[#52607A] hover:bg-slate-100'
          } ${compact ? 'px-2 py-1' : ''}`}
        >
          {l.label}
        </button>
      ))}
    </div>
  )
}
