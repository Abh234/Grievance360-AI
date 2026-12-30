import React, { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowRight,
  Bot,
  CheckCircle2,
  Clock,
  FilePlus2,
  FileText,
  Loader2,
  MessageSquareHeart,
  Mic,
  Search,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { PortalLayout } from '../../components/PortalLayout'
import { AiAssistantPromoCard, HeroBanner, KpiSparkCard, StatusStepperCard } from '../../components/DashboardWidgets'
import { BolnaCallButton } from '../../components/BolnaCallButton'
import { StatusBadge } from '../../components/StatusBadge'
import { useAuth } from '../../context/AuthContext'
import { api, formatDate } from '../../lib/api'
import type { AnalyticsOverview, NotificationItem } from '../../types'

const DONUT_COLORS = ['#2563EB', '#F59E0B', '#15803D', '#7C3AED']

export function CitizenDashboard() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const [data, setData] = useState<AnalyticsOverview | null>(null)
  const [notifications, setNotifications] = useState<NotificationItem[]>([])
  const [waBizNum, setWaBizNum] = useState('')
  const [loading, setLoading] = useState(true)
  const [trackRef, setTrackRef] = useState('')

  useEffect(() => {
    const fetchLive = () =>
      Promise.all([
        api.get<AnalyticsOverview>('/analytics/overview'),
        api.get<NotificationItem[]>('/notifications'),
        api.get<{ business_number?: string }>('/whatsapp/status').catch(() => ({ data: { business_number: '' } })),
      ])
        .then(([ov, nf, wa]) => {
          setData(ov.data)
          setNotifications(nf.data.slice(0, 4))
          setWaBizNum(wa.data?.business_number || '')
        })
        .finally(() => setLoading(false))
    fetchLive()
    const timer = window.setInterval(fetchLive, 10000)
    return () => window.clearInterval(timer)
  }, [])

  const donutData = data
    ? [
        { name: 'Resolved', value: data.resolved },
        { name: 'Pending', value: data.pending },
        { name: 'In Progress', value: data.in_progress },
      ].filter((d) => d.value > 0)
    : []

  const handleTrack = (e: React.FormEvent) => {
    e.preventDefault()
    if (trackRef.trim()) {
      navigate(`/citizen/track/${encodeURIComponent(trackRef.trim().toUpperCase())}`)
    }
  }

  return (
    <PortalLayout title="Citizen Dashboard">
      <div className="space-y-5">
        <HeroBanner
          badge="Citizen Grievance Portal"
          greeting={`Welcome, ${user?.full_name}!`}
          subtitle="Your Voice. Our Responsibility. Submit grievances in Marathi, Hindi, or English and track live progress from the database."
          rightContent={
            <div className="flex items-center gap-3">
              <BolnaCallButton
                phone="+919511841275"
                label="Get AI Call Now (9511841275)"
                className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-emerald-600 text-white text-xs font-bold hover:bg-emerald-700 transition-colors shadow-sm cursor-pointer disabled:opacity-60"
              />
              <div className="hidden md:block bg-white/85 backdrop-blur border border-blue-200 rounded-2xl px-5 py-3.5 text-center shadow-xs">
                <div className="text-[11px] font-bold uppercase tracking-wider text-[#52607A]">Resolution Rate</div>
              <div className="text-2xl font-extrabold text-[#12345A]">{data ? `${data.service_level_pct}%` : '—'}</div>
              <div className="tricolor-bar rounded-full mt-2" />
            </div>
            </div>
          }
        >
          <Link
            to="/citizen/submit"
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#12345A] text-white text-sm font-semibold hover:bg-[#1E4976] transition-colors shadow-xs"
          >
            <FilePlus2 className="w-4 h-4 text-[#F59E0B]" />
            Submit a Grievance
            <ArrowRight className="w-4 h-4" />
          </Link>
          <Link
            to="/citizen/chat"
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-white border border-blue-300 text-[#12345A] text-sm font-semibold hover:bg-blue-50 transition-colors"
          >
            <Bot className="w-4 h-4 text-[#2563EB]" />
            File with AI Assistant
          </Link>
        </HeroBanner>

        {loading || !data ? (
          <div className="gov-card p-12 flex items-center justify-center text-[#12345A] gap-2">
            <Loader2 className="w-5 h-5 animate-spin" /> Loading your dashboard...
          </div>
        ) : (
          <>
            <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
              <KpiSparkCard label="Total Complaints" value={data.total} sublabel="Live DB" icon={FileText} tone="blue" />
              <KpiSparkCard label="Pending / Review" value={data.pending} icon={Clock} tone="amber" />
              <KpiSparkCard label="Resolved" value={data.resolved} icon={CheckCircle2} tone="green" />
              <KpiSparkCard label="SLA Risk Alerts" value={data.sla_alerts.length} icon={AlertTriangle} tone="red" />
            </div>

            <StatusStepperCard latest={data.recent[0]} />

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
              <div className="lg:col-span-4 gov-card p-5">
                <h2 className="text-sm font-bold text-[#12345A] mb-3">Complaint Status Overview</h2>
                {donutData.length === 0 ? (
                  <div className="h-48 flex items-center justify-center text-xs text-[#52607A]">No complaints yet.</div>
                ) : (
                  <div className="h-48 flex items-center">
                    <ResponsiveContainer width="58%" height="100%">
                      <PieChart>
                        <Pie data={donutData} dataKey="value" nameKey="name" innerRadius={44} outerRadius={70} paddingAngle={3}>
                          {donutData.map((_, i) => (
                            <Cell key={i} fill={DONUT_COLORS[i % DONUT_COLORS.length]} />
                          ))}
                        </Pie>
                        <Tooltip />
                      </PieChart>
                    </ResponsiveContainer>
                    <div className="w-[42%] space-y-2 text-xs">
                      {donutData.map((d, i) => (
                        <div key={d.name} className="flex items-center justify-between gap-1">
                          <span className="flex items-center gap-1.5 text-[#52607A]">
                            <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ background: DONUT_COLORS[i % DONUT_COLORS.length] }} />
                            {d.name}
                          </span>
                          <span className="font-bold text-[#12345A]">
                            {data.total ? Math.round((d.value / data.total) * 100) : 0}%
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              <div className="lg:col-span-4 gov-card p-5">
                <h2 className="text-sm font-bold text-[#12345A] mb-3">Category Distribution</h2>
                {data.by_category.length === 0 ? (
                  <div className="h-48 flex items-center justify-center text-xs text-[#52607A]">No data available.</div>
                ) : (
                  <div className="h-48">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={data.by_category}>
                        <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
                        <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#52607A' }} />
                        <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#52607A' }} width={26} />
                        <Tooltip />
                        <Bar dataKey="count" fill="#2563EB" radius={[6, 6, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </div>

              <div className="lg:col-span-4">
                <AiAssistantPromoCard role="CITIZEN" />
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
              <div className="lg:col-span-8 gov-card overflow-hidden">
                <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
                  <h2 className="text-sm font-bold text-[#12345A]">My Recent Complaints</h2>
                  <Link to="/citizen/complaints" className="text-xs font-semibold text-[#2563EB] hover:underline">
                    View All →
                  </Link>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm text-left">
                    <thead className="bg-slate-50 text-xs text-[#52607A] uppercase">
                      <tr>
                        <th className="px-4 py-2.5">Reference ID</th>
                        <th className="px-4 py-2.5">Category</th>
                        <th className="px-4 py-2.5">Department</th>
                        <th className="px-4 py-2.5">Date</th>
                        <th className="px-4 py-2.5">Status</th>
                        <th className="px-4 py-2.5 text-right">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {data.recent.length === 0 ? (
                        <tr>
                          <td colSpan={6} className="px-4 py-8 text-center text-xs text-[#52607A]">
                            No complaints submitted yet. Click &ldquo;Submit a Grievance&rdquo; to file your first complaint.
                          </td>
                        </tr>
                      ) : (
                        data.recent.map((row) => (
                          <tr key={row.id} className="hover:bg-blue-50/40 transition-colors">
                            <td className="px-4 py-3 font-mono font-semibold text-[#12345A] whitespace-nowrap">
                              {row.reference_number}
                            </td>
                            <td className="px-4 py-3 text-xs font-medium text-[#172033]">{row.category_name || 'Pending'}</td>
                            <td className="px-4 py-3 text-xs text-[#52607A]">{row.department_name || 'Pending'}</td>
                            <td className="px-4 py-3 text-xs text-[#52607A] whitespace-nowrap">
                              {formatDate(row.created_at)}
                            </td>
                            <td className="px-4 py-3">
                              <StatusBadge status={row.status} />
                            </td>
                            <td className="px-4 py-3 text-right">
                              <Link
                                to={`/citizen/track/${row.reference_number}`}
                                className="inline-flex items-center px-3 py-1 rounded-lg bg-[#2563EB] text-white text-xs font-semibold hover:bg-blue-700"
                              >
                                View
                              </Link>
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="lg:col-span-4 space-y-4">
                <div className="gov-card p-4 space-y-2.5">
                  <div className="flex items-center gap-2 text-sm font-bold text-[#12345A]">
                    <Search className="w-4 h-4 text-[#2563EB]" /> Track Your Grievance
                  </div>
                  <form onSubmit={handleTrack} className="flex gap-2">
                    <input
                      type="text"
                      value={trackRef}
                      onChange={(e) => setTrackRef(e.target.value)}
                      placeholder="GRV-2026-001001"
                      className="flex-1 min-w-0 px-3 py-2 rounded-lg border border-slate-300 text-xs font-mono"
                    />
                    <button
                      type="submit"
                      className="px-3.5 py-2 rounded-lg bg-[#12345A] text-white text-xs font-semibold hover:bg-[#1E4976] cursor-pointer"
                    >
                      Track
                    </button>
                  </form>
                </div>

                <div className="gov-card p-4">
                  <h2 className="text-sm font-bold text-[#12345A] mb-3">Quick Actions</h2>
                  <div className="grid grid-cols-2 gap-2.5">
                    <Link to="/citizen/chat" className="p-3 rounded-xl bg-blue-50 border border-blue-100 hover:border-blue-300 text-center transition-colors">
                      <Mic className="w-5 h-5 text-[#2563EB] mx-auto mb-1" />
                      <div className="text-xs font-semibold text-[#12345A]">Voice / AI Chat</div>
                    </Link>
                    <Link to="/citizen/submit" className="p-3 rounded-xl bg-purple-50 border border-purple-100 hover:border-purple-300 text-center transition-colors">
                      <FilePlus2 className="w-5 h-5 text-purple-600 mx-auto mb-1" />
                      <div className="text-xs font-semibold text-[#12345A]">Fill Form</div>
                    </Link>
                    <Link to="/citizen/complaints" className="p-3 rounded-xl bg-emerald-50 border border-emerald-100 hover:border-emerald-300 text-center transition-colors">
                      <Search className="w-5 h-5 text-emerald-600 mx-auto mb-1" />
                      <div className="text-xs font-semibold text-[#12345A]">Track Case</div>
                    </Link>
                    <Link to="/citizen/feedback" className="p-3 rounded-xl bg-amber-50 border border-amber-100 hover:border-amber-300 text-center transition-colors">
                      <MessageSquareHeart className="w-5 h-5 text-amber-600 mx-auto mb-1" />
                      <div className="text-xs font-semibold text-[#12345A]">Give Feedback</div>
                    </Link>
                  </div>
                </div>

                <div className="gov-card p-4 space-y-2.5 bg-emerald-50/60 border border-emerald-200">
                  <div className="text-sm font-bold text-[#12345A]">WhatsApp Grievance Helpdesk</div>
                  <p className="text-xs text-[#52607A]">
                    File or track complaints in Marathi, Hindi, or English directly on WhatsApp.
                  </p>
                  <div className="flex flex-wrap gap-2">
                    <Link to="/whatsapp" className="px-3 py-1.5 rounded-lg bg-[#075E54] text-white text-xs font-semibold hover:bg-[#064e46]">
                      Open WhatsApp Bot
                    </Link>
                    {waBizNum && (
                      <a
                        href={`https://wa.me/${waBizNum.replace(/\D/g, '')}?text=MENU`}
                        target="_blank"
                        rel="noreferrer"
                        className="px-3 py-1.5 rounded-lg border border-emerald-600 text-emerald-800 text-xs font-semibold hover:bg-emerald-100"
                      >
                        Chat on WhatsApp →
                      </a>
                    )}
                  </div>
                </div>

                <div className="gov-card p-4">
                  <div className="flex items-center justify-between mb-2">
                    <h2 className="text-sm font-bold text-[#12345A]">Latest Notifications</h2>
                    <Link to="/citizen/notifications" className="text-xs text-[#2563EB] font-semibold hover:underline">
                      View All
                    </Link>
                  </div>
                  <div className="space-y-2">
                    {notifications.length === 0 ? (
                      <p className="text-xs text-[#52607A]">No notifications yet.</p>
                    ) : (
                      notifications.map((n) => (
                        <div key={n.id} className="p-2.5 rounded-lg bg-slate-50 border border-slate-100">
                          <div className="text-xs font-semibold text-[#12345A]">{n.title}</div>
                          <div className="text-[11px] text-[#52607A] line-clamp-2 mt-0.5">{n.body}</div>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </div>
            </div>
          </>
        )}
      </div>
    </PortalLayout>
  )
}
