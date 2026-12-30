export type UserRole = 'CITIZEN' | 'OFFICER' | 'ADMIN'

export interface User {
  id: string
  full_name: string
  email: string
  mobile: string
  role: UserRole
  is_verified: boolean
  preferred_language: string
  district: string
  taluka: string
  village_ward: string
  designation?: string | null
  department_id?: string | null
  department_name?: string | null
}

export interface TimelineEvent {
  id?: string
  from_status?: string | null
  to_status: string
  actor_role?: string
  remarks: string
  created_at: string
}

export interface Grievance {
  id: string
  reference_number: string
  status: string
  priority: string
  sentiment?: string
  holistic_priority_score?: number
  affected_population?: string
  escalation_level?: number
  needs_human_intervention?: boolean
  prompt_injection_flagged?: boolean
  prompt_injection_reason?: string
  original_text: string
  original_language: string
  translated_text: string
  category_name: string | null
  category_code: string | null
  department_name: string | null
  department_id: string | null
  citizen_name: string
  citizen_mobile: string
  is_sensitive: boolean
  hide_identity: boolean
  is_anonymous?: boolean
  verified_genuine_anon?: boolean
  anonymous_tracking_code?: string
  policy_status: string
  ai_confidence: number | null
  human_reviewed: boolean
  sla_deadline: string | null
  sla_risk_level: string
  is_demo: boolean
  district: string
  taluka: string
  village_ward: string
  landmark: string
  latitude?: number | null
  longitude?: number | null
  created_at: string
  updated_at: string | null
  whatsapp_origin?: boolean
  whatsapp_conversation_id?: string | null
  timeline: TimelineEvent[]
  attachments?: {
    id: string
    filename: string
    content_type: string
    size_bytes: number
    kind: string
    created_at: string
  }[]
  ai_decisions?: {
    id: string
    workflow_id: string
    agent_name: string
    model_name: string
    confidence: number
    explanation: string
    policy_rule: string
    outcome: string
    created_at: string
  }[]
  similar_cases?: {
    source_id: string
    category_code: string
    category_name: string
    district: string
    similarity: number
    resolution_summary: string
    resolution_days?: number
  }[]
}

export interface PaginatedGrievances {
  items: Grievance[]
  total: number
  page: number
  page_size: number
}

export interface AnalyticsOverview {
  total: number
  pending: number
  in_progress: number
  resolved: number
  service_level_pct: number
  officers_count?: number
  citizens_count?: number
  departments_count?: number
  by_category: { name: string; count: number }[]
  by_department?: { name: string; count: number }[]
  by_priority?: { name: string; count: number }[]
  trend: { date: string; submitted: number; resolved: number }[]
  sla_alerts: { id: string; reference_number: string; risk: string; status: string; category_name: string }[]
  recent: Grievance[]
}

export interface Category {
  id: string
  code: string
  name: string
  subcategory: string
  department_id: string | null
  department_name: string | null
  is_sensitive: boolean
  hide_identity: boolean
  default_sla_hours: number
  is_demo: boolean
}

export interface Department {
  id: string
  code: string
  name: string
  description: string
  is_demo: boolean
  contact_email: string
  jurisdiction_scope: string
}

export interface NotificationItem {
  id: string
  channel: string
  template: string
  title: string
  body: string
  delivery_status: string
  is_read: boolean
  created_at: string
  grievance_id: string | null
}

export interface IncidentGroup {
  id: string
  incident_code: string
  title: string
  status: string
  confidence: number
  department_name: string | null
  grievances: { id: string; reference_number: string; status: string; combined_score: number }[]
}

export interface EscalationItem {
  id: string
  level: string
  reason: string
  status: string
  reference_number: string
  grievance_id: string
  created_at: string
}

export interface DraftResponse {
  detected_language: string
  category_id: string | null
  category_code: string | null
  category_name: string | null
  department_id: string | null
  department_name: string | null
  is_sensitive: boolean
  hide_identity: boolean
  confidence: number
  policy_rule: string
  explanation: string
  missing_fields: string[]
  recommended_status?: string
  summary?: string
  similar_cases?: { reference_number?: string; summary?: string; status?: string; similarity?: number }[]
  translated_text?: string
}

export interface AdminUser {
  id: string
  full_name: string
  email: string
  mobile: string
  role: UserRole
  is_active: boolean
  is_verified: boolean
  department_id?: string | null
  department_name?: string | null
  designation?: string | null
  district?: string | null
}

export interface PolicyItem {
  id: string
  key: string
  label: string
  value: string
  description: string
  locked: boolean
  version: number
}

export interface SlaRule {
  id: string
  label: string
  department_id: string | null
  department_name?: string | null
  category_id: string | null
  category_name?: string | null
  duration_hours: number
  warning_threshold_pct: number
  is_demo?: boolean
}

export interface AuditLogItem {
  id: string
  actor: string
  actor_role: string
  action: string
  explanation: string
  grievance_id: string | null
  agent_name: string | null
  model_name: string | null
  confidence: number | null
  policy_rule: string
  tool_result: string
  workflow_id: string | null
  created_at: string
}

export interface AgentTraceItem {
  id: string
  workflow_id: string
  trace_id: string
  grievance_id: string | null
  agent_name: string
  status: string
  latency_ms: number
  token_usage: number
  redacted_payload_json: string
  created_at: string
}

export interface HotspotsResponse {
  chronic_categories: {
    category: string
    code: string
    historical_count: number
    live_count: number
    avg_resolution_days: number
  }[]
  hotspot_districts: {
    district: string
    historical_count: number
    live_count: number
    open_live: number
  }[]
  bottleneck_departments: {
    department: string
    open_live: number
    historical_count: number
    avg_resolution_days: number
  }[]
}
