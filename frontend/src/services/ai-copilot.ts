/**
 * TASK 24 multimodal Copilot API (voice, documents, writing, tools, actions,
 * conversations). See docs/API_INTEGRATION_CONTRACT.md §13.
 */
import { apiClient } from '@/lib/api-client';
import type { SttLang } from '@/lib/voice/stt';

export interface CopilotCapabilities {
  role: string;
  ai_enabled: boolean;
  voice: { browser_stt: string; server_stt_enabled: boolean; max_seconds: number; languages: string[] };
  documents: {
    enabled: boolean;
    max_bytes: number;
    max_pages: number;
    max_rows: number;
    max_per_user: number;
    ttl_seconds: number;
    extensions: string[];
  };
  writing_enabled: boolean;
  tools: string[];
}

export interface TranscriptionResponse {
  text: string;
  language: string;
  unclear: boolean;
  seconds: number;
  model?: string | null;
}

// --- documents ---------------------------------------------------------------

export type DocumentTask = 'qa' | 'summarize' | 'extract' | 'explain_table' | 'compare' | 'find' | 'report';

export const DOCUMENT_TASKS: { value: DocumentTask; label: string }[] = [
  { value: 'qa', label: 'Hỏi đáp theo tài liệu' },
  { value: 'summarize', label: 'Tóm tắt' },
  { value: 'extract', label: 'Trích xuất thông tin' },
  { value: 'explain_table', label: 'Giải thích bảng số liệu' },
  { value: 'find', label: 'Tìm thông tin cụ thể' },
  { value: 'compare', label: 'So sánh hai tài liệu' },
  { value: 'report', label: 'Tạo báo cáo từ tài liệu' },
];

export interface DocumentColumnStat {
  sheet: string;
  column: string;
  numeric_count: number;
  total_count: number;
  minimum?: number | null;
  maximum?: number | null;
  total?: number | null;
  mean?: number | null;
}

export interface DocumentInfo {
  id: string;
  name: string;
  kind: string;
  size: number;
  pages?: number | null;
  sheets: string[];
  rows?: number | null;
  chars: number;
  chunks: number;
  width?: number | null;
  height?: number | null;
  warnings: string[];
  stats: DocumentColumnStat[];
  personal_data_found: number;
  /** TASK 26: items masked per kind (email, phone, id_number, name, address). */
  personal_data_kinds?: Record<string, number>;
  expires_at: string;
}

export interface DocumentSearchHit { chunk_id: string; label: string; snippet: string; score: number }

export interface DocumentCitation {
  document_id: string;
  document_name: string;
  source_id: string;
  label: string;
  quote: string;
  verified: boolean;
}

export interface DocumentAnswer {
  answer: string;
  key_points: string[];
  citations: DocumentCitation[];
  dropped_citations: number;
  insufficient_information: boolean;
  missing: string[];
  unverified_numbers: string[];
  excerpts_sent: number;
  total_excerpts: number;
  masked_items: number;
  masked_by_kind?: Record<string, number>;
  unmasked_phrases_confirmed?: number;
  coverage_note?: string | null;
  model?: string | null;
}

// --- writing -------------------------------------------------------------------

export type WritingTask =
  | 'email' | 'report' | 'notice' | 'customer_message' | 'summarize' | 'translate' | 'proofread' | 'rewrite_professional';

export const WRITING_TASKS: { value: WritingTask; label: string }[] = [
  { value: 'email', label: 'Viết email' },
  { value: 'report', label: 'Viết báo cáo' },
  { value: 'notice', label: 'Viết thông báo' },
  { value: 'customer_message', label: 'Soạn tin cho khách hàng' },
  { value: 'summarize', label: 'Tóm tắt' },
  { value: 'translate', label: 'Dịch' },
  { value: 'proofread', label: 'Sửa lỗi chính tả' },
  { value: 'rewrite_professional', label: 'Viết lại chuyên nghiệp' },
];

export interface WritingRequest {
  task: WritingTask;
  text: string;
  instructions?: string;
  audience?: string;
  target_language: 'vi' | 'en' | 'ko';
  tone: 'formal' | 'friendly' | 'neutral';
}

export interface WritingResponse {
  task: string;
  language: string;
  title: string;
  content: string;
  notes: string[];
  placeholders: string[];
  warnings: string[];
  unverified_numbers: string[];
  personal_items_hidden: number;
  model?: string | null;
}

// --- orchestrator ------------------------------------------------------------------

export interface CopilotToolResult {
  tool: string;
  kind: 'READ' | 'PREPARE' | 'WRITE';
  ok: boolean;
  title: string;
  summary: string;
  error?: string | null;
  columns: string[];
  rows: string[][];
  notes: string[];
  link?: string | null;
  draft?: WritingResponse | null;
}

export interface PendingAction {
  id: string;
  tool: string;
  title: string;
  impact: string[];
  fields: string[][];
  warnings: string[];
  expires_at: string;
  status: string;
}

