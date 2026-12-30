import React, { useEffect, useState } from 'react'
import { Link, NavLink, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import {
  Bell,
  Bot,
  Building2,
  ClipboardList,
  FileCheck2,
  FilePlus2,
  FolderKanban,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareHeart,
  Scale,
  Search,
  Settings,
  ShieldAlert,
  ShieldCheck,
  Timer,
  UserCircle,
  Users,
  BarChart3,
  FileText,
  X,
  GitMerge,
} from 'lucide-react'
import { BrandLogo } from './BrandLogo'
import { useAuth } from '../context/AuthContext'
import { api } from '../lib/api'
import type { NotificationItem, UserRole } from '../types'
import { changePortalLanguage } from '../i18n'

interface NavItem {
  to: string
  labelKey: string
  icon: React.ComponentType<{ className?: string }>
  badge?: number
}

function getNavItems(role: UserRole, unreadCount: number): NavItem[] {
  if (role === 'CITIZEN') {
    return [
      { to: '/citizen/dashboard', labelKey: 'nav.dashboard', icon: LayoutDashboard },
      { to: '/citizen/submit', labelKey: 'nav.submit', icon: FilePlus2 },
      { to: '/citizen/chat', labelKey: 'nav.chat', icon: Bot },
      { to: '/whatsapp', labelKey: 'WhatsApp Bot', icon: FileCheck2 },
      { to: '/citizen/complaints', labelKey: 'nav.myComplaints', icon: ClipboardList },
      { to: '/extensions', labelKey: 'Integrity Lab (01–07)', icon: ShieldCheck },
      { to: '/citizen/notifications', labelKey: 'nav.notifications', icon: Bell, badge: unreadCount },
      { to: '/citizen/feedback', labelKey: 'nav.feedback', icon: MessageSquareHeart },
      { to: '/citizen/profile', labelKey: 'nav.profile', icon: UserCircle },
    ]
  }
  if (role === 'OFFICER') {
    return [
      { to: '/officer/dashboard', labelKey: 'nav.dashboard', icon: LayoutDashboard },
      { to: '/officer/complaints', labelKey: 'Assigned Complaints', icon: ClipboardList },
      { to: '/officer/review', labelKey: 'nav.reviewQueue', icon: ShieldAlert },
      { to: '/officer/incidents', labelKey: 'nav.incidents', icon: GitMerge },
      { to: '/officer/escalations', labelKey: 'nav.escalations', icon: Timer },
      { to: '/extensions', labelKey: 'Extensions Lab (01–07)', icon: ShieldCheck },
      { to: '/whatsapp', labelKey: 'WhatsApp Bot', icon: FileCheck2 },
      { to: '/officer/reports', labelKey: 'nav.reports', icon: BarChart3 },
      { to: '/officer/profile', labelKey: 'nav.profile', icon: UserCircle },
    ]
  }
  return [
    { to: '/admin/dashboard', labelKey: 'nav.dashboard', icon: LayoutDashboard },
    { to: '/admin/users', labelKey: 'nav.users', icon: Users },
    { to: '/admin/departments', labelKey: 'nav.departments', icon: Building2 },
    { to: '/admin/categories', labelKey: 'nav.categories', icon: FolderKanban },
    { to: '/admin/policies', labelKey: 'nav.policies', icon: Scale },
    { to: '/admin/slas', labelKey: 'nav.slas', icon: Timer },
    { to: '/admin/agents', labelKey: 'nav.agents', icon: Bot },
    { to: '/extensions', labelKey: 'Extensions Lab (01–07)', icon: ShieldCheck },
    { to: '/whatsapp', labelKey: 'WhatsApp Bot', icon: FileCheck2 },
    { to: '/admin/analytics', labelKey: 'nav.reports', icon: BarChart3 },
    { to: '/admin/audit', labelKey: 'nav.audit', icon: FileText },
    { to: '/admin/settings', labelKey: 'nav.settings', icon: Settings },
  ]
}

export function PortalLayout({
  children,
  title,
}: {
  children: React.ReactNode
  title?: string
}) {
  const { user, logout } = useAuth()
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [unreadCount, setUnreadCount] = useState(0)

  useEffect(() => {
    let active = true
    api
      .get<NotificationItem[]>('/notifications')
      .then((res) => {
        if (active) setUnreadCount(res.data.filter((n) => !n.is_read).length)
      })
      .catch(() => {})
    return () => {
      active = false
    }
  }, [title])

  if (!user) return null

  const portalLabel =
    user.role === 'ADMIN'
      ? t('common.adminPortal')
      : user.role === 'OFFICER'
        ? t('common.officerPortal')
        : t('common.citizenPortal')
  const navItems = getNavItems(user.role, unreadCount)
  const initials = user.full_name
    .split(' ')
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase()

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault()
    const q = searchQuery.trim()
    if (!q) return
    if (user.role === 'CITIZEN') {
      navigate(`/citizen/track/${encodeURIComponent(q.toUpperCase())}`)
    } else if (user.role === 'OFFICER') {
      navigate(`/officer/complaints?search=${encodeURIComponent(q)}`)
    } else {
      navigate(`/admin/audit`)
    }
  }

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  const sidebarContent = (
    <div className="flex flex-col h-full bg-[#12345A] text-white w-64 shrink-0">
      <div className="px-5 py-5 border-b border-white/10">
        <Link to="/" className="block">
          <BrandLogo variant="light" subtitle={portalLabel} />
        </Link>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
        {navItems.map((item) => {
          const Icon = item.icon
          const label = item.labelKey.startsWith('nav.') ? t(item.labelKey) : item.labelKey
          return (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `flex items-center justify-between gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-[#2563EB] text-white shadow-sm'
                    : 'text-blue-100/85 hover:bg-white/10 hover:text-white'
                }`
              }
            >
              <span className="flex items-center gap-3 min-w-0">
                <Icon className="w-4 h-4 shrink-0" />
                <span className="truncate">{label}</span>
              </span>
              {item.badge && item.badge > 0 ? (
                <span className="px-1.5 py-0.5 text-[11px] font-bold rounded-full bg-rose-500 text-white leading-none">
                  {item.badge}
                </span>
              ) : null}
            </NavLink>
          )
        })}
      </nav>

      {/* Civic Charter Sidebar Card */}
      <div className="mx-3 mb-3 rounded-xl bg-white/8 border border-white/10 p-3.5">
        <div className="flex items-center gap-2 text-xs font-semibold text-amber-300 mb-1">
          <ShieldCheck className="w-4 h-4" />
          {t('common.charterTitle')}
        </div>
        <p className="text-[11px] text-blue-100/80 leading-relaxed">
          {t('common.charterDesc')}
        </p>
        <div className="tricolor-bar rounded-full mt-2.5" />
      </div>

      {/* User & Logout */}
      <div className="p-3 border-t border-white/10 bg-[#0B2240]/60">
        <div className="flex items-center gap-3 px-2 py-1.5 mb-2">
          <div className="w-9 h-9 rounded-full bg-[#2563EB] flex items-center justify-center text-xs font-bold shrink-0">
            {initials}
          </div>
          <div className="min-w-0 flex-1">
            <div className="text-sm font-semibold truncate">{user.full_name}</div>
            <div className="text-[11px] text-blue-200/80 truncate capitalize">
              {user.role.toLowerCase()}
              {user.department_name ? ` · ${user.department_name}` : ''}
            </div>
          </div>
        </div>
        <button
          type="button"
          onClick={handleLogout}
          className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg text-xs font-semibold text-blue-100 bg-white/10 hover:bg-white/20 transition-colors cursor-pointer"
        >
          <LogOut className="w-3.5 h-3.5" />
          {t('nav.logout')}
        </button>
      </div>
    </div>
  )

  return (
    <div className="min-h-screen flex bg-[#F5F7FA]">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:sticky lg:top-0 lg:h-screen">{sidebarContent}</aside>

      {/* Mobile Drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-slate-900/50" onClick={() => setSidebarOpen(false)} />
          <div className="relative z-10 flex h-full">
            {sidebarContent}
            <button
              type="button"
              onClick={() => setSidebarOpen(false)}
              className="m-2 h-9 w-9 rounded-full bg-white text-[#12345A] flex items-center justify-center shadow"
              aria-label="Close navigation"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>
      )}

      {/* Main content column */}
      <div className="flex-1 flex flex-col min-w-0">
        <div className="tricolor-bar" />
        {/* Top bar */}
        <header className="sticky top-0 z-30 bg-white border-b border-slate-200 px-4 lg:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0 flex-1 max-w-xl">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden p-2 rounded-lg text-[#12345A] hover:bg-slate-100"
              aria-label="Open menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <form onSubmit={handleSearch} className="relative flex-1 max-w-md">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder={t('common.searchPlaceholder')}
                className="w-full pl-9 pr-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30 focus:border-[#2563EB]"
              />
            </form>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            {/* Language Switcher */}
            <div className="hidden sm:inline-flex items-center rounded-lg border border-slate-200 overflow-hidden bg-white">
              {[
                { code: 'en', label: 'English' },
                { code: 'mr', label: 'मराठी' },
                { code: 'hi', label: 'हिंदी' },
              ].map((l) => (
                <button
                  key={l.code}
                  type="button"
                  onClick={() => changePortalLanguage(l.code)}
                  className={`px-2.5 py-1.5 text-xs font-medium cursor-pointer transition-colors ${
                    i18n.language === l.code
                      ? 'bg-[#12345A] text-white'
                      : 'text-[#52607A] hover:bg-slate-100'
                  }`}
                >
                  {l.label}
                </button>
              ))}
            </div>

            {user.role === 'CITIZEN' && (
              <Link
                to="/citizen/notifications"
                className="relative p-2 rounded-lg text-[#52607A] hover:bg-slate-100"
                title="Notifications"
              >
                <Bell className="w-5 h-5" />
                {unreadCount > 0 && (
                  <span className="absolute top-1 right-1 w-4 h-4 rounded-full bg-rose-500 text-white text-[10px] font-bold flex items-center justify-center">
                    {unreadCount}
                  </span>
                )}
              </Link>
            )}

            <div className="hidden md:flex items-center gap-2 pl-2 border-l border-slate-200">
              <div className="w-8 h-8 rounded-full bg-[#12345A] text-white text-xs font-bold flex items-center justify-center">
                {initials}
              </div>
              <div className="text-xs leading-tight">
                <div className="font-semibold text-[#172033]">{user.full_name}</div>
                <div className="text-[#52607A] flex items-center gap-1">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
                  {t('common.online')}
                </div>
              </div>
            </div>
          </div>
        </header>

        {/* Main Workspace */}
        <main className="flex-1 p-4 lg:p-6 max-w-[1440px] w-full mx-auto">
          {children}
        </main>

        <footer className="border-t border-slate-200 bg-white px-6 py-3 text-xs text-[#52607A] flex flex-wrap items-center justify-between gap-2">
          <span>
            <strong className="text-[#12345A]">Grievance360 AI</strong> · {t('common.portalSubtitle')}
          </span>
          <span className="flex items-center gap-1.5 text-emerald-700 font-medium">
            <FileCheck2 className="w-3.5 h-3.5" />
            {t('common.rbacActive')}
          </span>
        </footer>
      </div>
    </div>
  )
}
