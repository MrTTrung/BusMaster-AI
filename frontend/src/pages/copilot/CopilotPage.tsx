import React, { useCallback, useEffect, useRef, useState } from 'react';
import { History, MessageSquarePlus, Send, Settings2, Square, Trash2 } from 'lucide-react';
import { PageHeader } from '@/components/layout/PageHeader';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { ErrorState } from '@/components/ui/error-state';
import { Skeleton } from '@/components/ui/skeleton';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Textarea } from '@/components/ui/textarea';
import {
  AnswerText, PendingActionCard, SpeakControls, StatusPill, ToolResultCard, type CopilotStatus,
} from '@/components/copilot/copilot-parts';
import { DocumentsPanel } from '@/components/copilot/DocumentsPanel';
import { MicControl } from '@/components/copilot/MicControl';
import { WritingStudio } from '@/components/copilot/WritingStudio';
import { useAuth } from '@/context/AuthContext';
import { getErrorMessage } from '@/lib/api-client';
import { cn } from '@/lib/utils';
import type { SttState } from '@/lib/voice/stt';
import { RATE_MAX, RATE_MIN, type TtsLang } from '@/lib/voice/tts';
import { useSpeechOutput } from '@/lib/voice/use-speech';
import { formatVnDateTime } from '@/services/ai';
import {
  copilotApi, REFUSAL_LABEL, type ConversationSummary, type CopilotCapabilities, type CopilotReply, type WritingResponse,
} from '@/services/ai-copilot';

interface Message {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  reply?: CopilotReply;
}

const SUGGESTIONS: Record<string, string[]> = {
  ADMIN: ['Tổng quan vận hành hôm nay', 'Tuần này có xung đột lịch xe hoặc tài xế nào không?', 'Xe nào đang hoặc sắp bảo dưỡng?'],
  STAFF: ['Có bao nhiêu đơn đang chờ xử lý?', 'Tuần này có xung đột lịch xe hoặc tài xế nào không?', 'Soạn thông báo xe khởi hành muộn 30 phút'],
  DRIVER: ['Lịch chạy của tôi trong tuần này', 'Chuyến tiếp theo của tôi là chuyến nào?'],
  CUSTOMER: ['Các đơn đặt xe của tôi đang ở trạng thái nào?', 'Tôi muốn đặt xe thì vào đâu?'],
};

const AUTO_READ_KEY = 'aisb.copilot.autoread';
let seq = 0;
const nextId = () => `m${Date.now().toString(36)}${(seq += 1)}`;

