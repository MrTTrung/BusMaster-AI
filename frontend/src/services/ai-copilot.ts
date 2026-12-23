/**
 * TASK 24 multimodal Copilot API (voice, documents, writing, tools).
 * See docs/API_INTEGRATION_CONTRACT.md §13.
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

const BASE = '/api/v1/ai';

export const copilotApi = {
  capabilities: () => apiClient.get<CopilotCapabilities>(`${BASE}/copilot/capabilities`),

  transcribe: (wav: Blob, lang: SttLang, signal?: AbortSignal) =>
    apiClient.request<TranscriptionResponse>(`${BASE}/voice/transcribe?language=${lang.slice(0, 2)}`, {
      method: 'POST',
      body: wav,
      headers: { 'Content-Type': 'audio/wav' },
      signal,
    }),
};
