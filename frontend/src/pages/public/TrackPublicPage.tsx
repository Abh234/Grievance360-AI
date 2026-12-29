import React, { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { AlertCircle, Building2, CheckCircle2, Clock, FolderKanban, Loader2, Search, ShieldCheck } from 'lucide-react'
import { PublicLayout } from '../../components/PublicLayout'
import { StatusBadge, SlaBadge } from '../../components/StatusBadge'
import { api, extractApiError, formatDateTime } from '../../lib/api'

interface PublicTrackResult {
  reference_number: string
  status: string
  category_name: string | null
  department_name: string | null
  sla_risk_level: string
  created_at: string
  timeline: { to_status: string; remarks: string; created_at: string }[]
}

const STAGE_ORDER = ['SUBMITTED', 'AWAITING_REVIEW', 'ASSIGNED', 'ACTION_IN_PROGRESS', 'RESOLVED']

export function TrackPublicPage() {
  const [params] = useSearchParams()
  const [refNo, setRefNo] = useState(params.get('ref') || '')
  const [mobile, setMobile] = useState('')
  const [result, setResult] = useState<PublicTrackResult | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const handleTrack = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setResult(null)
    setLoading(true)
    try {
      const res = await api.post<PublicTrackResult>('/public/track', {
        reference_number: refNo.trim().toUpperCase(),
        mobile: mobile.trim(),
      })
      setResult(res.data)
    } catch (err) {
      setError(extractApiError(err, 'No grievance matched that reference number and mobile number.'))
    } finally {
      setLoading(false)
    }
  }

  const currentStageIdx = result
    ? Math.max(
        0,
        STAGE_ORDER.findIndex((s) => s === result.status || (result.status === 'UNDER_INVESTIGATION' && s === 'ACTION_IN_PROGRESS'))
      )
    : -1

  return (
    <PublicLayout>
      <div className="max-w-4xl mx-auto px-4 py-10 space-y-6">
        <div className="gov-card overflow-hidden">
          <div className="bg-gradient-to-r from-[#12345A] to-[#1D4E89] px-6 py-5 text-white flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-amber-300 uppercase tracking-wider">
                <ShieldCheck className="w-3.5 h-3.5" /> Privacy-Protected Citizen Lookup
              </div>
              <h1 className="text-2xl font-extrabold mt-0.5">Track Grievance Status</h1>
            </div>
            <button
              type="button"
              onClick={() => {
                setRefNo('GRV-2026-001001')
                setMobile('9000000003')
              }}
              className="px-3 py-1.5 rounded-lg bg-white/15 border border-white/25 text-xs font-semibold hover:bg-white/25 cursor-pointer"
            >
              Fill Sample ID
            </button>
          </div>

          <div className="p-6 sm:p-8 space-y-4">
            <p className="text-sm text-[#52607A]">
              Enter both your unique Grievance Reference Number and registered 10-digit mobile number to view live department progress and SLA status.
            </p>

            <form onSubmit={handleTrack} className="grid sm:grid-cols-12 gap-3">
              <div className="sm:col-span-5">
                <label className="block text-[11px] font-bold text-[#12345A] mb-1">Grievance Reference ID</label>
                <input
                  required
                  value={refNo}
                  onChange={(e) => setRefNo(e.target.value)}
                  placeholder="GRV-2026-001001"
                  className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30"
                />
              </div>
              <div className="sm:col-span-4">
                <label className="block text-[11px] font-bold text-[#12345A] mb-1">Registered Mobile Number</label>
                <input
                  required
                  value={mobile}
                  onChange={(e) => setMobile(e.target.value)}
                  placeholder="10-digit mobile"
                  className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30"
                />
              </div>
              <div className="sm:col-span-3 flex items-end">
                <button
                  type="submit"
                  disabled={loading}
                  className="w-full px-4 py-2.5 rounded-lg bg-[#2563EB] text-white text-sm font-semibold hover:bg-blue-700 flex items-center justify-center gap-2 cursor-pointer"
                >
                  {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
                  Track Now
                </button>
              </div>
            </form>

            {error && (
              <div className="p-3.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-sm flex items-start gap-2">
                <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
                <span>{error}</span>
              </div>
            )}
          </div>
        </div>

        {result && (
          <div className="gov-card p-6 sm:p-8 space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-4">
              <div>
                <div className="text-xs text-[#52607A]">Reference Number</div>
                <div className="text-2xl font-extrabold font-mono text-[#12345A]">{result.reference_number}</div>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge status={result.status} />
                <SlaBadge risk={result.sla_risk_level} />
              </div>
            </div>

            {/* 5-Stage Progress Stepper */}
            <div className="grid grid-cols-5 gap-2">
              {[
                { label: 'Submitted' },
                { label: 'Policy Review' },
                { label: 'Assigned' },
                { label: 'In Progress' },
                { label: 'Resolved' },
              ].map((st, idx) => {
                const active = idx <= currentStageIdx
                return (
                  <div key={st.label} className="text-center">
                    <div className={`h-2 rounded-full mb-1.5 ${active ? 'bg-[#2563EB]' : 'bg-slate-200'}`} />
                    <div className={`text-[11px] font-semibold ${active ? 'text-[#12345A]' : 'text-slate-400'}`}>{st.label}</div>
                  </div>
                )
              })}
            </div>

            <div className="grid sm:grid-cols-3 gap-4 text-xs">
              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                <div className="text-[#52607A] flex items-center gap-1"><FolderKanban className="w-3.5 h-3.5 text-[#2563EB]" /> Category</div>
                <div className="font-bold text-[#12345A] mt-1">{result.category_name || 'Pending Classification'}</div>
              </div>
              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                <div className="text-[#52607A] flex items-center gap-1"><Building2 className="w-3.5 h-3.5 text-[#2563EB]" /> Department</div>
                <div className="font-bold text-[#12345A] mt-1">{result.department_name || 'Pending Assignment'}</div>
              </div>
              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                <div className="text-[#52607A] flex items-center gap-1"><Clock className="w-3.5 h-3.5 text-[#2563EB]" /> Filed On</div>
                <div className="font-bold text-[#12345A] mt-1">{formatDateTime(result.created_at)}</div>
              </div>
            </div>

            <div>
              <h3 className="text-sm font-bold text-[#12345A] mb-3">Chronological Tracking Timeline</h3>
              <div className="space-y-3 border-l-2 border-[#2563EB]/30 pl-4">
                {result.timeline.map((evt, idx) => (
                  <div key={idx} className="relative">
                    <CheckCircle2 className="w-4 h-4 text-[#2563EB] bg-white rounded-full absolute -left-[25px] top-0.5" />
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <StatusBadge status={evt.to_status} />
                      <span className="text-[11px] text-[#52607A]">{formatDateTime(evt.created_at)}</span>
                    </div>
                    <p className="text-xs text-[#172033] mt-1">{evt.remarks}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
    </PublicLayout>
  )
}
