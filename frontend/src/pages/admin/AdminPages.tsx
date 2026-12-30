import React, { useEffect, useState } from 'react'
import { AlertCircle, Bot, Building2, CheckCircle2, FileText, Lock, Scale, Timer, UserPlus, Users } from 'lucide-react'
import { PortalLayout } from '../../components/PortalLayout'
import { api, extractApiError, formatDateTime } from '../../lib/api'
import type {
  AdminUser,
  AgentTraceItem,
  AuditLogItem,
  Category,
  Department,
  PolicyItem,
  SlaRule,
} from '../../types'

export function AdminUsersPage() {
  const [users, setUsers] = useState<AdminUser[]>([])
  const [departments, setDepartments] = useState<Department[]>([])
  const [roleFilter, setRoleFilter] = useState<'ALL' | 'CITIZEN' | 'OFFICER' | 'ADMIN'>('ALL')
  const [showAdd, setShowAdd] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    mobile: '',
    password: '',
    department_id: '',
    designation: 'Department Officer',
    district: 'Nanded',
    taluka: '',
    is_reviewer: false,
  })

  const load = () => {
    api.get<AdminUser[]>('/admin/users').then((res) => setUsers(res.data))
    api.get<Department[]>('/departments').then((res) => {
      setDepartments(res.data)
      if (!form.department_id && res.data.length > 0) {
        setForm((f) => ({ ...f, department_id: res.data[0].id }))
      }
    })
  }
  useEffect(() => { load() }, [])

  const toggleActive = async (u: AdminUser) => {
    setError('')
    setNotice('')
    try {
      await api.patch(`/admin/users/${u.id}`, { is_active: !u.is_active })
      setNotice(`Updated status for ${u.email}.`)
      load()
    } catch (err) {
      setError(extractApiError(err))
    }
  }

  const handleAddOfficer = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setNotice('')
    try {
      await api.post('/admin/officers', form)
      setNotice(`Officer ${form.full_name} added to the database and verified.`)
      setForm({
        full_name: '',
        email: '',
        mobile: '',
        password: '',
        department_id: departments[0]?.id || '',
        designation: 'Department Officer',
        district: 'Nanded',
        taluka: '',
        is_reviewer: false,
      })
      setShowAdd(false)
      load()
    } catch (err) {
      setError(extractApiError(err))
    }
  }

  const filtered = roleFilter === 'ALL' ? users : users.filter((u) => u.role === roleFilter)
  const adminCount = users.filter((u) => u.role === 'ADMIN').length
  const officerCount = users.filter((u) => u.role === 'OFFICER').length
  const citizenCount = users.filter((u) => u.role === 'CITIZEN').length

  return (
    <PortalLayout title="User Management">
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold text-[#12345A] flex items-center gap-2">
              <Users className="w-6 h-6 text-[#2563EB]" /> User &amp; Officer Management
            </h1>
            <p className="text-xs text-[#52607A] mt-0.5">
              Single Admin Policy enforced ({adminCount} Admin · {officerCount} Officers · {citizenCount} Citizens stored in DB).
            </p>
          </div>
          <button
            type="button"
            onClick={() => setShowAdd((v) => !v)}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#12345A] text-white text-xs font-bold hover:bg-[#1E4976] cursor-pointer"
          >
            <UserPlus className="w-4 h-4 text-[#F59E0B]" />
            {showAdd ? 'Cancel' : 'Add Department Officer'}
          </button>
        </div>

        {notice && (
          <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-700 text-xs flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4" /> {notice}
          </div>
        )}
        {error && (
          <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-center gap-2">
            <AlertCircle className="w-4 h-4" /> {error}
          </div>
        )}

        {showAdd && (
          <form onSubmit={handleAddOfficer} className="gov-card p-5 space-y-3 border-2 border-[#2563EB]/30">
            <div className="text-sm font-bold text-[#12345A]">Create New Department Officer Account</div>
            <div className="grid sm:grid-cols-3 gap-3">
              <input required placeholder="Full Name *" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className="px-3 py-2 rounded-lg border border-slate-300 text-xs" />
              <input required type="email" placeholder="Official Email *" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="px-3 py-2 rounded-lg border border-slate-300 text-xs" />
              <input required minLength={10} maxLength={15} placeholder="Mobile Number *" value={form.mobile} onChange={(e) => setForm({ ...form, mobile: e.target.value })} className="px-3 py-2 rounded-lg border border-slate-300 text-xs" />
              <input required type="password" minLength={8} placeholder="Initial Password (min 8 chars) *" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} className="px-3 py-2 rounded-lg border border-slate-300 text-xs" />
              <select required value={form.department_id} onChange={(e) => setForm({ ...form, department_id: e.target.value })} className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white">
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>{d.name} ({d.code})</option>
                ))}
              </select>
              <input placeholder="Designation" value={form.designation} onChange={(e) => setForm({ ...form, designation: e.target.value })} className="px-3 py-2 rounded-lg border border-slate-300 text-xs" />
              <input placeholder="District" value={form.district} onChange={(e) => setForm({ ...form, district: e.target.value })} className="px-3 py-2 rounded-lg border border-slate-300 text-xs" />
              <input placeholder="Taluka" value={form.taluka} onChange={(e) => setForm({ ...form, taluka: e.target.value })} className="px-3 py-2 rounded-lg border border-slate-300 text-xs" />
              <label className="flex items-center gap-2 text-xs text-[#172033] px-2 cursor-pointer">
                <input type="checkbox" checked={form.is_reviewer} onChange={(e) => setForm({ ...form, is_reviewer: e.target.checked })} className="accent-[#12345A]" />
                Sensitive Case Reviewer
              </label>
            </div>
            <button type="submit" className="px-5 py-2 rounded-lg bg-[#2563EB] text-white text-xs font-bold hover:bg-blue-700 cursor-pointer">
              Save Officer to Database
            </button>
          </form>
        )}

        <div className="flex flex-wrap gap-2">
          {(['ALL', 'OFFICER', 'CITIZEN', 'ADMIN'] as const).map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setRoleFilter(tab)}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold cursor-pointer transition-colors ${
                roleFilter === tab
                  ? 'bg-[#12345A] text-white'
                  : 'bg-white border border-slate-200 text-[#52607A] hover:bg-slate-50'
              }`}
            >
              {tab === 'ALL' ? `All (${users.length})` : tab === 'OFFICER' ? `Officers (${officerCount})` : tab === 'CITIZEN' ? `Citizens (${citizenCount})` : `Admin (${adminCount})`}
            </button>
          ))}
        </div>

        <div className="gov-card overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-[#12345A] text-white text-xs uppercase">
              <tr>
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Department / Designation</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtered.map((u) => (
                <tr key={u.id} className="hover:bg-blue-50/30">
                  <td className="px-4 py-3 font-semibold text-[#12345A]">{u.full_name}</td>
                  <td className="px-4 py-3 text-xs text-[#52607A] font-mono">{u.email}</td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-0.5 rounded-full text-[11px] font-bold ${
                      u.role === 'ADMIN'
                        ? 'bg-amber-100 text-amber-800'
                        : u.role === 'OFFICER'
                          ? 'bg-blue-50 text-[#2563EB]'
                          : 'bg-emerald-50 text-emerald-700'
                    }`}>
                      {u.role}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-xs text-[#52607A]">
                    {u.department_name ? `${u.department_name} · ${u.designation || 'Officer'}` : '—'}
                  </td>
                  <td className="px-4 py-3 text-xs">{u.is_active ? 'Active' : 'Disabled'}</td>
                  <td className="px-4 py-3 text-right">
                    {u.role === 'ADMIN' ? (
                      <span className="inline-flex items-center gap-1 text-[11px] text-amber-700 font-semibold">
                        <Lock className="w-3 h-3" /> Sole Admin
                      </span>
                    ) : (
                      <button type="button" onClick={() => toggleActive(u)} className="px-3 py-1 rounded border border-slate-300 text-xs font-semibold hover:bg-slate-50 cursor-pointer">
                        {u.is_active ? 'Disable' : 'Enable'}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </PortalLayout>
  )
}

export function AdminDepartmentsPage() {
  const [items, setItems] = useState<Department[]>([])
  const [form, setForm] = useState({ code: '', name: '', description: '', contact_email: '' })
  const load = () => api.get<Department[]>('/departments').then((res) => setItems(res.data))
  useEffect(() => { load() }, [])

  const add = async (e: React.FormEvent) => {
    e.preventDefault()
    await api.post('/admin/departments', form)
    setForm({ code: '', name: '', description: '', contact_email: '' })
    load()
  }

  return (
    <PortalLayout title="Departments">
      <div className="space-y-4">
        <h1 className="text-2xl font-bold text-[#12345A] flex items-center gap-2"><Building2 className="w-6 h-6 text-[#2563EB]" /> Department Directory</h1>
        <form onSubmit={add} className="gov-card p-4 grid sm:grid-cols-5 gap-2">
          <input required placeholder="Code (e.g. EDU)" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} className="px-3 py-2 rounded border border-slate-300 text-xs" />
          <input required placeholder="Department Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="px-3 py-2 rounded border border-slate-300 text-xs" />
          <input placeholder="Description" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="px-3 py-2 rounded border border-slate-300 text-xs" />
          <input placeholder="Contact Email" value={form.contact_email} onChange={(e) => setForm({ ...form, contact_email: e.target.value })} className="px-3 py-2 rounded border border-slate-300 text-xs" />
          <button type="submit" className="px-3 py-2 rounded bg-[#12345A] text-white text-xs font-semibold cursor-pointer">+ Add Department</button>
        </form>
        <div className="gov-card overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-[#12345A] text-white text-xs uppercase">
              <tr><th className="px-4 py-3">Code</th><th className="px-4 py-3">Name</th><th className="px-4 py-3">Description</th><th className="px-4 py-3">Contact</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((d) => (
                <tr key={d.id}>
                  <td className="px-4 py-3 font-mono font-bold text-[#12345A]">{d.code}</td>
                  <td className="px-4 py-3 font-semibold">{d.name}</td>
                  <td className="px-4 py-3 text-xs text-[#52607A]">{d.description}</td>
                  <td className="px-4 py-3 text-xs text-[#2563EB]">{d.contact_email}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </PortalLayout>
  )
}

export function AdminCategoriesPage() {
  const [items, setItems] = useState<Category[]>([])
  useEffect(() => { api.get<Category[]>('/categories').then((res) => setItems(res.data)) }, [])
  return (
    <PortalLayout title="Categories">
      <div className="space-y-4">
        <h1 className="text-2xl font-bold text-[#12345A]">Grievance Category Master</h1>
        <div className="gov-card overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-[#12345A] text-white text-xs uppercase">
              <tr><th className="px-4 py-3">Code</th><th className="px-4 py-3">Category</th><th className="px-4 py-3">Department</th><th className="px-4 py-3">Sensitive</th><th className="px-4 py-3">Hide ID</th><th className="px-4 py-3">SLA (hrs)</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((c) => (
                <tr key={c.id}>
                  <td className="px-4 py-3 font-mono font-bold text-[#12345A]">{c.code}</td>
                  <td className="px-4 py-3 text-xs font-semibold">{c.name} <span className="text-[#52607A] font-normal">· {c.subcategory}</span></td>
                  <td className="px-4 py-3 text-xs">{c.department_name}</td>
                  <td className="px-4 py-3 text-xs">{c.is_sensitive ? 'Yes' : 'No'}</td>
                  <td className="px-4 py-3 text-xs">{c.hide_identity ? 'Yes' : 'No'}</td>
                  <td className="px-4 py-3 text-xs font-bold">{c.default_sla_hours}h</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </PortalLayout>
  )
}

export function AdminPoliciesPage() {
  const [items, setItems] = useState<PolicyItem[]>([])
  const load = () => api.get<PolicyItem[]>('/admin/policies').then((res) => setItems(res.data))
  useEffect(() => { load() }, [])
  return (
    <PortalLayout title="Policy Configuration">
      <div className="space-y-4">
        <h1 className="text-2xl font-bold text-[#12345A] flex items-center gap-2"><Scale className="w-6 h-6 text-[#2563EB]" /> Responsible AI Policy Rules</h1>
        <div className="grid md:grid-cols-2 gap-4">
          {items.map((p) => (
            <div key={p.id} className="gov-card p-5 space-y-2">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-bold text-[#12345A]">{p.label}</h2>
                {p.locked && <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-amber-100 text-amber-800 text-[10px] font-bold"><Lock className="w-3 h-3" /> Locked</span>}
              </div>
              <p className="text-xs text-[#52607A]">{p.description}</p>
              <div className="text-xs font-mono bg-slate-50 border border-slate-200 px-3 py-1.5 rounded inline-block">
                Value: <strong>{p.value}</strong> · v{p.version}
              </div>
            </div>
          ))}
        </div>
      </div>
    </PortalLayout>
  )
}

export function AdminSlaPage() {
  const [items, setItems] = useState<SlaRule[]>([])
  useEffect(() => { api.get<SlaRule[]>('/admin/sla-rules').then((res) => setItems(res.data)) }, [])
  return (
    <PortalLayout title="SLA Management">
      <div className="space-y-4">
        <h1 className="text-2xl font-bold text-[#12345A] flex items-center gap-2"><Timer className="w-6 h-6 text-[#2563EB]" /> SLA Rules</h1>
        <div className="gov-card overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-[#12345A] text-white text-xs uppercase">
              <tr><th className="px-4 py-3">Rule Label</th><th className="px-4 py-3">Duration</th><th className="px-4 py-3">Warning At</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((r) => (
                <tr key={r.id}>
                  <td className="px-4 py-3 font-semibold text-[#12345A]">{r.label}</td>
                  <td className="px-4 py-3 text-xs font-bold">{r.duration_hours} hours</td>
                  <td className="px-4 py-3 text-xs">{r.warning_threshold_pct}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </PortalLayout>
  )
}

export function AdminAgentsPage() {
  const [agents, setAgents] = useState<{ name: string; state: string; mode: string }[]>([])
  const [traces, setTraces] = useState<AgentTraceItem[]>([])
  const [webhooks, setWebhooks] = useState<{ id: string; webhook_id: string; event_type: string; reference_number: string; department: string; status: string; payload: Record<string, unknown>; created_at: string }[]>([])
  const [selectedWf, setSelectedWf] = useState<string | null>(null)
  const [wfTraces, setWfTraces] = useState<AgentTraceItem[]>([])
  const [waStatus, setWaStatus] = useState<{
    configured: boolean
    enabled: boolean
    api_version: string
    phone_number_id: string
    business_number: string
    metrics: Record<string, number>
    recent_errors: { id: string; event_type: string; error: string; created_at: string }[]
  } | null>(null)
  const [waConvs, setWaConvs] = useState<{ id: string; contact_name: string; phone_masked: string; state: string; language: string; message_count: number }[]>([])

  const toggleWhatsApp = async () => {
    if (!waStatus) return
    const res = await api.post<{ enabled: boolean; configured: boolean }>('/whatsapp/toggle', { enabled: !waStatus.enabled })
    setWaStatus({ ...waStatus, enabled: res.data.enabled, configured: res.data.configured })
  }

  const openInspector = (workflowId: string) => {
    setSelectedWf(workflowId)
    api.get<AgentTraceItem[]>(`/ai/workflows/${workflowId}/traces`)
      .then((res) => setWfTraces(res.data || []))
      .catch(() => setWfTraces(traces.filter((t) => t.workflow_id === workflowId)))
  }

  useEffect(() => {
    api.get<{ agents: { name: string; state: string; mode: string }[]; traces: AgentTraceItem[] }>('/admin/agent-traces')
      .then((res) => {
        setAgents(res.data.agents || [])
        setTraces(res.data.traces || [])
      })
      .catch(() => {})
    api.get('/admin/webhooks').then((res) => setWebhooks(res.data || [])).catch(() => {})
    api.get('/whatsapp/status').then((res) => setWaStatus(res.data)).catch(() => {})
    api.get('/whatsapp/conversations').then((res) => setWaConvs(res.data || [])).catch(() => {})
  }, [])
  return (
    <PortalLayout title="AI Agent Monitor">
      <div className="space-y-5">
        <h1 className="text-2xl font-bold text-[#12345A] flex items-center gap-2"><Bot className="w-6 h-6 text-[#2563EB]" /> AI Agent Monitor &amp; Traces</h1>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
          {agents.map((a) => (
            <div key={a.name} className="gov-card p-4 space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-extrabold text-[#12345A]">{a.name}</span>
                <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                  a.state === 'active'
                    ? 'bg-emerald-100 text-emerald-700'
                    : a.state === 'blocked'
                      ? 'bg-rose-100 text-rose-700'
                      : 'bg-amber-100 text-amber-800'
                }`}>
                  {a.state}
                </span>
              </div>
              <p className="text-[11px] text-[#52607A]">{a.mode}</p>
            </div>
          ))}
        </div>
        <div className="gov-card overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-[#12345A] text-white text-xs uppercase">
              <tr><th className="px-4 py-3">Workflow</th><th className="px-4 py-3">Agent</th><th className="px-4 py-3">Status</th><th className="px-4 py-3">Latency</th><th className="px-4 py-3">Payload (Redacted)</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {traces.map((t) => (
                <tr key={t.id} className="hover:bg-blue-50/40">
                  <td className="px-4 py-3 font-mono text-xs">
                    <button
                      type="button"
                      onClick={() => openInspector(t.workflow_id)}
                      className="text-[#2563EB] font-bold hover:underline cursor-pointer"
                      title="Inspect 8-agent LangGraph execution timeline"
                    >
                      {t.workflow_id}
                    </button>
                  </td>
                  <td className="px-4 py-3 font-semibold text-[#12345A]">{t.agent_name}</td>
                  <td className="px-4 py-3 text-xs">{t.status}</td>
                  <td className="px-4 py-3 text-xs">{t.latency_ms} ms</td>
                  <td className="px-4 py-3 font-mono text-[11px] text-[#52607A]">{t.redacted_payload_json}</td>
                </tr>
              ))}
              {traces.length === 0 && (
                <tr><td colSpan={5} className="px-4 py-8 text-center text-xs text-[#52607A]">No agent traces recorded yet.</td></tr>
              )}
            </tbody>
          </table>
        </div>

        <div className="gov-card overflow-x-auto">
          <div className="px-4 py-3 border-b border-slate-200 bg-slate-50 flex items-center justify-between">
            <h2 className="text-sm font-bold text-[#12345A]">Simulated Webhook Dispatch Log (n8n / Zapier Trigger Events)</h2>
            <span className="text-[11px] text-[#52607A]">{webhooks.length} events</span>
          </div>
          <table className="w-full text-sm text-left">
            <thead className="bg-[#12345A] text-white text-xs uppercase">
              <tr><th className="px-4 py-3">Webhook ID</th><th className="px-4 py-3">Event</th><th className="px-4 py-3">Reference</th><th className="px-4 py-3">Status</th><th className="px-4 py-3">Payload</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {webhooks.map((w) => (
                <tr key={w.id}>
                  <td className="px-4 py-3 font-mono text-xs font-bold text-[#12345A]">{w.webhook_id}</td>
                  <td className="px-4 py-3 text-xs">{w.event_type}</td>
                  <td className="px-4 py-3 font-mono text-xs text-[#2563EB]">{w.reference_number}</td>
                  <td className="px-4 py-3 text-xs text-emerald-700 font-semibold">{w.status}</td>
                  <td className="px-4 py-3 font-mono text-[11px] text-[#52607A]">{JSON.stringify(w.payload)}</td>
                </tr>
              ))}
              {webhooks.length === 0 && (
                <tr><td colSpan={5} className="px-4 py-6 text-center text-xs text-[#52607A]">No webhook dispatches recorded yet.</td></tr>
              )}
            </tbody>
          </table>
        </div>

        {/* Meta WhatsApp Cloud API Integration Monitor */}
        {waStatus && (
          <div className="gov-card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3">
              <div>
                <h2 className="text-sm font-bold text-[#12345A]">Meta WhatsApp Cloud API Integration ({waStatus.api_version})</h2>
                <p className="text-[11px] text-[#52607A]">
                  Status: <strong>{waStatus.configured ? 'Credentials Configured' : 'Unconfigured (Simulator Active)'}</strong> · Phone ID: <span className="font-mono">{waStatus.phone_number_id}</span>
                </p>
              </div>
              <button
                type="button"
                onClick={toggleWhatsApp}
                className={`px-3.5 py-1.5 rounded-lg text-xs font-bold cursor-pointer ${
                  waStatus.enabled ? 'bg-emerald-600 text-white' : 'bg-slate-200 text-[#12345A]'
                }`}
              >
                {waStatus.enabled ? 'WhatsApp Enabled (Click to Disable)' : 'WhatsApp Disabled (Click to Enable)'}
              </button>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-center">
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200"><div className="text-lg font-extrabold text-[#12345A]">{waStatus.metrics.total_inbound}</div><div className="text-[11px] text-[#52607A]">Inbound Msgs</div></div>
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200"><div className="text-lg font-extrabold text-[#2563EB]">{waStatus.metrics.whatsapp_complaints}</div><div className="text-[11px] text-[#52607A]">WA Complaints</div></div>
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200"><div className="text-lg font-extrabold text-emerald-700">{waStatus.metrics.processed_events}</div><div className="text-[11px] text-[#52607A]">Processed Events</div></div>
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200"><div className="text-lg font-extrabold text-rose-600">{waStatus.metrics.failed_messages}</div><div className="text-[11px] text-[#52607A]">Failed Msgs</div></div>
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200"><div className="text-lg font-extrabold text-amber-700">{waStatus.metrics.failed_events}</div><div className="text-[11px] text-[#52607A]">Webhook Errors</div></div>
            </div>
            {waConvs.length > 0 && (
              <div className="space-y-1.5">
                <div className="text-xs font-bold text-[#12345A]">Recent WhatsApp Conversations</div>
                {waConvs.slice(0, 5).map((c) => (
                  <div key={c.id} className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 text-xs flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-[#12345A]">{c.contact_name} ({c.phone_masked})</span>
                    <span className="text-[11px] text-[#52607A]">{c.state} · {c.language.toUpperCase()} · {c.message_count} msgs</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {selectedWf && (
          <div className="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4">
            <div className="bg-white rounded-2xl max-w-3xl w-full max-h-[85vh] overflow-y-auto shadow-2xl border border-slate-200">
              <div className="px-6 py-4 bg-[#12345A] text-white flex items-center justify-between sticky top-0">
                <div>
                  <div className="text-xs text-blue-200">LangGraph 8-Agent Execution Timeline</div>
                  <div className="font-mono font-bold text-sm">{selectedWf}</div>
                </div>
                <button
                  type="button"
                  onClick={() => setSelectedWf(null)}
                  className="px-3 py-1 rounded-lg bg-white/15 hover:bg-white/25 text-xs font-semibold cursor-pointer"
                >
                  Close
                </button>
              </div>
              <div className="p-6 space-y-4">
                <div className="text-xs text-[#52607A]">
                  Pipeline Order: <span className="font-mono text-[#12345A]">INTAKE → CLASSIFICATION → RAG → DUPLICATE → POLICY → PREDICTIVE → ACTION → SUPERVISOR</span>
                </div>
                <div className="space-y-2.5 border-l-2 border-[#2563EB]/30 pl-4">
                  {wfTraces.map((step) => (
                    <div key={step.id} className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-1">
                      <div className="flex items-center justify-between">
                        <span className="font-extrabold text-[#12345A]">{step.agent_name}</span>
                        <span className="font-mono text-[11px] text-[#2563EB]">{step.status} · {step.latency_ms} ms</span>
                      </div>
                      <pre className="font-mono text-[11px] text-[#52607A] whitespace-pre-wrap break-all">{step.redacted_payload_json}</pre>
                    </div>
                  ))}
                </div>
                {webhooks.filter((w) => w.payload?.workflow_id === selectedWf).map((w) => (
                  <div key={w.id} className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-xs space-y-1">
                    <div className="font-bold text-emerald-900">Webhook Dispatched: {w.webhook_id} ({w.event_type})</div>
                    <pre className="font-mono text-[11px] text-emerald-800 whitespace-pre-wrap">{JSON.stringify(w.payload, null, 2)}</pre>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
    </PortalLayout>
  )
}

export function AdminAuditPage() {
  const [logs, setLogs] = useState<AuditLogItem[]>([])
  useEffect(() => { api.get<AuditLogItem[]>('/admin/audit-logs').then((res) => setLogs(res.data)) }, [])
  return (
    <PortalLayout title="Audit Logs">
      <div className="space-y-4">
        <h1 className="text-2xl font-bold text-[#12345A] flex items-center gap-2"><FileText className="w-6 h-6 text-[#2563EB]" /> Immutable Audit Logs</h1>
        <div className="gov-card overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-[#12345A] text-white text-xs uppercase">
              <tr><th className="px-4 py-3">Time</th><th className="px-4 py-3">Actor</th><th className="px-4 py-3">Action</th><th className="px-4 py-3">Agent / Policy</th><th className="px-4 py-3">Explanation</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {logs.map((l) => (
                <tr key={l.id}>
                  <td className="px-4 py-2.5 text-[11px] text-[#52607A] whitespace-nowrap">{formatDateTime(l.created_at)}</td>
                  <td className="px-4 py-2.5 text-xs font-semibold text-[#12345A]">{l.actor_role}</td>
                  <td className="px-4 py-2.5 font-mono text-xs">{l.action}</td>
                  <td className="px-4 py-2.5 text-xs text-[#52607A]">{[l.agent_name, l.policy_rule].filter(Boolean).join(' · ') || '—'}</td>
                  <td className="px-4 py-2.5 text-xs text-[#52607A]">{l.explanation}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </PortalLayout>
  )
}

interface DatasetFileReport {
  name: string
  present: boolean
  row_count: number
  headers: string[]
  expected_headers?: string[]
  message?: string
}

export function AdminSettingsPage() {
  const [files, setFiles] = useState<DatasetFileReport[]>([])
  const [policy, setPolicy] = useState('')
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [importing, setImporting] = useState(false)

  const loadStatus = () => {
    api
      .get<{ files: DatasetFileReport[]; import_policy: string }>('/admin/datasets/status')
      .then((res) => {
        setFiles(res.data.files || [])
        setPolicy(res.data.import_policy || '')
      })
      .catch(() => {})
  }
  useEffect(loadStatus, [])

  const handleUpload = async (file: File) => {
    setError('')
    setNotice('')
    const formData = new FormData()
    formData.append('file', file)
    try {
      const res = await api.post<{ message: string }>('/admin/datasets/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      setNotice(`${file.name}: ${res.data.message}`)
      loadStatus()
    } catch (err) {
      setError(extractApiError(err, 'File upload failed.'))
    }
  }

  const handleImportAll = async () => {
    setError('')
    setNotice('')
    setImporting(true)
    try {
      const res = await api.post<{
        departments_imported: number
        officers_created: number
        categories_imported: number
        sla_rules_created: number
        historical_cases_imported: number
        errors: string[]
        missing_files: string[]
      }>('/admin/datasets/import')
      const d = res.data
      setNotice(
        `Imported: ${d.departments_imported} departments, ${d.officers_created} officers, ${d.categories_imported} categories, ${d.sla_rules_created} SLA rules, ${d.historical_cases_imported} historical cases.` +
          (d.missing_files.length ? ` Missing: ${d.missing_files.join(', ')}.` : ''),
      )
      if (d.errors.length) setError(d.errors.join(' | '))
      loadStatus()
    } catch (err) {
      setError(extractApiError(err, 'Dataset import failed.'))
    } finally {
      setImporting(false)
    }
  }

  return (
    <PortalLayout title="System Settings">
      <div className="max-w-4xl space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold text-[#12345A]">HackFusion 4.0 Dataset Importer &amp; Settings</h1>
            <p className="text-xs text-[#52607A] mt-0.5">{policy}</p>
          </div>
          <button
            type="button"
            onClick={handleImportAll}
            disabled={importing}
            className="px-4 py-2.5 rounded-xl bg-[#15803D] text-white text-xs font-bold hover:bg-emerald-800 disabled:opacity-60 cursor-pointer"
          >
            {importing ? 'Importing...' : 'Import Uploaded CSVs into Database'}
          </button>
        </div>

        {notice && (
          <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" /> {notice}
          </div>
        )}
        {error && (
          <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" /> {error}
          </div>
        )}

        <div className="space-y-3">
          {files.map((f) => (
            <div key={f.name} className="gov-card p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-mono font-bold text-sm text-[#12345A]">{f.name}</span>
                  <div className="text-[11px] text-[#52607A] mt-0.5">
                    {f.message || `Validated ${f.row_count} rows · ${f.headers.length} columns found`}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <span className={`px-2.5 py-1 rounded-full text-xs font-bold ${f.present ? 'bg-emerald-100 text-emerald-700' : 'bg-amber-100 text-amber-800'}`}>
                    {f.present ? `Ready (${f.row_count} rows)` : 'Missing'}
                  </span>
                  <label className="px-3 py-1.5 rounded-lg bg-[#2563EB] text-white text-xs font-semibold hover:bg-blue-700 cursor-pointer">
                    Upload CSV
                    <input
                      type="file"
                      accept=".csv"
                      className="hidden"
                      onChange={(e) => {
                        const file = e.target.files?.[0]
                        if (file) handleUpload(file)
                        e.target.value = ''
                      }}
                    />
                  </label>
                </div>
              </div>
              {f.expected_headers && f.expected_headers.length > 0 && (
                <div className="text-[11px] text-[#52607A] bg-slate-50 border border-slate-200 rounded-lg p-2.5">
                  <strong className="text-[#12345A]">Expected HackFusion Columns:</strong>{' '}
                  <span className="font-mono">{f.expected_headers.join(', ')}</span>
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </PortalLayout>
  )
}
