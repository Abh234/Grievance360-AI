import React, { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Bot, Building2, CheckCircle2, Download, FileAudio, Loader2, Mic, MicOff, Send, ShieldAlert, Sparkles, User } from 'lucide-react'
import { PortalLayout } from '../../components/PortalLayout'
import { api, downloadGrievanceReceipt, extractApiError } from '../../lib/api'
import type { DraftResponse, Grievance } from '../../types'

interface ChatApiResponse {
  mode: 'chat' | 'draft'
  reply: string
  model_used: string
  matched_departments: { code: string; name: string; contact_email: string }[]
  matched_categories: { code: string; subcategory: string; sla_hours: number; is_sensitive: boolean }[]
  draft: DraftResponse | null
}

interface Message {
  id: string
  role: 'assistant' | 'user'
  text: string
  modelUsed?: string
  departments?: { code: string; name: string; contact_email: string }[]
  categories?: { code: string; subcategory: string; sla_hours: number; is_sensitive: boolean }[]
  draft?: DraftResponse
  submitted?: Grievance
}

const QUICK_PROMPTS = [
  'Check my complaint status',
  'Education Department SLA & info',
  'Water pipeline leaking near school in Ward 12 for 3 days',
  'Garbage not collected near Market Road Ward 4',
]

export function CitizenChatPage() {
  const [params] = useSearchParams()
  const [messages, setMessages] = useState<Message[]>([
    {
      id: 'welcome',
      role: 'assistant',
      text: 'Namaste! I am the Grievance360 AI Assistant. Ask me about any of our 20 departments, SLA timelines, or your complaint status—or describe an issue in English, Marathi (मराठी), or Hindi (हिंदी) to prepare a verified grievance draft.',
    },
  ])
  const [input, setInput] = useState(params.get('q') || '')
  const [language, setLanguage] = useState('en')
  const [district, setDistrict] = useState('Nanded')
  const [ward, setWard] = useState('Ward 12')
  const [loading, setLoading] = useState(false)
  const [listening, setListening] = useState(false)
  const [pendingDraftText, setPendingDraftText] = useState('')
  const [pendingDraft, setPendingDraft] = useState<DraftResponse | null>(null)
  const [confirmChecked, setConfirmChecked] = useState(false)

  const handleVoice = () => {
    const SpeechRec = (window as unknown as { SpeechRecognition?: new () => unknown; webkitSpeechRecognition?: new () => unknown }).SpeechRecognition ||
      (window as unknown as { webkitSpeechRecognition?: new () => unknown }).webkitSpeechRecognition
    if (!SpeechRec) {
      setMessages((m) => [
        ...m,
        { id: String(Date.now()), role: 'assistant', text: 'Voice recognition is not supported in this browser. Please type your message below.' },
      ])
      return
    }
    const recognition = new SpeechRec() as {
      lang: string
      onresult: (e: { results: { 0: { 0: { transcript: string } } } }) => void
      onerror: () => void
      onend: () => void
      start: () => void
    }
    recognition.lang = language === 'mr' ? 'mr-IN' : language === 'hi' ? 'hi-IN' : 'en-IN'
    setListening(true)
    recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript
      setInput((prev) => (prev ? `${prev} ${transcript}` : transcript))
    }
    recognition.onerror = () => setListening(false)
    recognition.onend = () => setListening(false)
    recognition.start()
  }

  const handleAudioUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setLoading(true)
    const fd = new FormData()
    fd.append('file', file)
    try {
      const res = await api.post<{ transcript: string; status: string; detail?: string }>(`/ai/transcribe?language=${encodeURIComponent(language)}`, fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      if (res.data.transcript) {
        setInput((prev) => (prev ? `${prev} ${res.data.transcript}` : res.data.transcript))
      } else {
        setMessages((m) => [
          ...m,
          { id: String(Date.now()), role: 'assistant', text: res.data.detail || 'Could not transcribe audio file. Please type your complaint.' },
        ])
      }
    } catch (err) {
      setMessages((m) => [...m, { id: String(Date.now()), role: 'assistant', text: extractApiError(err, 'Audio transcription failed.') }])
    } finally {
      setLoading(false)
      e.target.value = ''
    }
  }

  const sendMessage = async (rawText: string) => {
    const text = rawText.trim()
    if (!text) return
    setInput('')
    setMessages((m) => [...m, { id: `u-${Date.now()}`, role: 'user', text }])
    setLoading(true)
    try {
      const res = await api.post<ChatApiResponse>('/ai/chat', {
        message: text,
        language,
        district,
        village_ward: ward,
      })
      const data = res.data
      if (data.mode === 'draft' && data.draft) {
        setPendingDraftText(text)
        setPendingDraft(data.draft)
        setConfirmChecked(false)
      }
      setMessages((m) => [
        ...m,
        {
          id: `a-${Date.now()}`,
          role: 'assistant',
          text: data.reply,
          modelUsed: data.model_used,
          departments: data.matched_departments,
          categories: data.matched_categories,
          draft: data.draft || undefined,
        },
      ])
    } catch (err) {
      setMessages((m) => [
        ...m,
        { id: `e-${Date.now()}`, role: 'assistant', text: extractApiError(err, 'Could not process message.') },
      ])
    } finally {
      setLoading(false)
    }
  }

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault()
    await sendMessage(input)
  }

  const handleConfirm = async () => {
    if (!pendingDraft || !confirmChecked) return
    setLoading(true)
    try {
      const res = await api.post<Grievance>('/grievances', {
        text: pendingDraftText,
        language: pendingDraft.detected_language,
        district,
        village_ward: ward,
        category_id: pendingDraft.category_id,
        confirmed: true,
        priority: pendingDraft.is_sensitive ? 'High' : 'Medium',
      })
      setPendingDraft(null)
      setConfirmChecked(false)
      setMessages((m) => [
        ...m,
        {
          id: `s-${Date.now()}`,
          role: 'assistant',
          text: `Your grievance has been submitted! Reference Number: ${res.data.reference_number}`,
          submitted: res.data,
        },
      ])
    } catch (err) {
      setMessages((m) => [
        ...m,
        { id: `se-${Date.now()}`, role: 'assistant', text: extractApiError(err) },
      ])
    } finally {
      setLoading(false)
    }
  }

  return (
    <PortalLayout title="AI Grievance Assistant">
      <div className="max-w-4xl mx-auto flex flex-col h-[calc(100vh-140px)] min-h-[560px] gov-card overflow-hidden">
        {/* Chat Header */}
        <div className="px-5 py-3.5 bg-[#12345A] text-white flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-full bg-[#2563EB] flex items-center justify-center">
              <Bot className="w-5 h-5" />
            </div>
            <div>
              <div className="text-sm font-bold flex items-center gap-1.5">
                Grievance360 AI Assistant
                <Sparkles className="w-3.5 h-3.5 text-[#F59E0B]" />
              </div>
              <div className="text-[11px] text-blue-200 flex items-center gap-1">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                Gemini 3.5 Flash Lite + 8-Agent LangGraph Active
              </div>
            </div>
          </div>
          <div className="flex items-center gap-2 text-xs">
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              className="px-2.5 py-1.5 rounded-lg bg-white/15 border border-white/20 text-white text-xs"
            >
              <option value="en" className="text-black">English</option>
              <option value="mr" className="text-black">मराठी</option>
              <option value="hi" className="text-black">हिंदी</option>
            </select>
            <input
              value={district}
              onChange={(e) => setDistrict(e.target.value)}
              placeholder="District"
              className="w-24 px-2 py-1.5 rounded-lg bg-white/15 border border-white/20 text-white placeholder-blue-200 text-xs"
            />
            <input
              value={ward}
              onChange={(e) => setWard(e.target.value)}
              placeholder="Ward"
              className="w-20 px-2 py-1.5 rounded-lg bg-white/15 border border-white/20 text-white placeholder-blue-200 text-xs"
            />
          </div>
        </div>

        {/* Quick Prompts Bar */}
        <div className="px-4 py-2 bg-white border-b border-slate-200 flex items-center gap-2 overflow-x-auto">
          <span className="text-[11px] font-semibold text-[#52607A] shrink-0">Try asking:</span>
          {QUICK_PROMPTS.map((q) => (
            <button
              key={q}
              type="button"
              onClick={() => sendMessage(q)}
              disabled={loading}
              className="px-2.5 py-1 rounded-full bg-blue-50 border border-blue-200 text-[11px] font-medium text-[#12345A] hover:bg-blue-100 whitespace-nowrap cursor-pointer"
            >
              {q}
            </button>
          ))}
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto p-5 space-y-4 bg-[#F5F7FA]">
          {messages.map((msg) => (
            <div key={msg.id} className={`flex gap-3 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              {msg.role === 'assistant' && (
                <div className="w-8 h-8 rounded-full bg-[#12345A] text-white flex items-center justify-center shrink-0">
                  <Bot className="w-4 h-4" />
                </div>
              )}
              <div className={`max-w-xl rounded-2xl p-4 text-sm shadow-xs ${
                msg.role === 'user'
                  ? 'bg-[#2563EB] text-white rounded-tr-sm'
                  : 'bg-white border border-slate-200 text-[#172033] rounded-tl-sm'
              }`}>
                <p className="leading-relaxed whitespace-pre-line">{msg.text}</p>

                {msg.departments && msg.departments.length > 0 && (
                  <div className="mt-3 space-y-1.5">
                    {msg.departments.map((d) => (
                      <div key={d.code} className="p-2.5 rounded-lg bg-blue-50/70 border border-blue-200 text-xs flex items-center justify-between gap-2">
                        <span className="font-bold text-[#12345A] flex items-center gap-1.5">
                          <Building2 className="w-3.5 h-3.5 text-[#2563EB]" /> {d.code} · {d.name}
                        </span>
                        <span className="text-[11px] text-[#52607A]">{d.contact_email}</span>
                      </div>
                    ))}
                  </div>
                )}

                {msg.categories && msg.categories.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {msg.categories.map((c) => (
                      <span key={c.code} className="px-2 py-0.5 rounded-md bg-slate-100 border border-slate-200 text-[11px] text-[#12345A]">
                        <strong>{c.code}</strong> {c.subcategory} · SLA {c.sla_hours}h
                      </span>
                    ))}
                  </div>
                )}

                {msg.draft && (
                  <div className="mt-3 p-3.5 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-1.5">
                    <div><strong>Category:</strong> {msg.draft.category_name || 'Human Review'}</div>
                    <div><strong>Department:</strong> {msg.draft.department_name || 'Human Review'}</div>
                    <div><strong>Confidence:</strong> {Math.round(msg.draft.confidence * 100)}%</div>
                    <div><strong>Policy Rule:</strong> {msg.draft.policy_rule}</div>
                    {msg.draft.similar_cases && msg.draft.similar_cases.length > 0 && (
                      <div className="pt-1.5 border-t border-slate-200">
                        <strong>Similar Historical Precedent:</strong>{' '}
                        <span className="text-[#52607A]">
                          {msg.draft.similar_cases[0].reference_number || 'Case'}
                          {msg.draft.similar_cases[0].similarity !== undefined ? ` (${Math.round(msg.draft.similar_cases[0].similarity * 100)}% match)` : ''}
                          {msg.draft.similar_cases[0].summary ? ` — ${msg.draft.similar_cases[0].summary}` : ''}
                        </span>
                      </div>
                    )}
                    {msg.draft.is_sensitive && (
                      <div className="flex items-center gap-1.5 text-amber-800 font-semibold pt-1">
                        <ShieldAlert className="w-4 h-4" /> Sensitive case — mandatory human review
                      </div>
                    )}
                  </div>
                )}

                {msg.submitted && (
                  <div className="mt-3 p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-900 text-xs flex flex-wrap items-center justify-between gap-3">
                    <span className="flex items-center gap-1.5 font-bold font-mono">
                      <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                      {msg.submitted.reference_number}
                    </span>
                    <div className="flex items-center gap-3">
                      <button
                        type="button"
                        onClick={() => msg.submitted && downloadGrievanceReceipt(msg.submitted)}
                        className="inline-flex items-center gap-1 text-[#12345A] font-semibold hover:underline cursor-pointer"
                      >
                        <Download className="w-3.5 h-3.5" /> Receipt
                      </button>
                      <Link
                        to={`/citizen/track/${msg.submitted.reference_number}`}
                        className="text-[#2563EB] font-semibold hover:underline"
                      >
                        Track →
                      </Link>
                    </div>
                  </div>
                )}
              </div>
              {msg.role === 'user' && (
                <div className="w-8 h-8 rounded-full bg-[#2563EB] text-white flex items-center justify-center shrink-0">
                  <User className="w-4 h-4" />
                </div>
              )}
            </div>
          ))}
          {loading && (
            <div className="flex items-center gap-2 text-xs text-[#52607A]">
              <Loader2 className="w-4 h-4 animate-spin text-[#2563EB]" /> Thinking &amp; checking live portal records...
            </div>
          )}
        </div>

        {/* Pending Explicit Confirmation Bar */}
        {pendingDraft && (pendingDraft.missing_fields?.length ?? 0) === 0 && (
          <div className="px-5 py-3 bg-amber-50 border-t border-amber-200 flex flex-wrap items-center justify-between gap-3">
            <label className="flex items-center gap-2 text-xs text-amber-950 font-medium cursor-pointer">
              <input
                type="checkbox"
                checked={confirmChecked}
                onChange={(e) => setConfirmChecked(e.target.checked)}
                className="accent-[#12345A]"
              />
              I confirm this draft and want to submit my official grievance.
            </label>
            <button
              type="button"
              onClick={handleConfirm}
              disabled={!confirmChecked || loading}
              className="px-4 py-1.5 rounded-lg bg-[#15803D] text-white text-xs font-bold disabled:opacity-50 cursor-pointer"
            >
              Confirm &amp; Submit
            </button>
          </div>
        )}

        {/* Composer */}
        <form onSubmit={handleSend} className="p-3 bg-white border-t border-slate-200 flex items-center gap-2">
          <button
            type="button"
            onClick={handleVoice}
            className={`p-2.5 rounded-xl border transition-colors cursor-pointer ${
              listening ? 'bg-rose-100 border-rose-300 text-rose-700' : 'bg-slate-50 border-slate-200 text-[#12345A] hover:bg-slate-100'
            }`}
            title="Live browser voice input"
          >
            {listening ? <MicOff className="w-5 h-5" /> : <Mic className="w-5 h-5" />}
          </button>
          <label
            className="p-2.5 rounded-xl border bg-slate-50 border-slate-200 text-[#12345A] hover:bg-slate-100 cursor-pointer"
            title="Upload audio file for server-side Gemini transcription"
          >
            <FileAudio className="w-5 h-5" />
            <input type="file" accept=".webm,.wav,.mp3,.ogg,.m4a" onChange={handleAudioUpload} className="hidden" />
          </label>
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask a question (e.g. 'Education Department') or describe a grievance..."
            className="flex-1 px-4 py-2.5 rounded-xl border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-[#2563EB]/30"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="px-4 py-2.5 rounded-xl bg-[#2563EB] text-white text-sm font-semibold hover:bg-blue-700 disabled:opacity-50 inline-flex items-center gap-1.5 cursor-pointer"
          >
            <Send className="w-4 h-4" /> Send
          </button>
        </form>
      </div>
    </PortalLayout>
  )
}
