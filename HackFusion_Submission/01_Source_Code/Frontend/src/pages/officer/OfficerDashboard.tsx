import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  Clock,
  GitMerge,
  Loader2,
  ShieldAlert,
  TrendingUp,
} from 'lucide-react'
import {
  Bar,
  BarChart,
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
import { HeroBanner, KpiSparkCard } from '../../components/DashboardWidgets'
import { PriorityBadge, SlaBadge, StatusBadge } from '../../components/StatusBadge'
import { useAuth } from '../../context/AuthContext'
import { api } from '../../lib/api'
import type { AnalyticsOverview, HotspotsResponse, IncidentGroup } from '../../types'

const COLORS = ['#2563EB', '#F59E0B', '#15803D', '#7C3AED', '#64748B']
const PRIORITY_COLORS: Record<string, string> = {
  Critical: '#DC2626',
  High: '#F59E0B',
  Medium: '#2563EB',
  Low: '#15803D',
}

export function OfficerDashboard() {
  const { user } = useAuth()
  const [data, setData] = useState<AnalyticsOverview | null>(null)
  const [incidents, setIncidents] = useState<IncidentGroup[]>([])
  const [hotspots, setHotspots] = useState<HotspotsResponse | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const fetchLive = () => {
      Promise.all([
        api.get<AnalyticsOverview>('/analytics/overview'),
        api.get<IncidentGroup[]>('/incidents'),
      ])
        .then(([ov, inc]) => {
          setData(ov.data)
          setIncidents(inc.data)
        })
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

  const priorityData = data?.by_priority || []

  return (
    <PortalLayout title="Officer Dashboard">
      <div className="space-y-5">
        <HeroBanner
          badge={user?.department_name || 'Department Operations'}
          greeting={`Welcome, ${user?.full_name}!`}
          subtitle="Manage department grievances efficiently, verify AI recommendations, monitor SLA risk, and ensure timely citizen resolution."
          rightContent={
            <div className="bg-white/95 border border-blue-200 rounded-2xl px-5 py-3.5 flex items-center gap-3 shadow-xs">
              <TrendingUp className="w-7 h-7 text-[#15803D]" />
              <div>
                <div className="text-[11px] font-bold uppercase tracking-wider text-[#52607A]">Department SLA</div>
                <div className="text-2xl font-extrabold text-[#12345A]">
                  {data ? `${data.service_level_pct}%` : '—'}
                </div>
              </div>
            </div>
          }
        >
          <Link
            to="/officer/review"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#12345A] text-white text-xs font-semibold hover:bg-[#1E4976]"
          >
            <ShieldAlert className="w-4 h-4 text-[#F59E0B]" />
            Open Human Review Queue
          </Link>
          <Link
            to="/officer/incidents"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-white border border-blue-300 text-[#12345A] text-xs font-semibold hover:bg-blue-50"
          >
            <GitMerge className="w-4 h-4 text-[#2563EB]" />
            Duplicate Incidents ({incidents.length})
          </Link>
        </HeroBanner>

        {loading || !data ? (
          <div className="gov-card p-12 flex items-center justify-center text-[#12345A] gap-2">
            <Loader2 className="w-5 h-5 animate-spin" /> Loading operational dashboard...
          </div>
        ) : (
          <>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
              <KpiSparkCard label="Assigned Cases" value={data.total} icon={ClipboardList} tone="blue" />
              <KpiSparkCard label="Pending / Review" value={data.pending} icon={Clock} tone="amber" />
              <KpiSparkCard label="Resolved" value={data.resolved} icon={CheckCircle2} tone="green" />
              <KpiSparkCard label="SLA Risk Alerts" value={data.sla_alerts.length} icon={AlertTriangle} tone="red" />
              <KpiSparkCard label="Duplicate Groups" value={incidents.length} icon={GitMerge} tone="purple" />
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

              <div className="lg:col-span-3 gov-card p-5">
                <h2 className="text-sm font-bold text-[#12345A] mb-3">Department Workload</h2>
                <div className="h-52 flex flex-col">
                  <ResponsiveContainer width="100%" height="70%">
                    <PieChart>
                      <Pie data={data.by_category} dataKey="count" nameKey="name" innerRadius={34} outerRadius={56} paddingAngle={2}>
                        {data.by_category.map((_, i) => (
                          <Cell key={i} fill={COLORS[i % COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip />
                    </PieChart>
                  </ResponsiveContainer>
                  <div className="grid grid-cols-2 gap-1 text-[11px] pt-1">
                    {data.by_category.slice(0, 4).map((c, i) => (
                      <div key={c.name} className="flex items-center gap-1 truncate text-[#52607A]">
                        <span className="w-2 h-2 rounded-full shrink-0" style={{ background: COLORS[i % COLORS.length] }} />
                        <span className="truncate">{c.name}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              <div className="lg:col-span-2 gov-card p-5">
                <h2 className="text-sm font-bold text-[#12345A] mb-3">Priority</h2>
                <div className="h-52">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={priorityData}>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
                      <XAxis dataKey="name" tick={{ fontSize: 10, fill: '#52607A' }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 10, fill: '#52607A' }} width={20} />
                      <Tooltip />
                      <Bar dataKey="count" radius={[5, 5, 0, 0]}>
                        {priorityData.map((entry) => (
                          <Cell key={entry.name} fill={PRIORITY_COLORS[entry.name] || '#2563EB'} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="lg:col-span-3 gov-card p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-bold text-[#12345A] flex items-center gap-1.5">
                    <AlertTriangle className="w-4 h-4 text-[#DC2626]" />
                    SLA Alerts
                  </h2>
                  <Link to="/officer/escalations" className="text-xs font-semibold text-[#2563EB] hover:underline">
                    View All
                  </Link>
                </div>
                <div className="space-y-2 max-h-48 overflow-y-auto">
                  {data.sla_alerts.length === 0 ? (
                    <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-700">
                      All active complaints are within SLA thresholds.
                    </div>
                  ) : (
                    data.sla_alerts.map((a) => (
                      <Link
                        key={a.id}
                        to={`/officer/complaints/${a.id}`}
                        className="block p-2.5 rounded-lg bg-rose-50/70 border border-rose-200 hover:border-rose-400"
                      >
                        <div className="flex items-center justify-between gap-1">
                          <span className="font-mono text-xs font-bold text-[#12345A]">{a.reference_number}</span>
                          <SlaBadge risk={a.risk} />
                        </div>
                        <div className="text-[11px] text-[#52607A] mt-0.5">{a.category_name}</div>
                      </Link>
                    ))
                  )}
                </div>
              </div>
            </div>

            <div className="gov-card overflow-hidden">
              <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
                <h2 className="text-sm font-bold text-[#12345A]">Assigned &amp; Review Queue (Live DB)</h2>
                <Link to="/officer/complaints" className="text-xs font-semibold text-[#2563EB] hover:underline">
                  View Full Queue →
                </Link>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-sm text-left">
                  <thead className="bg-[#12345A] text-white text-xs uppercase">
                    <tr>
                      <th className="px-4 py-2.5">ID</th>
                      <th className="px-4 py-2.5">Citizen</th>
                      <th className="px-4 py-2.5">Category</th>
                      <th className="px-4 py-2.5">Department</th>
                      <th className="px-4 py-2.5">Priority</th>
                      <th className="px-4 py-2.5">Status</th>
                      <th className="px-4 py-2.5">SLA</th>
                      <th className="px-4 py-2.5 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.recent.map((row) => (
                      <tr key={row.id} className="hover:bg-blue-50/40 transition-colors">
                        <td className="px-4 py-3 font-mono font-semibold text-[#12345A] whitespace-nowrap">
                          {row.reference_number}
                        </td>
                        <td className="px-4 py-3 text-xs text-[#172033]">
                          {row.citizen_name}
                          {row.hide_identity && (
                            <span className="ml-1.5 px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 text-[10px] font-semibold">
                              Protected
                            </span>
                          )}
                        </td>
                        <td className="px-4 py-3 text-xs">{row.category_name}</td>
                        <td className="px-4 py-3 text-xs text-[#52607A]">{row.department_name}</td>
                        <td className="px-4 py-3"><PriorityBadge priority={row.priority} /></td>
                        <td className="px-4 py-3"><StatusBadge status={row.status} /></td>
                        <td className="px-4 py-3"><SlaBadge risk={row.sla_risk_level} /></td>
                        <td className="px-4 py-3 text-right">
                          <Link
                            to={`/officer/complaints/${row.id}`}
                            className="inline-flex items-center px-3 py-1 rounded-lg bg-[#2563EB] text-white text-xs font-semibold hover:bg-blue-700"
                          >
                            View
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {hotspots && (
              <div className="grid lg:grid-cols-2 gap-4">
                <div className="gov-card p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h2 className="text-sm font-bold text-[#12345A]">Chronic Recurrence Hotspots (History + Live)</h2>
                    <span className="text-[11px] text-[#52607A]">800 historical + live</span>
                  </div>
                  <div className="space-y-2">
                    {hotspots.chronic_categories.slice(0, 4).map((c) => (
                      <div key={c.category} className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 flex items-center justify-between text-xs">
                        <div>
                          <div className="font-bold text-[#12345A]">{c.category}</div>
                          <div className="text-[11px] text-[#52607A]">Avg historical resolution: {c.avg_resolution_days} days</div>
                        </div>
                        <div className="text-right font-mono">
                          <div className="font-bold text-[#2563EB]">{c.live_count} live</div>
                          <div className="text-[11px] text-[#52607A]">{c.historical_count} past</div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="gov-card p-5 space-y-3">
                  <h2 className="text-sm font-bold text-[#12345A]">District &amp; Department Bottlenecks</h2>
                  <div className="space-y-2">
                    {hotspots.hotspot_districts.slice(0, 4).map((d) => (
                      <div key={d.district} className="p-2.5 rounded-lg bg-amber-50/60 border border-amber-200 flex items-center justify-between text-xs">
                        <span className="font-bold text-[#12345A]">{d.district}</span>
                        <span className="font-mono text-[#52607A]">{d.open_live} open live · {d.historical_count} historical</span>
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
