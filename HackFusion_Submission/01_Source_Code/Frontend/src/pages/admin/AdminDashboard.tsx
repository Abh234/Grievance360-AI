import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  BarChart3,
  Bot,
  Building2,
  CheckCircle2,
  Clock,
  FileText,
  Loader2,
  Scale,
  ShieldAlert,
  UserPlus,
  Users,
} from 'lucide-react'
import {
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { PortalLayout } from '../../components/PortalLayout'
import { AiAssistantPromoCard, HeroBanner, KpiSparkCard } from '../../components/DashboardWidgets'
import { PriorityBadge, SlaBadge, StatusBadge } from '../../components/StatusBadge'
import { api } from '../../lib/api'
import type { AnalyticsOverview, HotspotsResponse } from '../../types'

const COLORS = ['#2563EB', '#F59E0B', '#15803D', '#7C3AED', '#DC2626', '#64748B']

export function AdminDashboard() {
  const [data, setData] = useState<AnalyticsOverview | null>(null)
  const [hotspots, setHotspots] = useState<HotspotsResponse | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const fetchLive = () => {
      api
        .get<AnalyticsOverview>('/analytics/overview')
        .then((res) => setData(res.data))
        .catch(() => {})
        .finally(() => setLoading(false))
      api
        .get<HotspotsResponse>('/analytics/hotspots')
        .then((res) => setHotspots(res.data))
        .catch(() => {})
    }
    fetchLive()
    const timer = window.setInterval(fetchLive, 10000)
    return () => window.clearInterval(timer)
  }, [])

  const sensitiveCount = data?.recent.filter((r) => r.is_sensitive).length ?? 0

  return (
    <PortalLayout title="Admin Dashboard">
      <div className="space-y-5">
        <HeroBanner
          badge="Single Administrator Console"
          greeting="Welcome, Administrator!"
          subtitle="System-wide governance across citizens, department officers, SLA rules, responsible-AI policies, and immutable audit logs."
          rightContent={
            <div className="flex items-center gap-2">
              <div className="bg-white/95 border border-blue-200 rounded-xl px-3.5 py-2.5 text-center shadow-xs">
                <div className="text-[10px] font-bold uppercase text-[#52607A]">Officers</div>
                <div className="text-xl font-extrabold text-[#12345A]">{data?.officers_count ?? '—'}</div>
              </div>
              <div className="bg-white/95 border border-blue-200 rounded-xl px-3.5 py-2.5 text-center shadow-xs">
                <div className="text-[10px] font-bold uppercase text-[#52607A]">Depts</div>
                <div className="text-xl font-extrabold text-[#12345A]">{data?.departments_count ?? '—'}</div>
              </div>
              <div className="bg-white/95 border border-blue-200 rounded-xl px-3.5 py-2.5 text-center shadow-xs">
                <div className="text-[10px] font-bold uppercase text-[#52607A]">Citizens</div>
                <div className="text-xl font-extrabold text-[#12345A]">{data?.citizens_count ?? '—'}</div>
              </div>
            </div>
          }
        >
          <Link
            to="/admin/users"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#12345A] text-white text-xs font-semibold hover:bg-[#1E4976]"
          >
            <UserPlus className="w-4 h-4 text-[#F59E0B]" />
            Add / Manage Officers
          </Link>
          <Link
            to="/admin/agents"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-white border border-blue-300 text-[#12345A] text-xs font-semibold hover:bg-blue-50"
          >
            <Bot className="w-4 h-4 text-[#2563EB]" />
            AI Agent Monitor
          </Link>
        </HeroBanner>

        {loading || !data ? (
          <div className="gov-card p-12 flex items-center justify-center text-[#12345A] gap-2">
            <Loader2 className="w-5 h-5 animate-spin" /> Loading system metrics...
          </div>
        ) : (
          <>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
              <KpiSparkCard label="Total Grievances" value={data.total} sublabel="Live DB" icon={FileText} tone="blue" />
              <KpiSparkCard label="Pending Cases" value={data.pending} icon={Clock} tone="amber" />
              <KpiSparkCard label="Resolved Cases" value={data.resolved} icon={CheckCircle2} tone="green" />
              <KpiSparkCard label="SLA Risk Alerts" value={data.sla_alerts.length} icon={AlertTriangle} tone="red" />
              <KpiSparkCard label="Sensitive Cases" value={sensitiveCount} icon={ShieldAlert} tone="purple" />
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
              <div className="lg:col-span-4 gov-card p-5">
                <h2 className="text-sm font-bold text-[#12345A] mb-3">Grievance Trends</h2>
                <div className="h-52">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={data.trend}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                      <XAxis dataKey="date" tick={{ fontSize: 10, fill: '#52607A' }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 10, fill: '#52607A' }} width={26} />
                      <Tooltip />
                      <Line type="monotone" dataKey="submitted" stroke="#2563EB" strokeWidth={2.5} name="Submitted" />
                      <Line type="monotone" dataKey="resolved" stroke="#15803D" strokeWidth={2.5} name="Resolved" />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="lg:col-span-4 gov-card p-5">
                <h2 className="text-sm font-bold text-[#12345A] mb-3">Complaints by Department</h2>
                <div className="h-52 flex items-center">
                  <ResponsiveContainer width="55%" height="100%">
                    <PieChart>
                      <Pie data={data.by_department || data.by_category} dataKey="count" nameKey="name" innerRadius={42} outerRadius={68} paddingAngle={2}>
                        {(data.by_department || data.by_category).map((_, i) => (
                          <Cell key={i} fill={COLORS[i % COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip />
                    </PieChart>
                  </ResponsiveContainer>
                  <div className="w-[45%] space-y-1.5 text-xs">
                    {(data.by_department || data.by_category).map((c, i) => (
                      <div key={c.name} className="flex items-center justify-between gap-1">
                        <span className="truncate flex items-center gap-1.5 text-[#52607A]">
                          <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ background: COLORS[i % COLORS.length] }} />
                          {c.name}
                        </span>
                        <span className="font-bold text-[#12345A]">{c.count}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              <div className="lg:col-span-4">
                <AiAssistantPromoCard role="ADMIN" />
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
              <div className="lg:col-span-8 gov-card overflow-hidden">
                <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
                  <h2 className="text-sm font-bold text-[#12345A]">Recent Grievances (All Departments)</h2>
                  <Link to="/admin/audit" className="text-xs font-semibold text-[#2563EB] hover:underline">
                    View Audit Trail →
                  </Link>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm text-left">
                    <thead className="bg-[#12345A] text-white text-xs uppercase">
                      <tr>
                        <th className="px-4 py-2.5">ID</th>
                        <th className="px-4 py-2.5">Category</th>
                        <th className="px-4 py-2.5">Department</th>
                        <th className="px-4 py-2.5">Status</th>
                        <th className="px-4 py-2.5">Priority</th>
                        <th className="px-4 py-2.5">SLA</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {data.recent.map((row) => (
                        <tr key={row.id} className="hover:bg-blue-50/40 transition-colors">
                          <td className="px-4 py-3 font-mono font-semibold text-[#12345A] whitespace-nowrap">
                            {row.reference_number}
                          </td>
                          <td className="px-4 py-3 text-xs">{row.category_name}</td>
                          <td className="px-4 py-3 text-xs text-[#52607A]">{row.department_name}</td>
                          <td className="px-4 py-3"><StatusBadge status={row.status} /></td>
                          <td className="px-4 py-3"><PriorityBadge priority={row.priority} /></td>
                          <td className="px-4 py-3"><SlaBadge risk={row.sla_risk_level} /></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="lg:col-span-4 gov-card p-5">
                <h2 className="text-sm font-bold text-[#12345A] mb-3">Quick Actions</h2>
                <div className="grid grid-cols-2 gap-3">
                  <Link to="/admin/users" className="p-3.5 rounded-xl bg-blue-50 border border-blue-100 hover:border-blue-300 text-center transition-colors">
                    <Users className="w-5 h-5 text-[#2563EB] mx-auto mb-1.5" />
                    <div className="text-xs font-semibold text-[#12345A]">Manage Officers</div>
                  </Link>
                  <Link to="/admin/departments" className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-100 hover:border-emerald-300 text-center transition-colors">
                    <Building2 className="w-5 h-5 text-emerald-600 mx-auto mb-1.5" />
                    <div className="text-xs font-semibold text-[#12345A]">Departments</div>
                  </Link>
                  <Link to="/admin/policies" className="p-3.5 rounded-xl bg-purple-50 border border-purple-100 hover:border-purple-300 text-center transition-colors">
                    <Scale className="w-5 h-5 text-purple-600 mx-auto mb-1.5" />
                    <div className="text-xs font-semibold text-[#12345A]">Policy Config</div>
                  </Link>
                  <Link to="/admin/analytics" className="p-3.5 rounded-xl bg-amber-50 border border-amber-100 hover:border-amber-300 text-center transition-colors">
                    <BarChart3 className="w-5 h-5 text-amber-600 mx-auto mb-1.5" />
                    <div className="text-xs font-semibold text-[#12345A]">Analytics</div>
                  </Link>
                </div>
              </div>
            </div>

            {hotspots && (
              <div className="grid lg:grid-cols-2 gap-4">
                <div className="gov-card p-5 space-y-3">
                  <h2 className="text-sm font-bold text-[#12345A]">Department Bottlenecks &amp; Avg Resolution Duration</h2>
                  <div className="space-y-2">
                    {hotspots.bottleneck_departments.slice(0, 5).map((b) => (
                      <div key={b.department} className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 flex items-center justify-between text-xs">
                        <div>
                          <div className="font-bold text-[#12345A]">{b.department}</div>
                          <div className="text-[11px] text-[#52607A]">{b.historical_count} historical cases · {b.avg_resolution_days}d avg</div>
                        </div>
                        <span className="px-2 py-0.5 rounded-full bg-amber-100 text-amber-900 font-bold text-[11px]">{b.open_live} open</span>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="gov-card p-5 space-y-3">
                  <h2 className="text-sm font-bold text-[#12345A]">Chronic Recurrence Categories</h2>
                  <div className="space-y-2">
                    {hotspots.chronic_categories.slice(0, 5).map((c) => (
                      <div key={c.category} className="p-2.5 rounded-lg bg-blue-50/50 border border-blue-200 flex items-center justify-between text-xs">
                        <span className="font-bold text-[#12345A]">{c.code ? `${c.code} · ` : ''}{c.category}</span>
                        <span className="font-mono text-[#2563EB]">{c.live_count} live · {c.historical_count} past</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </PortalLayout>
  )
}
