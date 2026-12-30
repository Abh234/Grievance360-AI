import React, { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  AlertCircle,
  Bell,
  CheckCircle2,
  Download,
  Loader2,
  MessageSquareHeart,
  RotateCcw,
  Star,
} from 'lucide-react'
import { PortalLayout } from '../../components/PortalLayout'
import { PriorityBadge, SlaBadge, StatusBadge } from '../../components/StatusBadge'
import { useAuth } from '../../context/AuthContext'
import { api, downloadGrievanceReceipt, extractApiError, formatDateTime } from '../../lib/api'
import type { Grievance, NotificationItem, PaginatedGrievances } from '../../types'

export function CitizenComplaintsPage() {
  const [data, setData] = useState<PaginatedGrievances | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api
      .get<PaginatedGrievances>('/grievances?page=1&page_size=50')
      .then((res) => setData(res.data))
      .finally(() => setLoading(false))
  }, [])

  return (
    <PortalLayout title="My Complaints">
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold text-[#12345A]">My Complaints</h1>
            <p className="text-xs text-[#52607A]">Track status, SLA deadlines, and history for every submitted grievance.</p>
          </div>
          <Link to="/citizen/submit" className="px-4 py-2 rounded-lg bg-[#2563EB] text-white text-sm font-semibold hover:bg-blue-700">
            + Submit New Grievance
          </Link>
        </div>
        <div className="gov-card overflow-x-auto">
          {loading ? (
            <div className="p-10 flex justify-center"><Loader2 className="w-5 h-5 animate-spin text-[#12345A]" /></div>
          ) : (
            <table className="w-full text-sm text-left">
              <thead className="bg-[#12345A] text-white text-xs uppercase">
                <tr>
                  <th className="px-4 py-3">Reference</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Department</th>
                  <th className="px-4 py-3">Priority</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">SLA Risk</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data?.items.map((row) => (
                  <tr key={row.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-mono font-semibold text-[#12345A] whitespace-nowrap">{row.reference_number}</td>
                    <td className="px-4 py-3 text-xs">{row.category_name}</td>
                    <td className="px-4 py-3 text-xs text-[#52607A]">{row.department_name || 'Pending'}</td>
                    <td className="px-4 py-3"><PriorityBadge priority={row.priority} /></td>
                    <td className="px-4 py-3"><StatusBadge status={row.status} /></td>
                    <td className="px-4 py-3"><SlaBadge risk={row.sla_risk_level} /></td>
                    <td className="px-4 py-3 text-right">
                      <Link to={`/citizen/track/${row.reference_number}`} className="px-3 py-1 rounded-lg bg-[#2563EB] text-white text-xs font-semibold hover:bg-blue-700">
                        Track
                      </Link>
                    </td>
                  </tr>
                ))}
                {data?.items.length === 0 && (
                  <tr>
                    <td colSpan={7} className="px-4 py-10 text-center text-xs text-[#52607A]">No grievances found.</td>
                  </tr>
                )}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </PortalLayout>
  )
}

export function CitizenTrackPage() {
  const { reference } = useParams()
  const [grievance, setGrievance] = useState<Grievance | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [rating, setRating] = useState(5)
  const [comments, setComments] = useState('')
  const [disputeReason, setDisputeReason] = useState('')
  const [notice, setNotice] = useState('')

  const load = () => {
    if (!reference) return
    setLoading(true)
    setError('')
    api
      .get<Grievance>(`/grievances/track/${encodeURIComponent(reference)}`)
      .then((res) => setGrievance(res.data))
      .catch((err) => setError(extractApiError(err, 'Grievance not found.')))
      .finally(() => setLoading(false))
  }

  useEffect(load, [reference])

  const submitFeedback = async (satisfied: boolean) => {
    if (!grievance) return
    try {
      await api.post(`/grievances/${grievance.id}/feedback`, { rating, satisfied, comments })
      setNotice(satisfied ? 'Thank you for your feedback!' : 'Feedback recorded. If dissatisfied, you may also open a dispute below.')
      load()
    } catch (err) {
      setError(extractApiError(err))
    }
  }

  const submitDispute = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!grievance) return
    try {
      await api.post(`/grievances/${grievance.id}/dispute`, { reason: disputeReason })
      setDisputeReason('')
      setNotice('Dispute registered. This grievance has been reopened automatically.')
      load()
    } catch (err) {
      setError(extractApiError(err))
    }
  }

  const uploadAttachment = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file || !grievance) return
    const fd = new FormData()
    fd.append('file', file)
    try {
      await api.post(`/grievances/${grievance.id}/attachments`, fd, { headers: { 'Content-Type': 'multipart/form-data' } })
      setNotice(`Uploaded evidence: ${file.name}`)
      load()
    } catch (err) {
      setError(extractApiError(err, 'Attachment upload failed.'))
    }
    e.target.value = ''
  }

  return (
    <PortalLayout title="Track Grievance">
      <div className="max-w-4xl mx-auto space-y-5">
        <Link to="/citizen/complaints" className="text-xs font-semibold text-[#2563EB] hover:underline">
          ← Back to My Complaints
        </Link>
        {loading ? (
          <div className="gov-card p-10 flex justify-center"><Loader2 className="w-5 h-5 animate-spin text-[#12345A]" /></div>
        ) : error && !grievance ? (
          <div className="gov-card p-8 text-rose-700 text-sm flex items-center gap-2"><AlertCircle className="w-5 h-5" /> {error}</div>
        ) : grievance ? (
          <>
            {notice && <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-700 text-xs">{notice}</div>}
            <div className="gov-card p-6 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 pb-4">
                <div>
                  <div className="text-xs text-[#52607A]">Reference Number</div>
                  <h1 className="text-2xl font-extrabold font-mono text-[#12345A]">{grievance.reference_number}</h1>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge status={grievance.status} />
                  <PriorityBadge priority={grievance.priority} />
                  <SlaBadge risk={grievance.sla_risk_level} />
                  <button
                    type="button"
                    onClick={() => downloadGrievanceReceipt(grievance)}
                    className="px-2.5 py-1 rounded-lg border border-slate-300 text-[#12345A] text-xs font-semibold hover:bg-slate-50 inline-flex items-center gap-1 cursor-pointer"
                  >
                    <Download className="w-3.5 h-3.5" /> Receipt
                  </button>
                </div>
              </div>
              <div className="grid sm:grid-cols-3 gap-4 text-xs">
                <div><div className="text-[#52607A]">Category</div><div className="font-bold text-[#12345A] mt-0.5">{grievance.category_name}</div></div>
                <div><div className="text-[#52607A]">Department</div><div className="font-bold text-[#12345A] mt-0.5">{grievance.department_name || 'Pending'}</div></div>
                <div><div className="text-[#52607A]">Location</div><div className="font-bold text-[#12345A] mt-0.5">{[grievance.district, grievance.village_ward].filter(Boolean).join(', ') || '—'}</div></div>
              </div>
              <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 text-sm text-[#172033]">
                <div className="text-xs font-semibold text-[#52607A] mb-1">Original Complaint ({grievance.original_language.toUpperCase()})</div>
                {grievance.original_text}
              </div>

              <div className="pt-2 border-t border-slate-200 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="text-xs font-bold text-[#12345A]">Evidence Attachments ({grievance.attachments?.length || 0})</div>
                  <label className="px-3 py-1.5 rounded-lg bg-blue-50 border border-blue-200 text-[#2563EB] text-xs font-semibold cursor-pointer hover:bg-blue-100">
                    + Upload Photo / PDF
                    <input type="file" accept=".png,.jpg,.jpeg,.webp,.pdf,.txt" onChange={uploadAttachment} className="hidden" />
                  </label>
                </div>
                {grievance.attachments && grievance.attachments.length > 0 && (
                  <div className="flex flex-wrap gap-2">
                    {grievance.attachments.map((att) => (
                      <span key={att.id} className="px-2.5 py-1 rounded-md bg-slate-100 border border-slate-200 text-[11px] text-[#12345A]">
                        {att.filename} ({Math.max(1, Math.round(att.size_bytes / 1024))} KB · {att.kind})
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>

            <div className="gov-card p-6">
              <h2 className="text-sm font-bold text-[#12345A] mb-4">Resolution Timeline</h2>
              <div className="space-y-4 border-l-2 border-[#2563EB]/30 pl-5">
                {grievance.timeline.map((evt, idx) => (
                  <div key={evt.id || idx} className="relative">
                    <CheckCircle2 className="w-4 h-4 text-[#2563EB] bg-white rounded-full absolute -left-[29px] top-0.5" />
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <StatusBadge status={evt.to_status} />
                      <span className="text-[11px] text-[#52607A]">{formatDateTime(evt.created_at)}</span>
                    </div>
                    <p className="text-xs text-[#52607A] mt-1">{evt.remarks}</p>
                  </div>
                ))}
              </div>
            </div>

            {/* Feedback & Dispute Section */}
            <div className="grid md:grid-cols-2 gap-4">
              <div className="gov-card p-5 space-y-3">
                <h3 className="text-sm font-bold text-[#12345A] flex items-center gap-2">
                  <MessageSquareHeart className="w-4 h-4 text-[#2563EB]" /> Rate Resolution
                </h3>
                <div className="flex gap-1">
                  {[1, 2, 3, 4, 5].map((n) => (
                    <button key={n} type="button" onClick={() => setRating(n)} className="cursor-pointer">
                      <Star className={`w-5 h-5 ${n <= rating ? 'fill-amber-400 text-amber-400' : 'text-slate-300'}`} />
                    </button>
                  ))}
                </div>
                <textarea rows={2} placeholder="Comments..." value={comments} onChange={(e) => setComments(e.target.value)} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs" />
                <div className="flex gap-2">
                  <button type="button" onClick={() => submitFeedback(true)} className="px-3 py-1.5 rounded-lg bg-[#15803D] text-white text-xs font-semibold cursor-pointer">Satisfied</button>
                  <button type="button" onClick={() => submitFeedback(false)} className="px-3 py-1.5 rounded-lg bg-amber-600 text-white text-xs font-semibold cursor-pointer">Dissatisfied</button>
                </div>
              </div>
              <form onSubmit={submitDispute} className="gov-card p-5 space-y-3">
                <h3 className="text-sm font-bold text-[#12345A] flex items-center gap-2">
                  <RotateCcw className="w-4 h-4 text-rose-600" /> Dispute &amp; Reopen
                </h3>
                <p className="text-[11px] text-[#52607A]">Not satisfied with the resolution? Registering a dispute automatically reopens the complaint.</p>
                <textarea required minLength={8} rows={2} placeholder="Explain why you are disputing (min 8 chars)..." value={disputeReason} onChange={(e) => setDisputeReason(e.target.value)} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs" />
                <button type="submit" className="px-3 py-1.5 rounded-lg bg-rose-600 text-white text-xs font-semibold hover:bg-rose-700 cursor-pointer">
                  Register Dispute &amp; Reopen
                </button>
              </form>
            </div>
          </>
        ) : null}
      </div>
    </PortalLayout>
  )
}

export function CitizenNotificationsPage() {
  const [items, setItems] = useState<NotificationItem[]>([])
  const load = () => api.get<NotificationItem[]>('/notifications').then((res) => setItems(res.data))
  useEffect(() => { load() }, [])

  const markRead = async (id: string) => {
    await api.post(`/notifications/${id}/read`)
    load()
  }

  return (
    <PortalLayout title="Notifications">
      <div className="max-w-3xl mx-auto space-y-4">
        <h1 className="text-2xl font-bold text-[#12345A] flex items-center gap-2">
          <Bell className="w-6 h-6 text-[#2563EB]" /> Notifications
        </h1>
        <div className="space-y-3">
          {items.map((n) => (
            <div key={n.id} className={`gov-card p-4 flex items-start justify-between gap-4 ${!n.is_read ? 'border-l-4 border-l-[#2563EB]' : ''}`}>
              <div>
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-sm font-bold text-[#12345A]">{n.title}</span>
                  <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-slate-100 text-[#52607A]">{n.channel} · {n.delivery_status}</span>
                </div>
                <p className="text-xs text-[#52607A] mt-1">{n.body}</p>
                <div className="text-[11px] text-slate-400 mt-1">{formatDateTime(n.created_at)}</div>
              </div>
              {!n.is_read && (
                <button type="button" onClick={() => markRead(n.id)} className="shrink-0 px-2.5 py-1 rounded bg-blue-50 text-[#2563EB] text-xs font-semibold cursor-pointer">
                  Mark Read
                </button>
              )}
            </div>
          ))}
          {items.length === 0 && <div className="gov-card p-8 text-center text-xs text-[#52607A]">No notifications.</div>}
        </div>
      </div>
    </PortalLayout>
  )
}

export function CitizenFeedbackPage() {
  const [items, setItems] = useState<Grievance[]>([])
  useEffect(() => {
    api.get<PaginatedGrievances>('/grievances?page=1&page_size=50').then((res) => setItems(res.data.items))
  }, [])
  return (
    <PortalLayout title="Feedback">
      <div className="max-w-3xl mx-auto space-y-4">
        <h1 className="text-2xl font-bold text-[#12345A]">Feedback &amp; Disputes</h1>
        <p className="text-xs text-[#52607A]">Select any grievance below to rate its resolution or reopen it via dispute.</p>
        <div className="space-y-2.5">
          {items.map((g) => (
            <Link key={g.id} to={`/citizen/track/${g.reference_number}`} className="gov-card p-4 flex items-center justify-between hover:border-[#2563EB] transition-colors">
              <div>
                <div className="font-mono text-sm font-bold text-[#12345A]">{g.reference_number}</div>
                <div className="text-xs text-[#52607A]">{g.category_name} · {g.department_name}</div>
              </div>
              <div className="flex items-center gap-3">
                <StatusBadge status={g.status} />
                <span className="text-xs font-semibold text-[#2563EB]">Rate / Dispute →</span>
              </div>
            </Link>
          ))}
        </div>
      </div>
    </PortalLayout>
  )
}

export function CitizenProfilePage() {
  const { user, refreshUser } = useAuth()
  const [form, setForm] = useState({
    full_name: user?.full_name || '',
    district: user?.district || '',
    taluka: user?.taluka || '',
    village_ward: user?.village_ward || '',
    preferred_language: user?.preferred_language || 'en',
  })
  const [saved, setSaved] = useState('')

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault()
    await api.patch('/auth/me', form)
    await refreshUser()
    setSaved('Profile updated successfully.')
  }

  return (
    <PortalLayout title="Profile">
      <div className="max-w-2xl mx-auto gov-card p-6 space-y-4">
        <h1 className="text-2xl font-bold text-[#12345A]">My Profile</h1>
        <div className="text-xs text-[#52607A]">Email: <strong>{user?.email}</strong> · Role: <strong>{user?.role}</strong></div>
        {saved && <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-700 text-xs">{saved}</div>}
        <form onSubmit={handleSave} className="space-y-3">
          <div>
            <label className="block text-xs font-semibold text-[#12345A] mb-1">Full Name</label>
            <input value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm" />
          </div>
          <div className="grid sm:grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold text-[#12345A] mb-1">District</label>
              <input value={form.district} onChange={(e) => setForm({ ...form, district: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#12345A] mb-1">Taluka</label>
              <input value={form.taluka} onChange={(e) => setForm({ ...form, taluka: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#12345A] mb-1">Ward / Village</label>
              <input value={form.village_ward} onChange={(e) => setForm({ ...form, village_ward: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm" />
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#12345A] mb-1">Preferred Language</label>
            <select value={form.preferred_language} onChange={(e) => setForm({ ...form, preferred_language: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white">
              <option value="en">English</option>
              <option value="mr">मराठी</option>
              <option value="hi">हिंदी</option>
            </select>
          </div>
          <button type="submit" className="px-5 py-2.5 rounded-lg bg-[#12345A] text-white text-sm font-semibold hover:bg-[#1E4976] cursor-pointer">
            Save Changes
          </button>
        </form>
      </div>
    </PortalLayout>
  )
}
