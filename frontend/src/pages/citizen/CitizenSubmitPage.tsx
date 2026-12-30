import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertCircle, CheckCircle2, Download, FileCheck2, Loader2, Printer, ShieldAlert, Sparkles } from 'lucide-react'
import { PortalLayout } from '../../components/PortalLayout'
import { StatusBadge } from '../../components/StatusBadge'
import { LocationPickerMap } from '../../components/LocationPickerMap'
import { api, downloadGrievanceReceipt, extractApiError, formatDateTime } from '../../lib/api'
import type { Category, DraftResponse, Grievance } from '../../types'

const TALUKAS = [
  'Nanded', 'Ardhapur', 'Mudkhed', 'Bhokar', 'Biloli', 'Degloor', 'Kandhar', 'Loha',
  'Naigaon', 'Hadgaon', 'Kinwat', 'Mahur', 'Dharmabad', 'Umri', 'Himayatnagar', 'Mukhed',
]

export function CitizenSubmitPage() {
  const [categories, setCategories] = useState<Category[]>([])
  const [form, setForm] = useState({
    category_id: '',
    language: 'en',
    text: '',
    district: 'Nanded',
    taluka: 'Nanded',
    village_ward: '',
    landmark: '',
    priority: 'Medium',
    latitude: null as number | null,
    longitude: null as number | null,
    is_anonymous: false,
  })
  const [draft, setDraft] = useState<DraftResponse | null>(null)
  const [editedTranslation, setEditedTranslation] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [submitted, setSubmitted] = useState<Grievance | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [isOnline, setIsOnline] = useState(typeof navigator !== 'undefined' ? navigator.onLine : true)
  const [queuedNotice, setQueuedNotice] = useState('')
  const [waInfo, setWaInfo] = useState<{ enabled: boolean; business_number: string; wa_me_url: string } | null>(null)

  const QUEUE_KEY = 'grievance360_offline_queue'

  const flushOfflineQueue = async () => {
    try {
      const raw = localStorage.getItem(QUEUE_KEY)
      if (!raw) return
      const pending: Record<string, unknown>[] = JSON.parse(raw)
      if (!pending.length) return
      const remaining: Record<string, unknown>[] = []
      let syncedRef = ''
      for (const item of pending) {
        try {
          const res = await api.post<Grievance>('/grievances', item)
          syncedRef = res.data.reference_number
          setSubmitted(res.data)
        } catch {
          remaining.push(item)
        }
      }
      localStorage.setItem(QUEUE_KEY, JSON.stringify(remaining))
      if (syncedRef) {
        setQueuedNotice(`Back online! Queued grievance synced once as ${syncedRef} (idempotent retry).`)
      }
    } catch {}
  }

  useEffect(() => {
    api.get<Category[]>('/categories').then((res) => setCategories(res.data)).catch(() => {})
    api.get<{ enabled: boolean; business_number: string; wa_me_url: string }>('/whatsapp/public-info').then((res) => setWaInfo(res.data)).catch(() => {})
    const onOnline = () => {
      setIsOnline(true)
      flushOfflineQueue()
    }
    const onOffline = () => setIsOnline(false)
    window.addEventListener('online', onOnline)
    window.addEventListener('offline', onOffline)
    return () => {
      window.removeEventListener('online', onOnline)
      window.removeEventListener('offline', onOffline)
    }
  }, [])

  const handleGenerateDraft = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setDraft(null)
    setConfirmed(false)
    setLoading(true)
    try {
      const res = await api.post<DraftResponse>('/grievances/draft', {
        text: form.text,
        language: form.language,
        district: form.district,
        taluka: form.taluka,
        village_ward: form.village_ward,
        landmark: form.landmark,
        category_id: form.category_id || null,
      })
      setDraft(res.data)
      setEditedTranslation(res.data.translated_text || form.text)
    } catch (err) {
      setError(extractApiError(err, 'Could not analyze complaint draft.'))
    } finally {
      setLoading(false)
    }
  }

  const handleConfirmSubmit = async () => {
    if (!confirmed) {
      setError('You must explicitly confirm the draft before submitting.')
      return
    }
    setError('')
    setLoading(true)
    const idempotencyKey = `submit-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
    const payload = {
      ...form,
      translated_text: editedTranslation.trim() || form.text,
      category_id: form.category_id || draft?.category_id || null,
      confirmed: true,
      idempotency_key: idempotencyKey,
    }
    if (!navigator.onLine) {
      const existing = JSON.parse(localStorage.getItem(QUEUE_KEY) || '[]')
      existing.push(payload)
      localStorage.setItem(QUEUE_KEY, JSON.stringify(existing))
      setQueuedNotice('You are offline. Report saved locally with idempotency key and will auto-submit once reconnected (single ticket guaranteed).')
      setLoading(false)
      return
    }
    try {
      const res = await api.post<Grievance>('/grievances', payload)
      setSubmitted(res.data)
    } catch (err) {
      setError(extractApiError(err, 'Submission failed.'))
    } finally {
      setLoading(false)
    }
  }

  if (submitted) {
    return (
      <PortalLayout title="Grievance Receipt">
        <div className="max-w-2xl mx-auto gov-card p-8 text-center space-y-5">
          <div className="w-14 h-14 rounded-full bg-emerald-100 text-[#15803D] flex items-center justify-center mx-auto">
            <CheckCircle2 className="w-8 h-8" />
          </div>
          {queuedNotice && (
            <div className="text-xs font-medium text-emerald-800 bg-emerald-50 border border-emerald-200 rounded-lg px-3 py-2">
              {queuedNotice}
            </div>
          )}
          <div>
            <h1 className="text-2xl font-bold text-[#12345A]">Grievance Submitted Successfully</h1>
            <p className="text-sm text-[#52607A] mt-1">
              Save your unique tracking reference number below.
            </p>
          </div>
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 inline-block min-w-[260px]">
            <div className="text-xs text-[#52607A]">Reference Number</div>
            <div className="text-2xl font-extrabold font-mono text-[#12345A] mt-0.5">
              {submitted.reference_number}
            </div>
            <div className="mt-2 flex items-center justify-center gap-2">
              <StatusBadge status={submitted.status} />
            </div>
          </div>
          <div className="text-xs text-[#52607A] space-y-1.5 max-w-md mx-auto text-left p-4 rounded-xl bg-slate-50 border border-slate-200">
            <div><strong>Department:</strong> {submitted.department_name || 'Pending Review'}</div>
            <div><strong>Category:</strong> {submitted.category_name || 'Pending Classification'}</div>
            <div><strong>Submitted On:</strong> {formatDateTime(submitted.created_at)}</div>
            <div><strong>SLA Deadline:</strong> {submitted.sla_deadline ? formatDateTime(submitted.sla_deadline) : 'As per policy'}</div>
            {submitted.latitude != null && submitted.longitude != null && (
              <div><strong>Pinned GPS:</strong> <span className="font-mono">{submitted.latitude.toFixed(6)}, {submitted.longitude.toFixed(6)}</span></div>
            )}
            {submitted.is_anonymous && (
              <div className="mt-2 p-2.5 rounded-lg bg-slate-900 text-white space-y-1">
                <div className="font-bold text-emerald-300">🔒 Zero-Exposure Anonymous Complaint Verified</div>
                <div className="text-[11px] text-slate-200">
                  Your identity is hidden from <strong>EVERYONE — including Officers &amp; Super Admin</strong>.
                </div>
                {submitted.anonymous_tracking_code && (
                  <div className="text-[11px] pt-1">
                    Save this ONE-TIME anonymous code: <strong className="font-mono text-amber-300">{submitted.anonymous_tracking_code}</strong>
                  </div>
                )}
              </div>
            )}
            {submitted.is_sensitive && (
              <div className="text-amber-800 font-semibold pt-1">
                Sensitive case protection applied: Identity is protected and human review is mandatory.
              </div>
            )}
          </div>
          <div className="flex flex-wrap justify-center gap-3 pt-2">
            <button
              type="button"
              onClick={() => downloadGrievanceReceipt(submitted)}
              className="px-4 py-2.5 rounded-lg bg-[#12345A] text-white text-sm font-semibold hover:bg-[#1E4976] inline-flex items-center gap-2 cursor-pointer"
            >
              <Download className="w-4 h-4" /> Download Receipt
            </button>
            <button
              type="button"
              onClick={() => window.print()}
              className="px-4 py-2.5 rounded-lg border border-slate-300 text-[#12345A] text-sm font-semibold hover:bg-slate-50 inline-flex items-center gap-2 cursor-pointer"
            >
              <Printer className="w-4 h-4" /> Print Receipt
            </button>
            <Link
              to={`/citizen/track/${submitted.reference_number}`}
              className="px-5 py-2.5 rounded-lg bg-[#2563EB] text-white text-sm font-semibold hover:bg-blue-700"
            >
              Track This Grievance
            </Link>
            <button
              type="button"
              onClick={() => { setSubmitted(null); setDraft(null); setEditedTranslation(''); setConfirmed(false); setForm({ ...form, text: '' }) }}
              className="px-5 py-2.5 rounded-lg border border-slate-300 text-[#12345A] text-sm font-semibold hover:bg-slate-50 cursor-pointer"
            >
              Submit Another
            </button>
          </div>
        </div>
      </PortalLayout>
    )
  }

  return (
    <PortalLayout title="Submit Grievance">
      <div className="max-w-4xl mx-auto space-y-5 min-w-0 overflow-x-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold text-[#12345A]">Submit a Grievance</h1>
            <p className="text-xs text-[#52607A] mt-0.5">
              Step 1: Fill details → Step 2: Review AI draft &amp; policy checks → Step 3: Explicitly confirm &amp; submit.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {waInfo?.wa_me_url && (
              <a
                href={waInfo.wa_me_url}
                target="_blank"
                rel="noreferrer"
                className="px-4 py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700"
              >
                Open WhatsApp ({waInfo.business_number}) →
              </a>
            )}
            <Link to="/citizen/chat" className="px-4 py-2 rounded-lg bg-[#12345A] text-white text-xs font-semibold hover:bg-[#1E4976]">
              Switch to AI Assistant Chat →
            </Link>
          </div>
        </div>

        {!isOnline && (
          <div className="p-3 rounded-lg bg-amber-50 border border-amber-300 text-amber-900 text-xs font-medium flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>Offline mode detected. Submissions are safely queued locally with an idempotency key and will auto-retry on reconnect (single reference guaranteed).</span>
          </div>
        )}

        {queuedNotice && (
          <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-medium flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{queuedNotice}</span>
          </div>
        )}

        {error && (
          <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-sm flex items-start gap-2">
            <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleGenerateDraft} className="gov-card p-6 space-y-4">
          <div className="grid sm:grid-cols-3 gap-4 min-w-0">
            <div>
              <label className="block text-xs font-semibold text-[#12345A] mb-1">Language</label>
              <select
                value={form.language}
                onChange={(e) => setForm({ ...form, language: e.target.value })}
                className="w-full px-3 py-2.5 rounded-lg border border-slate-300 text-sm bg-white"
              >
                <option value="en">English</option>
                <option value="mr">मराठी (Marathi)</option>
                <option value="hi">हिंदी (Hindi)</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#12345A] mb-1">Category (optional — AI can detect)</label>
              <select
                value={form.category_id}
                onChange={(e) => setForm({ ...form, category_id: e.target.value })}
                className="w-full px-3 py-2.5 rounded-lg border border-slate-300 text-sm bg-white"
              >
                <option value="">Auto-detect category</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} — {c.subcategory} {c.is_sensitive ? '(Sensitive)' : ''}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#12345A] mb-1">Priority</label>
              <select
                value={form.priority}
                onChange={(e) => setForm({ ...form, priority: e.target.value })}
                className="w-full px-3 py-2.5 rounded-lg border border-slate-300 text-sm bg-white"
              >
                <option value="Low">Low</option>
                <option value="Medium">Medium</option>
                <option value="High">High</option>
                <option value="Critical">Critical</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#12345A] mb-1">
              Complaint Description (Original text preserved) *
            </label>
            <textarea
              required
              minLength={3}
              rows={4}
              value={form.text}
              onChange={(e) => setForm({ ...form, text: e.target.value })}
              placeholder="Describe the issue clearly in English, Marathi (मराठी), or Hindi (हिंदी)..."
              className="w-full px-3 py-2.5 rounded-lg border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30"
            />
          </div>

          <div className="grid sm:grid-cols-4 gap-3">
            <input placeholder="District" value={form.district} onChange={(e) => setForm({ ...form, district: e.target.value })} className="px-3 py-2 rounded-lg border border-slate-300 text-sm" />
            <select value={form.taluka} onChange={(e) => setForm({ ...form, taluka: e.target.value })} className="px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white">
              {TALUKAS.map((tal) => (
                <option key={tal} value={tal}>{tal}</option>
              ))}
            </select>
            <input placeholder="Ward / Locality" value={form.village_ward} onChange={(e) => setForm({ ...form, village_ward: e.target.value })} className="px-3 py-2 rounded-lg border border-slate-300 text-sm" />
            <input placeholder="Landmark" value={form.landmark} onChange={(e) => setForm({ ...form, landmark: e.target.value })} className="px-3 py-2 rounded-lg border border-slate-300 text-sm" />
          </div>

          {/* Interactive Exact Location Map (GPS + Pin & Point) */}
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
            <LocationPickerMap
              latitude={form.latitude}
              longitude={form.longitude}
              onChange={({ lat, lng, addressLabel }) => {
                setForm((prev) => ({
                  ...prev,
                  latitude: lat,
                  longitude: lng,
                  landmark: prev.landmark || (addressLabel ? addressLabel.split(',').slice(0, 2).join(', ') : prev.landmark),
                }))
              }}
            />
          </div>

          {/* True Zero-Exposure Anonymous Complaint Toggle (Hidden even from Super Admin) */}
          <label className="flex items-start gap-3 p-4 rounded-xl border-2 border-slate-200 bg-white hover:border-[#12345A]/40 cursor-pointer transition">
            <input
              type="checkbox"
              checked={form.is_anonymous}
              onChange={(e) => setForm({ ...form, is_anonymous: e.target.checked })}
              className="mt-0.5 h-4 w-4 accent-[#12345A]"
            />
            <div className="text-xs">
              <div className="font-bold text-[#12345A] flex items-center gap-1.5">
                <ShieldAlert className="w-4 h-4 text-emerald-700" />
                Submit Anonymously (Verified Genuine • Hidden from EVERYONE including Super Admin)
              </div>
              <p className="text-[#52607A] mt-0.5">
                We verify you are a genuine citizen account at submission, then replace your identity with a one-way SHA-256 anonymous token. Neither Officers nor Super Admin can see your name, email, or phone number.
              </p>
            </div>
          </label>

          <button
            type="submit"
            disabled={loading}
            className="px-5 py-2.5 rounded-lg bg-[#2563EB] text-white text-sm font-semibold hover:bg-blue-700 inline-flex items-center gap-2 cursor-pointer"
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
            Generate Draft for Review
          </button>
        </form>

        {/* Draft Review & Explicit Confirmation */}
        {draft && (
          <div className="gov-card p-6 border-2 border-[#2563EB]/40 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3">
              <div className="flex items-center gap-2 font-bold text-[#12345A]">
                <FileCheck2 className="w-5 h-5 text-[#2563EB]" />
                Structured Grievance Draft (Not Yet Submitted)
              </div>
              <span className="px-2.5 py-0.5 rounded-full bg-blue-50 text-[#2563EB] text-xs font-semibold border border-blue-200">
                Confidence: {Math.round(draft.confidence * 100)}%
              </span>
            </div>

            <div className="grid sm:grid-cols-3 gap-4 text-xs">
              <div className="p-3 rounded-lg bg-slate-50">
                <div className="text-[#52607A]">Detected Language</div>
                <div className="font-bold text-[#12345A] uppercase mt-0.5">{draft.detected_language}</div>
              </div>
              <div className="p-3 rounded-lg bg-slate-50">
                <div className="text-[#52607A]">Recommended Category</div>
                <div className="font-bold text-[#12345A] mt-0.5">{draft.category_name || 'Human Review'}</div>
              </div>
              <div className="p-3 rounded-lg bg-slate-50">
                <div className="text-[#52607A]">Recommended Department</div>
                <div className="font-bold text-[#12345A] mt-0.5">{draft.department_name || 'Human Review'}</div>
              </div>
            </div>

            <div className="p-3 rounded-lg bg-blue-50/60 border border-blue-200 text-xs text-[#172033]">
              <strong>AI Explanation:</strong> {draft.explanation}
              <div className="mt-1 text-[#52607A]"><strong>Policy Rule:</strong> {draft.policy_rule}</div>
            </div>

            <div className="grid sm:grid-cols-2 gap-3 text-xs">
              <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                <div className="font-bold text-[#12345A] mb-1">Original Statement ({draft.detected_language.toUpperCase()} — Preserved)</div>
                <p className="text-[#172033] whitespace-pre-wrap">{form.text}</p>
              </div>
              <div className="p-3 rounded-lg bg-white border border-blue-200">
                <label className="block font-bold text-[#12345A] mb-1">
                  Editable Translation / Normalized Draft
                </label>
                <textarea
                  rows={3}
                  value={editedTranslation}
                  onChange={(e) => setEditedTranslation(e.target.value)}
                  className="w-full px-2.5 py-1.5 rounded-md border border-slate-300 text-xs focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30"
                />
              </div>
            </div>

            {draft.similar_cases && draft.similar_cases.length > 0 && (
              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                <div className="text-xs font-bold text-[#12345A]">
                  Similar Historical Cases (RAG Supporting Evidence Only — Does Not Override Policy)
                </div>
                <div className="grid sm:grid-cols-2 gap-2">
                  {draft.similar_cases.map((c, idx) => (
                    <div key={c.reference_number || idx} className="p-2.5 rounded-lg bg-white border border-slate-200 text-[11px] space-y-0.5">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono font-bold text-[#2563EB]">{c.reference_number}</span>
                        {c.similarity !== undefined && (
                          <span className="px-1.5 py-0.5 rounded bg-blue-50 text-[#12345A] font-semibold">
                            {Math.round(c.similarity * 100)}% match
                          </span>
                        )}
                      </div>
                      <p className="text-[#52607A] line-clamp-2">{c.summary}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {(draft.is_sensitive || draft.hide_identity) && (
              <div className="p-3 rounded-lg bg-amber-50 border border-amber-300 text-amber-900 text-xs flex items-start gap-2">
                <ShieldAlert className="w-4 h-4 mt-0.5 shrink-0" />
                <span>
                  <strong>Sensitive / Identity-Protection Flag Active:</strong> This complaint will be routed to mandatory human review, will never be auto-closed, and your identity will be masked from unauthorized roles.
                </span>
              </div>
            )}

            {draft.missing_fields && draft.missing_fields.length > 0 && (
              <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs">
                <strong>Missing Details Needed Before Submission:</strong> {draft.missing_fields.join('; ')}
              </div>
            )}

            <label className="flex items-start gap-2.5 p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs text-[#172033] cursor-pointer">
              <input
                type="checkbox"
                checked={confirmed}
                onChange={(e) => setConfirmed(e.target.checked)}
                className="mt-0.5 accent-[#12345A]"
              />
              <span>
                I have reviewed the draft above and <strong>explicitly confirm</strong> that I want to submit this grievance to generate an official tracking reference number.
              </span>
            </label>

            <button
              type="button"
              onClick={handleConfirmSubmit}
              disabled={!confirmed || loading}
              className="w-full sm:w-auto px-6 py-3 rounded-lg bg-[#15803D] text-white text-sm font-bold hover:bg-emerald-800 disabled:opacity-50 inline-flex items-center justify-center gap-2 cursor-pointer"
            >
              {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <CheckCircle2 className="w-4 h-4" />}
              Confirm &amp; Submit Official Grievance
            </button>
          </div>
        )}
      </div>
    </PortalLayout>
  )
}