const CopilotPage: React.FC = () => {
  const { user } = useAuth();
  const role = user?.role?.toUpperCase() ?? '';
  const [caps, setCaps] = useState<CopilotCapabilities | null>(null);
  const [capsError, setCapsError] = useState<string | null>(null);
  const [tab, setTab] = useState('chat');

  const [messages, setMessages] = useState<Message[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [history, setHistory] = useState<ConversationSummary[]>([]);
  const [showHistory, setShowHistory] = useState(false);
  const [draft, setDraft] = useState('');
  const [askError, setAskError] = useState<string | null>(null);
  const [status, setStatus] = useState<CopilotStatus>('idle');
  const [micState, setMicState] = useState<SttState>('idle');
  const [stopSignal, setStopSignal] = useState(0);
  const [studioDraft, setStudioDraft] = useState<WritingResponse | null>(null);
  const [autoRead, setAutoRead] = useState(() => localStorage.getItem(AUTO_READ_KEY) === '1');
  const askRef = useRef<AbortController | null>(null);
  const panelStopRef = useRef<(() => void) | null>(null);
  const viaVoiceRef = useRef(false);
  const endRef = useRef<HTMLDivElement>(null);
  const tts = useSpeechOutput();

  const loadCaps = useCallback(async () => {
    setCapsError(null);
    try {
      setCaps(await copilotApi.capabilities());
    } catch (err: unknown) {
      setCapsError(getErrorMessage(err, 'Không tải được cấu hình trợ lý.'));
    }
  }, []);

  const loadHistory = useCallback(async () => {
    try {
      setHistory((await copilotApi.conversations()).items);
    } catch {
      setHistory([]);
    }
  }, []);

  useEffect(() => {
    void loadCaps();
    void loadHistory();
  }, [loadCaps, loadHistory]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'end' });
  }, [messages]);

  // Status shown in one place: microphone > request > speech.
  const shownStatus: CopilotStatus =
    micState === 'listening' ? 'listening'
      : micState === 'paused' ? 'paused'
        : micState === 'processing' ? 'transcribing'
          : status !== 'idle' ? status
            : tts.state === 'speaking' ? 'speaking' : 'idle';
  const canStop = shownStatus !== 'idle';

  const stopAll = () => {
    askRef.current?.abort();
    panelStopRef.current?.();
    tts.stop();
    setStopSignal((n) => n + 1);
    setStatus('idle');
  };

  const send = async (text: string) => {
    const message = text.trim();
    if (!message || askRef.current) return; // one request at a time
    const controller = new AbortController();
    askRef.current = controller;
    const voice = viaVoiceRef.current;
    viaVoiceRef.current = false;
    setAskError(null);
    setDraft('');
    setMessages((m) => [...m, { id: nextId(), role: 'user', text: message }]);
    setStatus('thinking');
    tts.stop();
    try {
      const reply = await copilotApi.ask(message, conversationId, null, controller.signal);
      const id = nextId();
      setConversationId(reply.conversation_id);
      setMessages((m) => [...m, { id, role: 'assistant', text: reply.answer, reply }]);
      if (autoRead && voice && reply.answer) tts.speak(id, reply.answer);
      void loadHistory();
    } catch (err: unknown) {
      if (controller.signal.aborted) {
        setAskError('Đã dừng yêu cầu. Nội dung chưa được xử lý.');
      } else {
        setAskError(getErrorMessage(err, 'Trợ lý chưa trả lời được. Vui lòng thử lại.'));
      }
      setDraft((d) => d || message);
    } finally {
      askRef.current = null;
      setStatus('idle');
    }
  };

  const newConversation = () => {
    stopAll();
    setMessages([]);
    setConversationId(null);
    setAskError(null);
  };

  const restore = async (id: string) => {
    try {
      const detail = await copilotApi.conversation(id);
      stopAll();
      setConversationId(detail.id);
      setMessages(detail.items.map((it) => ({ id: nextId(), role: it.role, text: it.text })));
      setShowHistory(false);
    } catch (err: unknown) {
      setAskError(getErrorMessage(err, 'Không mở được cuộc trò chuyện (có thể đã hết hạn).'));
      void loadHistory();
    }
  };

  const removeConversation = async (id: string) => {
    try {
      await copilotApi.deleteConversation(id);
      if (id === conversationId) newConversation();
      setHistory((h) => h.filter((c) => c.id !== id));
    } catch (err: unknown) {
      setAskError(getErrorMessage(err, 'Không xoá được cuộc trò chuyện.'));
    }
  };

  const appendVoice = useCallback((text: string) => {
    viaVoiceRef.current = true;
    setDraft((d) => (d ? `${d.trimEnd()} ${text}` : text));
  }, []);

  const openInStudio = (d: WritingResponse) => {
    setStudioDraft(d);
    setTab('writing');
  };

  const registerStop = useCallback((fn: (() => void) | null) => { panelStopRef.current = fn; }, []);
  const panelStatus = useCallback((s: 'idle' | 'reading' | 'thinking') => setStatus(s), []);

  if (capsError) {
    return <div className="p-4"><ErrorState title="Không mở được trợ lý" message={capsError} onRetry={() => void loadCaps()} /></div>;
  }
  if (!caps) {
    return <div className="space-y-3 p-4"><Skeleton className="h-8 w-60" /><Skeleton className="h-64 w-full" /></div>;
  }

  const staffTools = caps.documents.enabled || caps.writing_enabled;
  const suggestions = SUGGESTIONS[role] ?? [];

  const chat = (
    // minmax(0,1fr) + min-w-0: a wide result table must scroll inside its own box
    // instead of stretching the column past a phone screen (TASK 25 fix).
    <div className="grid grid-cols-[minmax(0,1fr)] gap-4 xl:grid-cols-[minmax(0,1fr)_260px]">
      <section aria-label="Cuộc trò chuyện" className="flex min-h-[60vh] min-w-0 flex-col rounded-lg border bg-card">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b px-3 py-2">
          <StatusPill status={shownStatus} />
          <div className="flex items-center gap-1">
            <Button type="button" variant="ghost" size="sm" className="gap-1.5 xl:hidden" onClick={() => setShowHistory((v) => !v)} aria-expanded={showHistory}>
              <History className="h-4 w-4" aria-hidden />Lịch sử
            </Button>
            <Button type="button" variant="ghost" size="sm" className="gap-1.5" onClick={newConversation}>
              <MessageSquarePlus className="h-4 w-4" aria-hidden />Cuộc mới
            </Button>
            {canStop && (
              <Button type="button" variant="outline" size="sm" className="gap-1.5" onClick={stopAll}>
                <Square className="h-3.5 w-3.5" aria-hidden />Dừng
              </Button>
            )}
          </div>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto p-3 sm:p-4" aria-live="polite">
          {messages.length === 0 && (
            <div className="mx-auto max-w-xl space-y-3 py-8 text-center">
              <p className="text-sm font-medium">Hỏi bằng chữ hoặc bấm “Nói”.</p>
              <p className="text-xs text-muted-foreground">
                Trợ lý chỉ tra cứu dữ liệu bạn được phép xem. Mọi thao tác ghi dữ liệu đều cần bạn xem lại và xác nhận.
              </p>
              <div className="flex flex-wrap justify-center gap-2">
                {suggestions.map((s) => (
                  <button key={s} type="button" onClick={() => setDraft(s)} className="rounded-full border px-3 py-1 text-xs hover:bg-muted">{s}</button>
                ))}
              </div>
            </div>
          )}
          {messages.map((m) =>
            m.role === 'user' ? (
              <div key={m.id} className="flex justify-end">
                <p className="max-w-[85%] whitespace-pre-wrap rounded-lg bg-primary px-3 py-2 text-sm text-primary-foreground">{m.text}</p>
              </div>
            ) : (
              <article key={m.id} className="space-y-2">
                <div className="rounded-lg border bg-background px-3 py-2">
                  <AnswerText text={m.text} refs={m.reply?.refs ?? {}} />
                  <div className="mt-1 flex flex-wrap items-center gap-2">
                    <SpeakControls id={m.id} text={m.text} tts={tts} />
                    {m.reply?.mode === 'clarify' && <Badge variant="info">Cần thêm thông tin</Badge>}
                    {m.reply?.refusal && (
                      <Badge variant={m.reply.refusal.kind === 'no_data' ? 'info' : 'warning'}>
                        {REFUSAL_LABEL[m.reply.refusal.kind] ?? m.reply.refusal.kind}
                        {m.reply.refusal.code ? ` (${m.reply.refusal.code})` : ''}
                      </Badge>
                    )}
                  </div>
                </div>
                {m.reply?.unverified_numbers.length ? (
                  <p className="text-xs text-amber-700 dark:text-amber-300">
                    Các số sau không có trong dữ liệu tra cứu, hãy kiểm tra lại: {m.reply.unverified_numbers.join(', ')}
                  </p>
                ) : null}
                {m.reply?.tool_results.map((r, i) => <ToolResultCard key={`${r.tool}-${i}`} result={r} onOpenDraft={caps.writing_enabled ? openInStudio : undefined} />)}
                {m.reply?.rejected_calls.map((r, i) => (
                  <p key={`${r.tool}-${i}`} className="rounded-md bg-muted/50 px-3 py-2 text-xs text-muted-foreground">Không thực hiện “{r.tool}”: {r.reason}</p>
                ))}
                {m.reply?.pending_actions.map((a) => (
                  <PendingActionCard key={a.id} action={a} onBusy={(b) => setStatus(b ? 'executing' : 'idle')} />
                ))}
                {m.reply && Object.keys(m.reply.refs).length > 0 && (
                  <details className="text-[11px] text-muted-foreground">
                    <summary className="cursor-pointer">Mã tham chiếu trong câu trả lời</summary>
                    <ul className="mt-1 grid gap-0.5 sm:grid-cols-2">
                      {Object.entries(m.reply.refs).map(([code, label]) => <li key={code}><span className="font-mono">{code}</span>: {label}</li>)}
                    </ul>
                  </details>
                )}
                {m.reply?.follow_up.length ? (
                  <div className="flex flex-wrap gap-2">
                    {m.reply.follow_up.map((f) => (
                      <button key={f} type="button" onClick={() => setDraft(f)} className="rounded-full border px-3 py-1 text-xs hover:bg-muted">{f}</button>
                    ))}
                  </div>
                ) : null}
              </article>
            ),
          )}
          <div ref={endRef} />
        </div>

        <form
          className="space-y-2 border-t p-3"
          onSubmit={(e) => { e.preventDefault(); void send(draft); }}
          aria-label="Gửi câu hỏi"
        >
          {askError && <p role="alert" className="text-xs text-rose-700 dark:text-rose-300">{askError}</p>}
          <Textarea
            id="copilot-input"
            aria-label="Câu hỏi cho trợ lý"
            rows={2}
            maxLength={2000}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault();
                void send(draft);
              }
            }}
            placeholder="Nhập câu hỏi… (Enter để gửi, Shift+Enter xuống dòng)"
          />
          <div className="flex flex-wrap items-start justify-between gap-2">
            <MicControl caps={caps} onText={appendVoice} onState={setMicState} stopSignal={stopSignal} />
            <Button type="submit" className="gap-1.5" disabled={!draft.trim() || status === 'thinking' || micState === 'listening'}>
              <Send className="h-4 w-4" aria-hidden />Gửi
            </Button>
          </div>
          <p className="text-[11px] text-muted-foreground">Lời nói được chép vào ô nhập để bạn sửa; trợ lý chỉ nhận khi bạn bấm Gửi. Âm thanh không được lưu.</p>
        </form>
      </section>

      <aside className={cn('space-y-4', !showHistory && 'hidden xl:block')} aria-label="Lịch sử và cài đặt">
        <section className="rounded-lg border bg-card p-3">
          <h2 className="mb-2 text-sm font-semibold">Cuộc trò chuyện gần đây</h2>
          {history.length === 0 ? (
            <p className="text-xs text-muted-foreground">Chưa có. Cuộc trò chuyện được giữ tạm trong 30 phút.</p>
          ) : (
            <ul className="space-y-1">
              {history.map((c) => (
                <li key={c.id} className={cn('flex items-center gap-1 rounded-md', c.id === conversationId && 'bg-muted')}>
                  <button type="button" onClick={() => void restore(c.id)} className="min-w-0 flex-1 px-2 py-1.5 text-left">
                    <span className="block truncate text-xs font-medium">{c.title || 'Cuộc trò chuyện'}</span>
                    <span className="block text-[11px] text-muted-foreground">{c.turns} lượt · {formatVnDateTime(c.updated_at)}</span>
                  </button>
                  <Button type="button" variant="ghost" size="icon" className="h-7 w-7" onClick={() => void removeConversation(c.id)} aria-label={`Xoá cuộc trò chuyện ${c.title}`}>
                    <Trash2 className="h-3.5 w-3.5" aria-hidden />
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="space-y-3 rounded-lg border bg-card p-3" aria-labelledby="tts-settings">
          <h2 id="tts-settings" className="flex items-center gap-1.5 text-sm font-semibold"><Settings2 className="h-4 w-4" aria-hidden />Đọc câu trả lời</h2>
          {!tts.supported ? (
            <p className="text-xs text-muted-foreground">Trình duyệt này không hỗ trợ đọc văn bản. Câu trả lời vẫn hiển thị đầy đủ.</p>
          ) : (
            <>
              <label className="flex items-center gap-2 text-xs">
                <input
                  type="checkbox"
                  checked={autoRead}
                  onChange={(e) => { setAutoRead(e.target.checked); localStorage.setItem(AUTO_READ_KEY, e.target.checked ? '1' : '0'); }}
                />
                Tự đọc khi tôi hỏi bằng giọng nói
              </label>
              <div className="space-y-1">
                <label htmlFor="tts-lang" className="block text-xs font-medium">Ngôn ngữ đọc</label>
                <select id="tts-lang" className="h-8 w-full rounded-md border border-input bg-background px-2 text-xs" value={tts.settings.lang}
                  onChange={(e) => tts.setSettings({ ...tts.settings, lang: e.target.value as 'auto' | TtsLang, voiceId: null })}>
                  <option value="auto">Tự nhận biết</option>
                  <option value="vi-VN">Tiếng Việt</option>
                  <option value="en-US">English</option>
                  <option value="ko-KR">한국어</option>
                </select>
              </div>
              <div className="space-y-1">
                <label htmlFor="tts-voice" className="block text-xs font-medium">Giọng đọc</label>
                <select id="tts-voice" className="h-8 w-full rounded-md border border-input bg-background px-2 text-xs" value={tts.settings.voiceId ?? ''}
                  onChange={(e) => tts.setSettings({ ...tts.settings, voiceId: e.target.value || null })}>
                  <option value="">Mặc định theo ngôn ngữ</option>
                  {tts.voices
                    .filter((v) => tts.settings.lang === 'auto' || v.lang.toLowerCase().startsWith(tts.settings.lang.slice(0, 2)))
                    .map((v) => <option key={v.id} value={v.id}>{v.name} ({v.lang})</option>)}
                </select>
              </div>
              <div className="space-y-1">
                <label htmlFor="tts-rate" className="block text-xs font-medium">Tốc độ: {tts.settings.rate.toFixed(1)}×</label>
                <input id="tts-rate" type="range" min={RATE_MIN} max={RATE_MAX} step={0.1} value={tts.settings.rate} className="w-full"
                  onChange={(e) => tts.setSettings({ ...tts.settings, rate: Number(e.target.value) })} />
              </div>
              {tts.error && <p className="text-xs text-rose-700 dark:text-rose-300">{tts.error}</p>}
            </>
          )}
        </section>
      </aside>
    </div>
  );

  return (
    <div className="space-y-4">
      <PageHeader
        title="Trợ lý AI đa năng"
        description={
          staffTools
            ? 'Hỏi đáp dữ liệu vận hành, đọc tài liệu và soạn văn bản. Nói hoặc gõ; mọi thao tác ghi dữ liệu đều cần bạn xác nhận.'
            : 'Hỏi đáp về dữ liệu của bạn bằng giọng nói hoặc văn bản.'
        }
      />
      {!caps.ai_enabled && (
        <p role="status" className="rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-800 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200">
          Dịch vụ AI đang tắt. Bạn vẫn xem được lịch sử, nhưng câu hỏi mới sẽ không được trả lời cho đến khi quản trị viên bật lại.
        </p>
      )}
      {staffTools ? (
        <Tabs value={tab} onValueChange={setTab}>
          <TabsList>
            <TabsTrigger value="chat">Trò chuyện</TabsTrigger>
            {caps.documents.enabled && <TabsTrigger value="documents">Tài liệu</TabsTrigger>}
            {caps.writing_enabled && <TabsTrigger value="writing">Soạn thảo</TabsTrigger>}
          </TabsList>
          <TabsContent value="chat" className="mt-4">{chat}</TabsContent>
          {caps.documents.enabled && (
            <TabsContent value="documents" className="mt-4">
              <div className="mb-3"><StatusPill status={shownStatus} /></div>
              <DocumentsPanel caps={caps} onStatus={panelStatus} registerStop={registerStop} />
            </TabsContent>
          )}
          {caps.writing_enabled && (
            <TabsContent value="writing" className="mt-4">
              <div className="mb-3 flex items-center gap-3">
                <StatusPill status={shownStatus} />
                {canStop && <Button type="button" variant="outline" size="sm" className="gap-1.5" onClick={stopAll}><Square className="h-3.5 w-3.5" aria-hidden />Dừng</Button>}
              </div>
              <WritingStudio
                initialDraft={studioDraft}
                onStatus={panelStatus}
                registerStop={registerStop}
                micSlot={(append) => <MicControl caps={caps} onText={append} onState={setMicState} stopSignal={stopSignal} compact />}
              />
            </TabsContent>
          )}
        </Tabs>
      ) : (
        chat
      )}
    </div>
  );
};

export default CopilotPage;
