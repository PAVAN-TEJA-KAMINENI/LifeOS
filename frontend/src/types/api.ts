export interface HealthResponse {
  status: "live" | "ready";
}

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    details: unknown;
  };
}

export interface PageResponse<T> {
  items: T[];
  total: number;
  offset: number;
  limit: number;
}

export interface UserRead {
  id: string;
  email: string;
  display_name: string | null;
  email_verified_at: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  has_google_linked: boolean;
  google_oauth_enabled: boolean;
}

export interface UserSettingsRead {
  user_id: string;
  timezone: string;
  locale: string;
  notification_preferences: Record<string, unknown>;
  updated_at: string;
}

export interface DocumentVersionRead {
  id: string;
  document_id: string;
  version_number: number;
  original_filename: string;
  mime_type: string;
  size_bytes: number;
  is_current: boolean;
  uploaded_at: string;
}

export interface DocumentListItemRead {
  id: string;
  title: string;
  document_type: string | null;
  status: string;
  notes: string | null;
  created_at: string;
  updated_at: string;
  current_version: DocumentVersionRead | null;
  version_count: number;
}

export interface DocumentDetailRead {
  id: string;
  title: string;
  document_type: string | null;
  status: string;
  notes: string | null;
  created_at: string;
  updated_at: string;
  versions: DocumentVersionRead[];
  current_version: DocumentVersionRead | null;
}

export interface ExtractedFieldRead {
  id: string;
  extraction_run_id: string;
  field_key: string;
  ordinal: number;
  raw_value: string | null;
  normalized_value: Record<string, unknown> | null;
  user_value: Record<string, unknown> | null;
  value_type: string;
  confidence: string | null;
  source_reference: Record<string, unknown> | null;
  review_status: "unreviewed" | "accepted" | "corrected" | "rejected";
  created_at: string;
  updated_at: string;
}

export interface ExtractionRunRead {
  id: string;
  document_id: string;
  source_document_file_id: string | null;
  status: "queued" | "processing" | "completed" | "needs_review" | "failed";
  extractor_version: string;
  started_at: string | null;
  finished_at: string | null;
  error_code: string | null;
  error_summary: string | null;
  created_at: string;
  fields: ExtractedFieldRead[];
}

export interface LinkedDocumentRead {
  document_id: string;
  title: string;
  document_type: string | null;
  status: string;
  relationship_type: string;
  linked_at: string;
}

export interface AssetRead {
  id: string;
  name: string;
  asset_type: string;
  description: string | null;
  attributes: Record<string, unknown>;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface AssetDetailRead extends AssetRead {
  documents: LinkedDocumentRead[];
}

export interface ObligationRead {
  id: string;
  asset_id: string | null;
  schedule_id: string | null;
  title: string;
  description: string | null;
  obligation_type: string;
  status: "proposed" | "active" | "cancelled" | "superseded";
  progress_status:
    "open" | "in_progress" | "awaiting_verification" | "verified";
  occurrence_date: string | null;
  due_date: string | null;
  due_state: string;
  amount: string | null;
  currency: string | null;
  source_type: string;
  confidence: string | null;
  completed_at: string | null;
  supersedes_obligation_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface ObligationSuggestionRead {
  id: string;
  document_id: string;
  extraction_run_id: string | null;
  title: string;
  obligation_type: string;
  candidate_due_date: string | null;
  candidate_amount: string | null;
  currency: string | null;
  confidence: string | null;
  reason: string | null;
  source_reference: Record<string, unknown> | null;
  status: "pending" | "accepted" | "rejected" | "dismissed";
  resolved_obligation_id: string | null;
  reviewed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ObligationScheduleRead {
  id: string;
  title: string;
  frequency: "daily" | "weekly" | "monthly" | "quarterly" | "yearly" | "custom";
  interval_count: number;
  anchor_date: string;
  next_due_date: string;
  end_date: string | null;
  timezone: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ActionRead {
  id: string;
  obligation_id: string;
  title: string;
  description: string | null;
  status: "todo" | "in_progress" | "completed" | "skipped" | "cancelled";
  due_date: string | null;
  position: number;
  completed_at: string | null;
  depends_on_ids: string[];
  created_at: string;
  updated_at: string;
}

export interface EvidenceRead {
  id: string;
  action_id: string | null;
  obligation_id: string | null;
  document_file_id: string | null;
  storage_key: string | null;
  evidence_type: "document_file" | "uploaded" | "text";
  note: string | null;
  created_at: string;
}

export interface VerificationRead {
  id: string;
  action_id: string | null;
  obligation_id: string | null;
  evidence_id: string | null;
  status: "approved" | "rejected" | "needs_more_info";
  note: string | null;
  verified_at: string;
  created_at: string;
}

export interface ReminderRead {
  id: string;
  obligation_id: string;
  scheduled_at: string;
  channel: "in_app" | "email";
  status: "scheduled" | "processing" | "sent" | "failed" | "cancelled";
  dedupe_key: string;
  sent_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface NotificationRead {
  id: string;
  reminder_id: string | null;
  notification_type: string;
  title: string;
  body: string;
  payload: Record<string, unknown>;
  read_at: string | null;
  created_at: string;
}

export interface DashboardSummaryRead {
  documents_total: number;
  documents_needs_review: number;
  pending_suggestions: number;
  obligations_active: number;
  obligations_due_soon: number;
  obligations_overdue: number;
  obligations_verified: number;
  assets_total: number;
  actions_open: number;
  notifications_unread: number;
  upcoming?:
    | {
        id: string;
        title: string;
        due_date: string;
        amount: string | null;
        currency: string | null;
      }[]
    | null;
}

export interface ActivityItemRead {
  id: string;
  entity_type: string;
  entity_id: string | null;
  action: string;
  metadata: Record<string, unknown>;
  occurred_at: string;
}

export interface SearchResultItem {
  kind: "document" | "asset" | "obligation" | "action";
  id: string;
  title: string;
  subtitle: string | null;
  status: string;
  path: string;
}

export interface SearchResponse {
  query: string;
  results: SearchResultItem[];
}
