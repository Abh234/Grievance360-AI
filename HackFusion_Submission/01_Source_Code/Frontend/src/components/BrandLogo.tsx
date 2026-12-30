interface BrandLogoProps {
  variant?: 'light' | 'dark'
  subtitle?: string
  compact?: boolean
}

/**
 * Original Grievance360 AI emblem (civic dome + pillar motif, no official government seals).
 */
export function BrandLogo({ variant = 'light', subtitle = 'Smart Grievance Redressal', compact = false }: BrandLogoProps) {
  const isLight = variant === 'light'
  return (
    <div className="flex items-center gap-2.5 select-none">
      <div
        className={`flex items-center justify-center rounded-xl shrink-0 ${
          isLight ? 'bg-white/10 border border-white/15' : 'bg-[#12345A]'
        } ${compact ? 'w-9 h-9' : 'w-10 h-10'}`}
      >
        <svg viewBox="0 0 36 36" className={compact ? 'w-6 h-6' : 'w-7 h-7'} fill="none" aria-hidden="true">
          <path d="M18 4L19.5 7H16.5L18 4Z" fill="#F59E0B" />
          <path d="M9 14C9 9.5 13 7 18 7C23 7 27 9.5 27 14H9Z" fill="#F59E0B" />
          <rect x="7" y="14.5" width="22" height="2.2" rx="1" fill="#FBBF24" />
          <rect x="9.5" y="18" width="2.6" height="9" rx="0.8" fill={isLight ? '#FFFFFF' : '#F8FAFC'} />
          <rect x="14.5" y="18" width="2.6" height="9" rx="0.8" fill={isLight ? '#FFFFFF' : '#F8FAFC'} />
          <rect x="19.5" y="18" width="2.6" height="9" rx="0.8" fill={isLight ? '#FFFFFF' : '#F8FAFC'} />
          <rect x="24.2" y="18" width="2.6" height="9" rx="0.8" fill={isLight ? '#FFFFFF' : '#F8FAFC'} />
          <rect x="6" y="28" width="24" height="2.6" rx="1" fill="#F59E0B" />
        </svg>
      </div>
      <div className="min-w-0 leading-tight">
        <div className={`font-bold tracking-tight truncate ${compact ? 'text-base' : 'text-lg'} ${isLight ? 'text-white' : 'text-[#12345A]'}`}>
          Grievance360 <span className="text-[#F59E0B]">AI</span>
        </div>
        {subtitle && (
          <div className={`text-[11px] truncate ${isLight ? 'text-blue-100/80' : 'text-[#52607A]'}`}>
            {subtitle}
          </div>
        )}
      </div>
    </div>
  )
}
