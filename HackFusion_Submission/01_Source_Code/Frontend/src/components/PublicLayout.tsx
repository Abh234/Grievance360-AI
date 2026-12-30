import React from 'react'
import { Link, NavLink } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { PhoneCall, Mail, Clock, ShieldCheck, Globe, Megaphone } from 'lucide-react'
import { BrandLogo } from './BrandLogo'
import { useAuth, roleHomePath } from '../context/AuthContext'
import { changePortalLanguage } from '../i18n'

export function PublicLayout({ children }: { children: React.ReactNode }) {
  const { t, i18n } = useTranslation()
  const { user } = useAuth()

  return (
    <div className="min-h-screen flex flex-col bg-[#F5F7FA]">
      <div className="tricolor-bar" />

      {/* Top Civic Utility Bar */}
      <div className="bg-[#0B2240] text-blue-100 text-xs border-b border-white/10">
        <div className="max-w-7xl mx-auto px-4 py-1.5 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-4">
            <span className="inline-flex items-center gap-1.5 text-blue-100/95">
              <PhoneCall className="w-3.5 h-3.5 text-[#F59E0B]" />
              {t('common.helpline')}: <strong className="text-white">1800-123-4567</strong>
            </span>
            <span className="hidden sm:inline-flex items-center gap-1.5 text-blue-200/85">
              <Clock className="w-3.5 h-3.5 text-emerald-400" />
              {t('common.portal24x7')}
            </span>
          </div>
          <div className="flex items-center gap-2">
            <Globe className="w-3.5 h-3.5 text-blue-200/80 hidden sm:inline" />
            {[
              { code: 'en', label: 'English' },
              { code: 'mr', label: 'मराठी' },
              { code: 'hi', label: 'हिंदी' },
            ].map((l) => (
              <button
                key={l.code}
                type="button"
                onClick={() => changePortalLanguage(l.code)}
                className={`px-2.5 py-0.5 rounded text-[11px] font-semibold cursor-pointer transition-colors ${
                  i18n.language === l.code
                    ? 'bg-[#F59E0B] text-[#0B2240]'
                    : 'text-blue-100 hover:bg-white/10'
                }`}
              >
                {l.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Main Brand Header */}
      <header className="bg-white border-b border-slate-200 shadow-xs sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 h-[74px] flex items-center justify-between gap-4">
          <Link to="/" className="shrink-0">
            <BrandLogo variant="dark" subtitle={t('common.portalSubtitle')} />
          </Link>

          <div className="hidden lg:flex items-center gap-2.5 px-4 py-1.5 rounded-full bg-blue-50/80 border border-blue-200 text-xs font-semibold text-[#12345A]">
            <ShieldCheck className="w-4 h-4 text-[#2563EB]" />
            <span>20 Departments · 30 Categories · Real-Time SLA Tracking</span>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            {user ? (
              <Link
                to={roleHomePath(user.role)}
                className="px-4 py-2 rounded-lg bg-[#12345A] text-white text-sm font-semibold hover:bg-[#1E4976] transition-colors shadow-xs"
              >
                {t('nav.dashboard')}
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="px-4 py-2 rounded-lg border border-[#12345A] text-[#12345A] text-sm font-semibold hover:bg-[#12345A]/5 transition-colors"
                >
                  {t('nav.login')}
                </Link>
                <Link
                  to="/register"
                  className="px-4 py-2 rounded-lg bg-[#F59E0B] text-[#0B2240] text-sm font-bold hover:bg-amber-400 transition-colors shadow-xs"
                >
                  {t('nav.register')}
                </Link>
              </>
            )}
          </div>
        </div>

        {/* Dedicated Navy Navigation Strip */}
        <div className="bg-[#12345A] text-white">
          <nav className="max-w-7xl mx-auto px-4 flex items-center justify-between gap-4">
            <div className="flex items-center gap-1 overflow-x-auto">
              {[
                { to: '/', label: t('nav.home') },
                { to: '/services', label: t('nav.services') },
                { to: '/track', label: t('nav.track') },
                { to: '/about', label: t('nav.about') },
                { to: '/contact', label: t('nav.contact') },
              ].map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === '/'}
                  className={({ isActive }) =>
                    `px-4 py-2.5 text-sm font-medium whitespace-nowrap border-b-2 transition-colors ${
                      isActive
                        ? 'border-[#F59E0B] bg-white/10 text-white font-semibold'
                        : 'border-transparent text-blue-100 hover:bg-white/10 hover:text-white'
                    }`
                  }
                >
                  {item.label}
                </NavLink>
              ))}
            </div>
            <Link
              to="/login?portal=staff"
              className="hidden md:inline-flex items-center gap-1.5 text-xs font-semibold text-amber-300 hover:text-amber-200 whitespace-nowrap py-2"
            >
              {t('common.staffSignIn')}
            </Link>
          </nav>
        </div>
      </header>

      {/* Citizen Service Notice Strip */}
      <div className="bg-amber-50 border-b border-amber-200/80 text-xs text-amber-950">
        <div className="max-w-7xl mx-auto px-4 py-2 flex items-center gap-2.5">
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-[#F59E0B] text-[#0B2240] font-bold text-[10px] uppercase shrink-0">
            <Megaphone className="w-3 h-3" /> {t('common.noticeLabel')}
          </span>
          <span className="truncate">
            {t('common.noticeText')}
          </span>
        </div>
      </div>

      <main className="flex-1">{children}</main>

      {/* Civic Footer */}
      <footer className="bg-[#0B2240] text-blue-100 mt-14">
        <div className="tricolor-bar" />
        <div className="max-w-7xl mx-auto px-4 py-10 grid grid-cols-1 md:grid-cols-4 gap-8">
          <div className="md:col-span-2">
            <BrandLogo variant="light" subtitle="From Complaint Submission to Intelligent Resolution." />
            <p className="text-xs text-blue-200/80 mt-3 max-w-md leading-relaxed">
              A unified multilingual grievance redressal platform enabling citizens to lodge complaints in English, Marathi, and Hindi, track progress transparently, and collaborate with department officers within defined Service Level Agreements (SLAs).
            </p>
          </div>
          <div>
            <h4 className="text-white text-sm font-bold mb-3 border-b border-white/10 pb-1.5">{t('common.footerCitizenServices')}</h4>
            <ul className="space-y-2 text-xs">
              <li><Link to="/services" className="hover:text-amber-300 transition-colors">{t('nav.services')}</Link></li>
              <li><Link to="/track" className="hover:text-amber-300 transition-colors">{t('nav.track')}</Link></li>
              <li><Link to="/login" className="hover:text-amber-300 transition-colors">{t('nav.login')}</Link></li>
              <li><Link to="/register" className="hover:text-amber-300 transition-colors">{t('nav.register')}</Link></li>
            </ul>
          </div>
          <div>
            <h4 className="text-white text-sm font-bold mb-3 border-b border-white/10 pb-1.5">{t('common.footerHelpdesk')}</h4>
            <ul className="space-y-2 text-xs text-blue-200/90">
              <li className="flex items-center gap-2"><PhoneCall className="w-3.5 h-3.5 text-[#F59E0B]" /> 1800-123-4567</li>
              <li className="flex items-center gap-2"><Mail className="w-3.5 h-3.5 text-[#F59E0B]" /> support@grievance360.in</li>
              <li className="flex items-center gap-2"><Clock className="w-3.5 h-3.5 text-[#F59E0B]" /> {t('common.portal24x7')}</li>
            </ul>
          </div>
        </div>
        <div className="border-t border-white/10 py-3.5 px-4 text-center text-[11px] text-blue-200/70">
          {t('common.footerCopyright')}
        </div>
      </footer>
    </div>
  )
}