export interface CopilotReply {
  conversation_id: string;
  mode: 'reply' | 'clarify' | 'tools';
  answer: string;
  tool_results: CopilotToolResult[];
  rejected_calls: { tool: string; reason: string }[];
  pending_actions: PendingAction[];
  follow_up: string[];
  unverified_numbers: string[];
  refs: Record<string, string>;
  model?: string | null;
  /** TASK 26: why the copilot could not answer, worded by the backend. System errors are HTTP errors instead. */
  refusal?: CopilotRefusal | null;
}

export type CopilotRefusalKind = 'permission' | 'not_approved' | 'no_data';

export interface CopilotRefusal {
  kind: CopilotRefusalKind;
  code?: string | null;
  message: string;
}

export const REFUSAL_LABEL: Record<CopilotRefusalKind, string> = {
  permission: 'Không có quyền',
  not_approved: 'Chưa được duyệt nghiệp vụ',
  no_data: 'Không có dữ liệu',
};

export interface ActionResult {
  id: string;
  tool: string;
  status: string;
  already_executed: boolean;
  message?: string | null;
  record: string[][];
  link?: string | null;
}

export interface ConversationSummary { id: string; title: string; turns: number; updated_at: string; expires_at: string }
export interface ConversationDetail extends ConversationSummary {
  items: { role: 'user' | 'assistant'; text: string; at: string; tools: string[] }[];
  refs: Record<string, string>;
}

const BASE = '/api/v1/ai';
const enc = encodeURIComponent;

export const copilotApi = {
  capabilities: () => apiClient.get<CopilotCapabilities>(`${BASE}/copilot/capabilities`),

  transcribe: (wav: Blob, lang: SttLang, signal?: AbortSignal) =>
    apiClient.request<TranscriptionResponse>(`${BASE}/voice/transcribe?language=${lang.slice(0, 2)}`, {
      method: 'POST',
      body: wav,
      headers: { 'Content-Type': 'audio/wav' },
      signal,
    }),

  ask: (message: string, conversationId: string | null, page: string | null, signal?: AbortSignal) =>
    apiClient.post<CopilotReply>(
      `${BASE}/copilot/ask`,
      { message, conversation_id: conversationId, ...(page ? { page } : {}) },
      { signal },
    ),

  confirmAction: (id: string) => apiClient.post<ActionResult>(`${BASE}/copilot/actions/${enc(id)}/confirm`, { confirm: true }),
  cancelAction: (id: string) => apiClient.post<ActionResult>(`${BASE}/copilot/actions/${enc(id)}/cancel`, {}),

  conversations: () =>
    apiClient.get<{ items: ConversationSummary[]; ttl_seconds: number; max_turns: number }>(`${BASE}/copilot/conversations`),
  conversation: (id: string) => apiClient.get<ConversationDetail>(`${BASE}/copilot/conversations/${enc(id)}`),
  deleteConversation: (id: string) =>
    apiClient.request<void>(`${BASE}/copilot/conversations/${enc(id)}`, { method: 'DELETE' }),

  uploadDocument: (file: File, signal?: AbortSignal) =>
    apiClient.request<DocumentInfo>(`${BASE}/documents?filename=${enc(file.name)}`, {
      method: 'POST',
      body: file,
      headers: { 'Content-Type': file.type || 'application/octet-stream' },
      signal,
    }),
  documents: () => apiClient.get<{ items: DocumentInfo[] }>(`${BASE}/documents`),
  deleteDocument: (id: string) => apiClient.request<void>(`${BASE}/documents/${enc(id)}`, { method: 'DELETE' }),
  searchDocument: (id: string, q: string) =>
    apiClient.get<{ document_id: string; query: string; hits: DocumentSearchHit[] }>(`${BASE}/documents/${enc(id)}/search?q=${enc(q)}`),
  askDocuments: (
    body: { document_ids: string[]; question: string; task: DocumentTask; consent: boolean; allow_unmasked_personal_data?: boolean },
    signal?: AbortSignal,
  ) =>
    apiClient.post<DocumentAnswer>(`${BASE}/documents/ask`, body, { signal }),

  write: (body: WritingRequest, signal?: AbortSignal) => apiClient.post<WritingResponse>(`${BASE}/writing`, body, { signal }),
};

/** TASK 26: 409 detail when excerpts may still hold names or addresses the rules could not mask. */
export interface PiiReviewRequired {
  code: 'pii_review_required';
  message: string;
  phrases: string[];
  more: number;
}

export const isPiiReview = (details: unknown): details is PiiReviewRequired =>
  !!details && typeof details === 'object' && (details as { code?: unknown }).code === 'pii_review_required'
  && Array.isArray((details as { phrases?: unknown }).phrases);

export const formatBytes = (n: number): string =>
  n >= 1024 * 1024 ? `${(n / (1024 * 1024)).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`;
