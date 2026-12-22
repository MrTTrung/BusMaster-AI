import React, { useEffect, useRef, useState } from 'react';
import { AlertTriangle, Bot, Loader2, RotateCcw, Send, User } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';
import { cn } from '@/lib/utils';

/**
 * Conversation panel for AI booking (TASK 20). Presentational only: the page
 * owns the messages and decides what a turn does. Nothing here writes data.
 */

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  tone?: 'normal' | 'error';
  /** Short clarification questions the user can tap to start an answer. */
  questions?: string[];
  warnings?: string[];
}

interface BookingChatProps {
  title: string;
  messages: ChatMessage[];
  busy: boolean;
  onSend: (text: string) => void;
  suggestions?: string[];
  placeholder?: string;
  /** When set, input is disabled and this is shown instead. */
  disabledReason?: React.ReactNode;
  /** Shown on an error message when sending the same text again can help. */
  onRetry?: () => void;
  onReset?: () => void;
  maxLength?: number;
  className?: string;
}

let counter = 0;
export const chatId = () => `m${Date.now().toString(36)}${(counter++).toString(36)}`;

export const BookingChat: React.FC<BookingChatProps> = ({
  title, messages, busy, onSend, suggestions = [], placeholder, disabledReason, onRetry, onReset,
  maxLength = 2000, className,
}) => {
  const [text, setText] = useState('');
  const [hint, setHint] = useState<string | null>(null);
  const logRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const disabled = Boolean(disabledReason);

  useEffect(() => {
    const el = logRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages.length, busy]);

  const send = (value: string) => {
    const trimmed = value.trim();
    if (!trimmed || busy || disabled) return;
    onSend(trimmed);
    setText('');
    setHint(null);
  };

  const lastId = messages[messages.length - 1]?.id;

  return (
    <section aria-label={title} className={cn('flex flex-col rounded-xl border bg-card', className)}>
      <header className="flex items-center justify-between gap-2 border-b px-4 py-3">
        <div className="flex items-center gap-2">
          <Bot className="h-4 w-4 text-primary" aria-hidden />
          <h2 className="text-sm font-semibold text-foreground">{title}</h2>
        </div>
        {onReset && messages.length > 0 && (
          <Button type="button" variant="ghost" size="sm" className="h-7 text-xs" onClick={onReset} disabled={busy}>
            Bắt đầu lại
          </Button>
        )}
      </header>

      <div ref={logRef} role="log" aria-live="polite" aria-busy={busy} className="flex-1 space-y-3 overflow-y-auto px-4 py-4 min-h-[220px] max-h-[460px]">
        {messages.length === 0 && !busy && (
          <p className="text-xs text-muted-foreground">
            Mô tả chuyến đi bằng lời của bạn: điểm đón, điểm đến, ngày giờ, số khách, loại xe. Trợ lý sẽ điền vào biểu mẫu và hỏi lại thông tin còn thiếu.
          </p>
        )}
        {messages.map((m) => (
          <div key={m.id} className={cn('flex gap-2', m.role === 'user' && 'flex-row-reverse')}>
            <span className={cn('mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full',
              m.role === 'user' ? 'bg-primary text-primary-foreground' : 'bg-muted text-foreground')} aria-hidden>
              {m.role === 'user' ? <User className="h-3.5 w-3.5" /> : <Bot className="h-3.5 w-3.5" />}
            </span>
            <div className={cn('max-w-[85%] space-y-2 rounded-lg px-3 py-2 text-sm',
              m.role === 'user' ? 'bg-primary/10 text-foreground' : 'bg-muted/60 text-foreground',
              m.tone === 'error' && 'border border-rose-200 bg-rose-50 text-rose-900 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-200')}>
              <span className="sr-only">{m.role === 'user' ? 'Bạn: ' : 'Trợ lý: '}</span>
              <p className="whitespace-pre-line">{m.text}</p>
              {m.warnings && m.warnings.length > 0 && (
                <ul className="space-y-1 text-xs text-amber-800 dark:text-amber-300">
                  {m.warnings.map((w) => (
                    <li key={w} className="flex gap-1.5"><AlertTriangle className="mt-0.5 h-3 w-3 shrink-0" aria-hidden />{w}</li>
                  ))}
                </ul>
              )}
              {m.questions && m.questions.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {m.questions.map((q) => (
                    <button key={q} type="button" disabled={disabled || busy}
                      onClick={() => { setHint(q); inputRef.current?.focus(); }}
                      className="rounded-full border bg-background px-2.5 py-1 text-left text-xs text-muted-foreground hover:bg-accent disabled:opacity-50">
                      {q}
                    </button>
                  ))}
                </div>
              )}
              {m.tone === 'error' && onRetry && m.id === lastId && (
                <Button type="button" size="sm" variant="outline" className="h-7 gap-1 text-xs" onClick={onRetry} disabled={busy}>
                  <RotateCcw className="h-3 w-3" aria-hidden /> Thử lại
                </Button>
              )}
            </div>
          </div>
        ))}
        {busy && (
          <div className="flex items-center gap-2 text-xs text-muted-foreground" role="status">
            <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden /> Trợ lý đang đọc yêu cầu…
          </div>
        )}
      </div>

      {suggestions.length > 0 && messages.length === 0 && !disabled && (
        <div className="flex flex-wrap gap-1.5 border-t px-4 py-2">
          {suggestions.map((s) => (
            <button key={s} type="button" onClick={() => send(s)} disabled={busy}
              className="rounded-full border px-2.5 py-1 text-left text-xs text-muted-foreground hover:bg-accent disabled:opacity-50">
              {s}
            </button>
          ))}
        </div>
      )}

      <div className="border-t p-3">
        {disabled ? (
          <div className="text-xs text-muted-foreground">{disabledReason}</div>
        ) : (
          <form className="flex items-end gap-2" onSubmit={(e) => { e.preventDefault(); send(text); }}>
            <label htmlFor="booking-chat-input" className="sr-only">Tin nhắn cho trợ lý</label>
            <Textarea
              id="booking-chat-input"
              ref={inputRef}
              rows={2}
              value={text}
              maxLength={maxLength}
              placeholder={hint ? `Trả lời: ${hint}` : (placeholder ?? 'Nhập yêu cầu, Enter để gửi')}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  send(text);
                }
              }}
              className="min-h-[44px] resize-none text-sm"
            />
            <Button type="submit" size="icon" disabled={busy || !text.trim()} aria-label="Gửi tin nhắn">
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
            </Button>
          </form>
        )}
      </div>
    </section>
  );
};
