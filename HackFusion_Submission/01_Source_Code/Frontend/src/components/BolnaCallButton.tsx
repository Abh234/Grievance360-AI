import { useState } from 'react'
import { CheckCircle2, Loader2, PhoneCall } from 'lucide-react'
import { api, extractApiError } from '../lib/api'

interface BolnaCallButtonProps {
  phone?: string
  label?: string
  className?: string
}

export function BolnaCallButton({
  phone = '+919511841275',
  label = 'Call Me (AI Agent)',
  className = 'inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-emerald-500 text-white font-bold text-sm hover:bg-emerald-600 transition-colors shadow-md cursor-pointer disabled:opacity-60',
}: BolnaCallButtonProps) {
  const [calling, setCalling] = useState(false)
  const [status, setStatus] = useState<{ kind: 'ok' | 'err'; text: string } | null>(null)

  const triggerCall = async () => {
    setCalling(true)
    setStatus(null)
    try {
      const res = await api.post('/voice/bolna-call', { phone })
      setStatus({ kind: 'ok', text: res.data.message || `Calling ${phone}… Pick up!` })
    } catch (err) {
      setStatus({ kind: 'err', text: extractApiError(err, 'Could not trigger AI call.') })
    } finally {
      setCalling(false)
    }
  }

  return (
    <div className="inline-flex flex-col items-start gap-1.5">
      <button type="button" onClick={triggerCall} disabled={calling} className={className}>
        {calling ? <Loader2 className="w-4 h-4 animate-spin" /> : status?.kind === 'ok' ? <CheckCircle2 className="w-4 h-4" /> : <PhoneCall className="w-4 h-4" />}
        {calling ? 'Calling your phone…' : label}
      </button>
      {status && (
        <span
          className={`text-[11px] font-semibold px-2.5 py-1 rounded-lg max-w-xs ${
            status.kind === 'ok'
              ? 'bg-emerald-100 text-emerald-900 border border-emerald-300'
              : 'bg-rose-100 text-rose-800 border border-rose-300'
          }`}
        >
          {status.text}
        </span>
      )}
    </div>
  )
}
