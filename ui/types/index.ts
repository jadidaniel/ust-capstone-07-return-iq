// Types mirror docs/api_contract.md exactly.

export type Role = "analyst" | "manager";

export interface User {
  username: string;
  tenant_id: string;
  role: Role;
}

export interface LoginResponse {
  token: string;
  user: User;
}

export interface UploadListItem {
  id: number;
  filename: string;
  created_at: string;
  status: string;
  total_rows: number;
}

export interface UploadStats {
  total_rows: number;
  valid_rows: number;
  skipped_rows: number;
  skip_reasons: Record<string, number>;
  quarantined_rows: number;
  canary_rows: number;
  pii_masked: { emails: number; phones: number; cards: number; secrets: number };
  processing_ms: number;
}

export interface Availability {
  refund_amount: boolean;
  order_value: boolean;
  currency: boolean;
  review_date: boolean;
  return_reason: boolean;
}

export interface SecurityEventRow {
  review_id: string;
  reason: string;
}

export interface UploadResult {
  upload_id: number;
  filename: string;
  stats: UploadStats;
  availability: Availability;
  security_events: SecurityEventRow[];
}

export type UploadStatusValue =
  | "uploaded"
  | "analyzing"
  | "aggregating"
  | "insights"
  | "indexing"
  | "done"
  | "failed";

export interface Quality {
  success: number;
  fallback: number;
  failed: number;
  quarantined: number;
  total: number;
  ollama_share: number;
}

export interface UploadStatus {
  upload_id: number;
  status: UploadStatusValue;
  progress: { analysed: number; total: number };
  quality: Quality;
  rag_ready: boolean;
  error: string | null;
  insights_source: "llm" | "template" | null;
}

export interface RefundImpact {
  value: number;
  estimated: boolean;
  label: string;
}

export interface RevenueLeakage {
  value: number | null;
  label: string;
}

export interface Kpis {
  reviews_analysed: number;
  total_rows: number;
  returned_rows: number;
  return_rate: number;
  negative_pct: number;
  top_complaint: string | null;
  high_severity_issues: number;
  refund_impact: RefundImpact;
  revenue_leakage: RevenueLeakage;
}

export interface SkuRow {
  sku: string;
  product: string;
  reviews: number;
  returned: number;
  return_rate: number;
  complaints: number;
  avg_severity: number;
  refund: number;
  leakage: number;
  risk_index: number;
  high_risk: boolean;
  top_issue: string | null;
  top_complaint: string | null;
  suggested_fix: string | null;
}

export interface RootCauseRow {
  root_cause: string;
  count: number;
  share: number;
  leakage: number;
  refund: number;
  avg_rating: number;
  top_category: string;
}

export interface TrendSeries {
  category: string;
  points: { month: string; count: number }[];
}

export interface Trends {
  available: boolean;
  message: string;
  months: string[];
  series: TrendSeries[];
  sentiment: { month: string; negative_pct: number }[];
  changes: { category: string; change_pct: number; text: string }[];
}

export interface HistoryPoint {
  date: string;
  reviews: number;
  negative_sentiment: number;
  revenue_leakage: number;
  top_complaint: string;
  high_risk_products: number;
}

export interface Dashboard {
  upload_id: number;
  filters: { product: string | null; from: string | null; to: string | null };
  kpis: Kpis;
  sentiment: { positive: number; neutral: number; negative: number };
  categories: { category: string; count: number }[];
  severity: { low: number; medium: number; high: number; critical: number };
  return_reasons: { reason: string; count: number }[];
  skus: SkuRow[];
  root_causes: RootCauseRow[];
  revenue_by_category: { category: string; leakage: number; refund: number }[];
  conversion: { category: string; reviews: number; returned: number; rate: number }[];
  trends: Trends;
  quality: Quality;
  history: HistoryPoint[];
  critical_risks: { title: string; detail: string }[];
  metrics: Record<string, number | string>;
}

export type ActionStatus = "automatic" | "pending_approval" | "approved" | "rejected";

export interface Action {
  id: number;
  upload_id: number;
  action_type: string;
  title: string;
  priority: "High" | "Medium" | "Low";
  impact_usd: number;
  metric_ids: string[];
  evidence_review_ids: string[];
  status: ActionStatus;
  decision_reason: string;
  requested_by: string;
  approved_by: string | null;
  created_at: string;
  decided_at: string | null;
}

export interface Insights {
  upload_id: number;
  source: "llm" | "template";
  provider: "claude" | "ollama_fallback" | "template";
  model: string;
  ai_label: string;
  executive_summary: string;
  key_insights: { text: string; metric_ids: string[] }[];
  action_plan: Action[];
  grounded: boolean;
  generated_at: string;
}

export interface Citation {
  id: string;
  source_type: "review" | "playbook" | "policy" | "glossary";
  source_name: string;
  snippet: string;
}

export interface RootCauseDetail {
  root_cause: string;
  products: { sku: string; product: string; count: number }[];
  reviews: {
    review_id: string;
    sku: string;
    rating: number;
    text: string;
    returned: boolean;
    severity: number | string;
  }[];
  leakage: number;
  refund: number;
  avg_rating: number;
  explanation: string;
  recommendations: string[];
  citations: Citation[];
  ai_label: string;
}

export interface ChatResponse {
  answer: string;
  citations: Citation[];
  confidence: number;
  refused: boolean;
  refusal_reason: string | null;
  ai_label: string;
}

export interface AuditEvent {
  id: number;
  ts: string;
  event: string;
  severity: "info" | "security";
  detail: Record<string, unknown>;
}

export interface DemoStatus {
  outage: boolean;
  breaker_open: boolean;
  outage_seconds_left: number;
  fallback_share: number;
}

export interface SmokeResult {
  claude: { ok: boolean; ms: number; error?: string };
  ollama: { ok: boolean; ms: number; error?: string };
}
