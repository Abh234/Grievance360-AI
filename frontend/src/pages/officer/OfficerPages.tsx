import React, { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { AlertCircle, CheckCircle2, GitMerge, Loader2, ShieldAlert, Timer } from 'lucide-react'
import { PortalLayout } from '../../components/PortalLayout'
import { PriorityBadge, SlaBadge, StatusBadge } from '../../components/StatusBadge'
import { LocationPickerMap } from '../../components/LocationPickerMap'
import { useAuth } from '../../context/AuthContext'
import { api, extractApiError, formatDateTime } from '../../lib/api'
import type { EscalationItem, Grievance, IncidentGroup, PaginatedGrievances } from '../../types'

export function OfficerComplaintsPage() {
  const [data, setData] = useState<PaginatedGrievances | null>(null)
  const [statusFilter, setStatusFilter] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    const qs = statusFilter ? `&status=${encodeURIComponent(statusFilter)}` : ''
    api
      .get<PaginatedGrievances>(`/grievances?page=1&page_size=50${qs}`)
      .then((res) => setData(res.data))
      .finally(() => setLoading(false))
  }, [statusFilter])

  return (
    <PortalLayout title="Assigned Complaints">
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold text-[#12345A]">Complaint Queue</h1>
            <p className="text-xs text-[#52607A]">Department-scoped cases and mandatory human review items.</p>
          </div>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 rounded-lg border border-slate-300 bg-white text-xs font-medium"
          >
            <option value="">All Statuses</option>
            <option value="SUBMITTED">Submitted</option>
            <option value="AWAITING_REVIEW">Awaiting Review</option>
            <option value="ASSIGNED">Assigned</option>
            <option value="UNDER_INVESTIGATION">Under Investigation</option>
            <option value="RESOLUTION_PROPOSED">Resolution Proposed</option>
            <option value="RESOLVED">Resolved</option>
            <option value="REOPENED">Reopened</option>
            <option value="ESCALATED">Escalated</option>
          </select>
        </div>

        <div className="gov-card overflow-x-auto">
          {loading ? (
            <div className="p-10 flex justify-center"><Loader2 className="w-5 h-5 animate-spin text-[#12345A]" /></div>
          ) : (
            <table className="w-full text-sm text-left">
              <thead className="bg-[#12345A] text-white text-xs uppercase">
                <tr>
                  <th className="px-4 py-3">ID</th>
                  <th className="px-4 py-3">Citizen</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Priority</th>
                  <th className="px-4 py-3">Sentiment / AI</th>
                  <th className="px-4 py-3">Policy</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">SLA</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data?.items.map((row) => (
                  <tr key={row.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-mono font-semibold text-[#12345A] whitespace-nowrap">
                      <div>{row.reference_number}</div>
                      {(row.escalation_level ?? 0) > 0 && (
                        <span className="inline-block mt-0.5 px-1.5 py-0.5 rounded bg-rose-100 text-rose-700 text-[10px] font-bold">
                          L{row.escalation_level}{row.needs_human_intervention ? ' • INTERVENTION' : ''}
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-xs">{row.citizen_name}</td>
                    <td className="px-4 py-3 text-xs">{row.category_name}</td>
                    <td className="px-4 py-3">
                      <PriorityBadge priority={row.priority} />
                      {typeof row.holistic_priority_score === 'number' && (
                        <div className="text-[10px] text-slate-500 mt-0.5 font-mono">score {row.holistic_priority_score.toFixed(2)}</div>
                      )}
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <span className={`inline-block px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                        row.sentiment === 'Distressed' || row.sentiment === 'Urgent'
                          ? 'bg-amber-100 text-amber-800'
                          : 'bg-slate-100 text-slate-700'
                      }`}>
                        {row.sentiment || 'Concerned'}
                      </span>
                      {row.prompt_injection_flagged && (
                        <div className="mt-1 inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-rose-100 text-rose-700 text-[10px] font-bold">
                          <ShieldAlert className="w-3 h-3" /> Injection Blocked
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3 text-xs font-medium text-[#52607A]">{row.policy_status}</td>
                    <td className="px-4 py-3"><StatusBadge status={row.status} /></td>
                    <td className="px-4 py-3"><SlaBadge risk={row.sla_risk_level} /></td>
                    <td className="px-4 py-3 text-right">
                      <Link to={`/officer/complaints/${row.id}`} className="px-3 py-1 rounded-lg bg-[#2563EB] text-white text-xs font-semibold hover:bg-blue-700">
                        Open Case
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </PortalLayout>
  )
}

export function OfficerCaseDetailPage() {
  const { id } = useParams()
  const [grievance, setGrievance] = useState<Grievance | null>(null)
  const [waMessages, setWaMessages] = useState<{ id: string; direction: string; body: string; delivery_status: string; created_at: string }[]>([])
  const [toStatus, setToStatus] = useState('UNDER_INVESTIGATION')
  const [remarks, setRemarks] = useState('')
  const [reviewDecision, setReviewDecision] = useState('APPROVE')
  const [reviewRemarks, setReviewRemarks] = useState('')
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')

  const load = () => {
    if (!id) return
    api.get<Grievance>(`/grievances/${id}`).then((res) => {
      setGrievance(res.data)
      if (res.data.whatsapp_conversation_id) {
        api.get(`/whatsapp/conversations/${res.data.whatsapp_conversation_id}`).then((c) => setWaMessages(c.data.messages || [])).catch(() => {})
      }
    }).catch((err) => setError(extractApiError(err)))
  }
  useEffect(load, [id])

  const handleStatus = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!id) return
    setError('')
    setNotice('')
    try {
      await api.patch(`/grievances/${id}/status`, { to_status: toStatus, remarks })
      setRemarks('')
      setNotice('Status updated and recorded in audit trail.')
      load()
    } catch (err) {
      setError(extractApiError(err))
    }
  }

  const handleReview = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!id) return
    setError('')
    setNotice('')
    try {
      await api.post(`/grievances/${id}/review`, { decision: reviewDecision, remarks: reviewRemarks })
      setReviewRemarks('')
      setNotice('Human review recorded.')
      load()
    } catch (err) {
      setError(extractApiError(err))
    }
  }

  const uploadResolutionProof = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file || !id) return
    setError('')
    setNotice('')
    const fd = new FormData()
    fd.append('file', file)
    try {
      await api.post(`/grievances/${id}/attachments?kind=resolution_proof`, fd, { headers: { 'Content-Type': 'multipart/form-data' } })
      setNotice(`Resolution proof uploaded: ${file.name}`)
      load()
    } catch (err) {
      setError(extractApiError(err, 'Upload failed.'))
    }
    e.target.value = ''
  }

  return (
    <PortalLayout title="Case Workspace">
      <div className="max-w-5xl mx-auto space-y-5">
        <Link to="/officer/complaints" className="text-xs font-semibold text-[#2563EB] hover:underline">← Back to Queue</Link>
        {notice && <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-700 text-xs">{notice}</div>}
        {error && <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-center gap-2"><AlertCircle className="w-4 h-4" />{error}</div>}
        {grievance && (
          <div className="grid lg:grid-cols-12 gap-5">
            <div className="lg:col-span-7 space-y-4">
              {grievance.is_anonymous && (
                <div className="p-3 rounded-xl bg-slate-900 text-white text-xs flex items-center gap-2">
                  <ShieldAlert className="w-4 h-4 text-emerald-300 shrink-0" />
                  <span>
                    <strong>Verified Genuine Anonymous Complaint:</strong> Citizen identity is cryptographically hidden from <strong>Officers &amp; Super Admin</strong>.
                  </span>
                </div>
              )}
              {grievance.latitude != null && grievance.longitude != null && (
                <div className="gov-card p-4">
                  <LocationPickerMap
                    latitude={grievance.latitude}
                    longitude={grievance.longitude}
                    readOnly
                    heightClass="h-56"
                  />
                </div>
              )}
              <div className="gov-card p-6 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3">
                  <div>
                    <div className="text-xs text-[#52607A]">Case Reference</div>
                    <h1 className="text-2xl font-extrabold font-mono text-[#12345A]">{grievance.reference_number}</h1>
                  </div>
                  <div className="flex items-center gap-2">
                    {grievance.whatsapp_origin && (
                      <span className="px-2.5 py-0.5 rounded-full bg-emerald-100 text-emerald-800 text-[11px] font-bold">
                        WhatsApp Origin
                      </span>
                    )}
                    <StatusBadge status={grievance.status} />
                    <SlaBadge risk={grievance.sla_risk_level} />
                  </div>
                </div>
                {grievance.is_sensitive && (
                  <div className="p-3 rounded-lg bg-amber-50 border border-amber-300 text-amber-900 text-xs flex items-center gap-2">
                    <ShieldAlert className="w-4 h-4 shrink-0" />
                    <strong>Sensitive Case:</strong> Cannot be auto-closed. Identity protection enforced.
                  </div>
                )}
                <div className="grid sm:grid-cols-2 gap-3 text-xs">
                  <div><span className="text-[#52607A]">Citizen:</span> <strong>{grievance.citizen_name}</strong></div>
                  <div><span className="text-[#52607A]">Mobile:</span> <strong>{grievance.citizen_mobile}</strong></div>
                  <div><span className="text-[#52607A]">Category:</span> <strong>{grievance.category_name}</strong></div>
                  <div><span className="text-[#52607A]">Department:</span> <strong>{grievance.department_name}</strong></div>
                  <div><span className="text-[#52607A]">AI Confidence:</span> <strong>{grievance.ai_confidence ? `${Math.round(grievance.ai_confidence * 100)}%` : '—'}</strong></div>
                  <div><span className="text-[#52607A]">Policy Status:</span> <strong>{grievance.policy_status}</strong></div>
                </div>
                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 text-sm text-[#172033]">
                  <div className="text-xs font-semibold text-[#52607A] mb-1">Original Statement ({grievance.original_language.toUpperCase()})</div>
                  {grievance.original_text}
                </div>
              </div>

              <div className="gov-card p-6 space-y-4">
                <h2 className="text-sm font-bold text-[#12345A]">AI Decision &amp; RAG Historical Evidence</h2>
                {grievance.ai_decisions && grievance.ai_decisions.length > 0 ? (
                  <div className="space-y-2">
                    {grievance.ai_decisions.map((d) => (
                      <div key={d.id} className="p-3 rounded-xl bg-blue-50/60 border border-blue-200 text-xs space-y-1">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-bold text-[#12345A]">{d.agent_name} · {d.policy_rule}</span>
                          <span className="font-mono text-[11px] text-[#2563EB]">{Math.round(d.confidence * 100)}% confidence · {d.model_name}</span>
                        </div>
                        <p className="text-[#172033]">{d.explanation}</p>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-[#52607A]">No AI decision record stored for this grievance.</p>
                )}
                {grievance.similar_cases && grievance.similar_cases.length > 0 && (
                  <div className="space-y-2 pt-2 border-t border-slate-200">
                    <div className="text-xs font-bold text-[#12345A]">Supporting Historical Precedents (RAG — Evidence Only)</div>
                    {grievance.similar_cases.map((c) => (
                      <div key={c.source_id} className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-1">
                        <div className="flex items-center justify-between">
                          <span className="font-mono font-bold text-[#12345A]">{c.source_id} · {c.category_code}</span>
                          <span className="text-[#15803D] font-semibold">{Math.round(c.similarity * 100)}% match</span>
                        </div>
                        <p className="text-[#52607A]">{c.resolution_summary}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="gov-card p-6">
                <h2 className="text-sm font-bold text-[#12345A] mb-3">Append-Only Status History</h2>
                <div className="space-y-3 border-l-2 border-[#2563EB]/30 pl-4">
                  {grievance.timeline.map((evt, idx) => (
                    <div key={evt.id || idx} className="relative">
                      <CheckCircle2 className="w-4 h-4 text-[#2563EB] bg-white rounded-full absolute -left-[25px] top-0.5" />
                      <div className="flex items-center justify-between gap-2">
                        <StatusBadge status={evt.to_status} />
                        <span className="text-[11px] text-[#52607A]">{formatDateTime(evt.created_at)}</span>
                      </div>
                      <p className="text-xs text-[#52607A] mt-1">{evt.remarks}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            <div className="lg:col-span-5 space-y-4">
              <form onSubmit={handleStatus} className="gov-card p-5 space-y-3">
                <h2 className="text-sm font-bold text-[#12345A]">Update Case Status</h2>
                <select value={toStatus} onChange={(e) => setToStatus(e.target.value)} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white">
                  <option value="UNDER_INVESTIGATION">Under Investigation</option>
                  <option value="ACTION_IN_PROGRESS">Action in Progress</option>
                  <option value="RESOLUTION_PROPOSED">Resolution Proposed</option>
                  <option value="RESOLVED" disabled={grievance.is_sensitive && !grievance.human_reviewed}>
                    {grievance.is_sensitive && !grievance.human_reviewed ? 'Resolved (Complete Human Review First)' : 'Resolved'}
                  </option>
                  <option value="ESCALATED">Escalated</option>
                </select>
                {grievance.is_sensitive && !grievance.human_reviewed && (
                  <div className="p-2.5 rounded-lg bg-amber-50 border border-amber-200 text-amber-900 text-[11px]">
                    <strong>Step 1 Required:</strong> Submit the <strong>Human Review Decision</strong> card below before marking this sensitive case as Resolved.
                  </div>
                )}
                <textarea rows={3} placeholder="Investigation / action remarks..." value={remarks} onChange={(e) => setRemarks(e.target.value)} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs" />
                <button type="submit" className="w-full py-2.5 rounded-lg bg-[#2563EB] text-white text-xs font-bold hover:bg-blue-700 cursor-pointer">
                  Save Status Transition
                </button>
              </form>

              <form onSubmit={handleReview} className="gov-card p-5 space-y-3 border-t-4 border-t-amber-500">
                <h2 className="text-sm font-bold text-[#12345A]">Human Review Decision</h2>
                <p className="text-[11px] text-[#52607A]">Rejecting an AI recommendation never rejects the citizen&apos;s grievance.</p>
                <select value={reviewDecision} onChange={(e) => setReviewDecision(e.target.value)} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white">
                  <option value="APPROVE">Approve AI Recommendation</option>
                  <option value="EDIT">Override / Edit Recommendation</option>
                  <option value="REJECT_RECOMMENDATION">Reject AI Recommendation (Keep Case Open)</option>
                  <option value="ESCALATE">Escalate to Senior Officer</option>
                </select>
                <textarea rows={2} placeholder="Reviewer note..." value={reviewRemarks} onChange={(e) => setReviewRemarks(e.target.value)} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs" />
                <button type="submit" className="w-full py-2.5 rounded-lg bg-[#12345A] text-white text-xs font-bold hover:bg-[#1E4976] cursor-pointer">
                  Record Human Review
                </button>
              </form>

              <div className="gov-card p-5 space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <h2 className="text-sm font-bold text-[#12345A]">Evidence &amp; Resolution Proof ({grievance.attachments?.length || 0})</h2>
                  <label className="px-3 py-1.5 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-700 text-xs font-semibold cursor-pointer hover:bg-emerald-100">
                    + Upload Proof
                    <input type="file" accept=".png,.jpg,.jpeg,.webp,.pdf,.txt" onChange={uploadResolutionProof} className="hidden" />
                  </label>
                </div>
                {grievance.attachments && grievance.attachments.length > 0 ? (
                  <div className="space-y-1.5">
                    {grievance.attachments.map((att) => (
                      <div key={att.id} className="p-2 rounded-lg bg-slate-50 border border-slate-200 text-xs flex items-center justify-between">
                        <span className="font-medium text-[#12345A] truncate">{att.filename}</span>
                        <span className="text-[11px] text-[#52607A]">{att.kind} · {Math.max(1, Math.round(att.size_bytes / 1024))} KB</span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-[#52607A]">No attachments uploaded yet.</p>
                )}
              </div>

              {grievance.whatsapp_origin && waMessages.length > 0 && (
                <div className="gov-card p-5 space-y-2.5">
                  <h2 className="text-sm font-bold text-[#12345A]">Linked WhatsApp Conversation ({waMessages.length})</h2>
                  <div className="max-h-56 overflow-y-auto space-y-2">
                    {waMessages.map((m) => (
                      <div key={m.id} className={`p-2.5 rounded-lg text-xs ${m.direction === 'INBOUND' ? 'bg-slate-100 text-[#172033]' : 'bg-emerald-50 border border-emerald-200 text-emerald-950'}`}>
                        <div className="text-[10px] font-bold text-[#52607A] mb-0.5">{m.direction} · {m.delivery_status}</div>
                        <div className="whitespace-pre-line">{m.body}</div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </PortalLayout>
  )
}

export function OfficerReviewQueuePage() {
  const [items, setItems] = useState<Grievance[]>([])
  useEffect(() => {
    api.get<PaginatedGrievances>('/grievances?status=AWAITING_REVIEW&page_size=50').then((res) => setItems(res.data.items))
  }, [])
  return (
    <PortalLayout title="Human Review Queue">
      <div className="space-y-4">
        <h1 className="text-2xl font-bold text-[#12345A] flex items-center gap-2">
          <ShieldAlert className="w-6 h-6 text-amber-500" /> Human Review Queue
        </h1>
        <p className="text-xs text-[#52607A]">Sensitive cases, identity-hiding cases, and low-confidence recommendations requiring authorized human oversight.</p>
        <div className="space-y-3">
          {items.map((g) => (
            <div key={g.id} className="gov-card p-5 flex flex-wrap items-center justify-between gap-4 border-l-4 border-l-amber-500">
              <div className="space-y-1 max-w-2xl">
                <div className="flex items-center gap-2">
                  <span className="font-mono font-bold text-[#12345A]">{g.reference_number}</span>
                  <StatusBadge status={g.status} />
                  {g.hide_identity && <span className="px-2 py-0.5 rounded bg-amber-100 text-amber-800 text-[10px] font-bold">Identity Protected</span>}
                </div>
                <p className="text-xs text-[#52607A]">{g.original_text}</p>
              </div>
              <Link to={`/officer/complaints/${g.id}`} className="px-4 py-2 rounded-lg bg-[#12345A] text-white text-xs font-semibold hover:bg-[#1E4976]">
                Review Case →
              </Link>
            </div>
          ))}
          {items.length === 0 && <div className="gov-card p-8 text-center text-xs text-[#52607A]">No cases currently awaiting review.</div>}
        </div>
      </div>
    </PortalLayout>
  )
}

export function OfficerIncidentsPage() {
  const [groups, setGroups] = useState<IncidentGroup[]>([])
  const load = () => api.get<IncidentGroup[]>('/incidents').then((res) => setGroups(res.data))
  useEffect(() => { load() }, [])

  const review = async (id: string, status: string) => {
    await api.post(`/incidents/${id}/review`, { status, remarks: `Officer marked as ${status}` })
    load()
  }

  return (
    <PortalLayout title="Duplicate Incidents">
      <div className="space-y-4">
        <h1 className="text-2xl font-bold text-[#12345A] flex items-center gap-2">
          <GitMerge className="w-6 h-6 text-[#2563EB]" /> Potential Duplicate Incidents
        </h1>
        <p className="text-xs text-[#52607A]">Every individual citizen grievance ID and tracking right is preserved even when linked to a common incident.</p>
        <div className="space-y-4">
          {groups.map((grp) => (
            <div key={grp.id} className="gov-card p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-mono text-xs font-bold text-[#2563EB]">{grp.incident_code}</span>
                  <h2 className="text-base font-bold text-[#12345A]">{grp.title}</h2>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={grp.status} />
                  <span className="text-xs font-semibold text-[#52607A]">Confidence: {Math.round(grp.confidence * 100)}%</span>
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                {grp.grievances.map((g) => (
                  <Link key={g.id} to={`/officer/complaints/${g.id}`} className="px-3 py-1.5 rounded-lg bg-slate-50 border border-slate-200 text-xs font-mono hover:border-[#2563EB]">
                    {g.reference_number} · {Math.round(g.combined_score * 100)}%
                  </Link>
                ))}
              </div>
              <div className="flex flex-wrap gap-2 pt-2 border-t border-slate-100">
                <button type="button" onClick={() => review(grp.id, 'CONFIRMED')} className="px-3 py-1 rounded bg-[#2563EB] text-white text-xs font-semibold cursor-pointer">Confirm Group</button>
                <button type="button" onClick={() => review(grp.id, 'SEPARATED')} className="px-3 py-1 rounded bg-slate-200 text-[#12345A] text-xs font-semibold cursor-pointer">Separate Cases</button>
                <button type="button" onClick={() => review(grp.id, 'FALSE_POSITIVE')} className="px-3 py-1 rounded bg-amber-100 text-amber-800 text-xs font-semibold cursor-pointer">Mark False Positive</button>
              </div>
            </div>
          ))}
        </div>
      </div>
    </PortalLayout>
  )
}

export function OfficerEscalationsPage() {
  const [items, setItems] = useState<EscalationItem[]>([])
  const [scanResult, setScanResult] = useState('')
  const [scanning, setScanning] = useState(false)
  const load = () => api.get<EscalationItem[]>('/escalations').then((res) => setItems(res.data))
  useEffect(() => { load() }, [])
  const runSlaScan = async () => {
    setScanning(true)
    setScanResult('')
    try {
      const res = await api.post<{ scanned: number; total_high_risk: number; newly_escalated: number }>('/ai/sla-scan')
      setScanResult(`Scanned ${res.data.scanned} open grievances: ${res.data.total_high_risk} high-risk, ${res.data.newly_escalated} new pre-emptive escalations created.`)
      await load()
    } finally {
      setScanning(false)
    }
  }
  return (
    <PortalLayout title="SLA & Escalations">
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-2xl font-bold text-[#12345A] flex items-center gap-2"><Timer className="w-6 h-6 text-rose-600" /> Escalations</h1>
          <button
            type="button"
            onClick={runSlaScan}
            disabled={scanning}
            className="px-4 py-2 rounded-xl bg-[#12345A] text-white text-xs font-semibold hover:bg-[#1E4976] disabled:opacity-60"
          >
            {scanning ? 'Scanning SLA Risk...' : 'Run Proactive SLA Breach Scan'}
          </button>
        </div>
        {scanResult && <div className="p-3 rounded-lg bg-blue-50 border border-blue-200 text-[#12345A] text-xs font-medium">{scanResult}</div>}
        <div className="gov-card overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-[#12345A] text-white text-xs uppercase">
              <tr><th className="px-4 py-3">Reference</th><th className="px-4 py-3">Level</th><th className="px-4 py-3">Reason</th><th className="px-4 py-3">Status</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((e) => (
                <tr key={e.id}>
                  <td className="px-4 py-3 font-mono font-semibold text-[#12345A]">{e.reference_number}</td>
                  <td className="px-4 py-3 text-xs">{e.level}</td>
                  <td className="px-4 py-3 text-xs text-[#52607A]">{e.reason}</td>
                  <td className="px-4 py-3"><StatusBadge status={e.status} /></td>
                </tr>
              ))}
              {items.length === 0 && <tr><td colSpan={4} className="px-4 py-8 text-center text-xs text-[#52607A]">No escalations recorded.</td></tr>}
            </tbody>
          </table>
        </div>
      </div>
    </PortalLayout>
  )
}

export function OfficerProfilePage() {
  const { user } = useAuth()
  return (
    <PortalLayout title="Officer Profile">
      <div className="max-w-xl gov-card p-6 space-y-3">
        <h1 className="text-2xl font-bold text-[#12345A]">Officer Profile</h1>
        <div className="text-sm space-y-1.5 text-[#172033]">
          <div><strong>Name:</strong> {user?.full_name}</div>
          <div><strong>Email:</strong> {user?.email}</div>
          <div><strong>Designation:</strong> {user?.designation || 'Department Officer'}</div>
          <div><strong>Department:</strong> {user?.department_name || 'Assigned Department'}</div>
          <div><strong>Jurisdiction:</strong> {[user?.district, user?.taluka].filter(Boolean).join(' · ') || 'Demo District'}</div>
        </div>
      </div>
    </PortalLayout>
  )
}
