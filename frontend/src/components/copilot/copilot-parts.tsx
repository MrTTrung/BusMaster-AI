import React, { useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle, CheckCircle2, ClipboardCheck, Copy, Database, ExternalLink, FileText, Loader2, Mic, Pause,
  PenLine, Play, ShieldCheck, Square, Volume2, XCircle,
} from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { ApiError, getErrorMessage } from '@/lib/api-client';
import { cn } from '@/lib/utils';
import { formatVnDateTime } from '@/services/ai';
import { copilotApi, type ActionResult, type CopilotToolResult, type PendingAction, type WritingResponse } from '@/services/ai-copilot';
import type { SpeechOutput } from '@/lib/voice/use-speech';

export type CopilotStatus = 'idle' | 'listening' | 'paused' | 'transcribing' | 'thinking' | 'speaking' | 'reading' | 'executing';

const STATUS: Record<CopilotStatus, { label: string; tone: string }> = {
  idle: { label: 'Sẵn sàng', tone: 'text-muted-foreground' },
  listening: { label: 'Đang nghe', tone: 'text-rose-600 dark:text-rose-400' },
  paused: { label: 'Đã tạm dừng ghi âm', tone: 'text-amber-600 dark:text-amber-400' },
  transcribing: { label: 'Đang chép lời', tone: 'text-primary' },
  thinking: { label: 'Đang xử lý', tone: 'text-primary' },
  speaking: { label: 'Đang đọc câu trả lời', tone: 'text-teal-700 dark:text-teal-300' },
  reading: { label: 'Đang đọc tài liệu', tone: 'text-primary' },
  executing: { label: 'Đang thực hiện thao tác', tone: 'text-primary' },
};

export const StatusPill: React.FC<{ status: CopilotStatus; detail?: string }> = ({ status, detail }) => {
  const s = STATUS[status];
  const busy = status !== 'idle' && status !== 'paused';
  return (
    <p role="status" aria-live="polite" className={cn('flex items-center gap-1.5 text-xs font-medium', s.tone)}>
      {status === 'listening' ? (
        <span className="relative flex h-2 w-2" aria-hidden>
          <span className="absolute inline-flex h-full w-full rounded-full bg-rose-500 opacity-60 motion-safe:animate-ping" />
          <span className="relative inline-flex h-2 w-2 rounded-full bg-rose-500" />
        </span>
      ) : busy ? (
        <Loader2 className="h-3.5 w-3.5 motion-safe:animate-spin" aria-hidden />
      ) : (
        <span className="h-2 w-2 rounded-full bg-emerald-500" aria-hidden />
      )}
      {s.label}
      {detail ? <span className="font-normal text-muted-foreground">· {detail}</span> : null}
    </p>
  );
};

const KIND_LABEL: Record<CopilotToolResult['kind'], { label: string; variant: 'info' | 'secondary' | 'warning' }> = {
  READ: { label: 'Tra cứu', variant: 'info' },
  PREPARE: { label: 'Chuẩn bị', variant: 'secondary' },
  WRITE: { label: 'Ghi dữ liệu', variant: 'warning' },
};

export const DraftView: React.FC<{ draft: WritingResponse; onOpen?: (d: WritingResponse) => void }> = ({ draft, onOpen }) => {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(draft.title ? `${draft.title}\n\n${draft.content}` : draft.content);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      setCopied(false);
    }
  };
  return (
    <div className="space-y-2">
      {draft.title && <p className="text-sm font-semibold">{draft.title}</p>}
      <pre className="whitespace-pre-wrap rounded-md border bg-muted/40 p-3 font-sans text-sm leading-relaxed">{draft.content}</pre>
      {draft.placeholders.length > 0 && (
        <p className="text-xs text-muted-foreground">Cần điền: {draft.placeholders.join(', ')}</p>
      )}
      {draft.warnings.map((w) => (
        <p key={w} className="flex gap-1.5 text-xs text-amber-700 dark:text-amber-300"><AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />{w}</p>
      ))}
      <div className="flex flex-wrap gap-2">
        <Button type="button" size="sm" variant="outline" className="gap-1.5" onClick={() => void copy()}>
          {copied ? <ClipboardCheck className="h-3.5 w-3.5" aria-hidden /> : <Copy className="h-3.5 w-3.5" aria-hidden />}
          {copied ? 'Đã sao chép' : 'Sao chép'}
        </Button>
        {onOpen && (
          <Button type="button" size="sm" variant="outline" className="gap-1.5" onClick={() => onOpen(draft)}>
            <PenLine className="h-3.5 w-3.5" aria-hidden /> Sửa trong Soạn thảo
          </Button>
        )}
      </div>
    </div>
  );
};

export const ToolResultCard: React.FC<{ result: CopilotToolResult; onOpenDraft?: (d: WritingResponse) => void }> = ({ result, onOpenDraft }) => {
  const kind = KIND_LABEL[result.kind];
  return (
    <section className="rounded-lg border bg-background" aria-label={result.title}>
      <header className="flex flex-wrap items-center justify-between gap-2 border-b px-3 py-2">
        <div className="flex min-w-0 items-center gap-2">
          {result.ok ? <Database className="h-4 w-4 shrink-0 text-muted-foreground" aria-hidden /> : <XCircle className="h-4 w-4 shrink-0 text-rose-600" aria-hidden />}
          <p className="truncate text-sm font-medium">{result.title}</p>
          <Badge variant={kind.variant}>{kind.label}</Badge>
        </div>
        {result.link && (
          <Link to={result.link} className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline">
            Mở màn hình <ExternalLink className="h-3 w-3" aria-hidden />
          </Link>
        )}
      </header>
      <div className="space-y-2 px-3 py-2">
        <p className={cn('text-xs', result.ok ? 'text-muted-foreground' : 'text-rose-700 dark:text-rose-300')}>
          {result.ok ? `Nguồn: dữ liệu hệ thống · ${result.summary}` : result.error}
        </p>
        {result.columns.length > 0 && result.rows.length > 0 && (
          <div className="max-h-72 overflow-auto rounded-md border">
            <table className="w-full min-w-[480px] text-left text-xs">
              <thead className="sticky top-0 bg-muted text-muted-foreground">
                <tr>{result.columns.map((c) => <th key={c} scope="col" className="px-2 py-1.5 font-medium">{c}</th>)}</tr>
              </thead>
              <tbody>
                {result.rows.map((row, i) => (
                  <tr key={i} className="border-t">
                    {row.map((cell, j) => <td key={j} className={cn('px-2 py-1.5 align-top', j === 0 && 'whitespace-nowrap font-mono')}>{cell}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {result.ok && result.columns.length > 0 && result.rows.length === 0 && (
          <p className="text-xs text-muted-foreground">Không có bản ghi phù hợp.</p>
        )}
        {result.draft && <DraftView draft={result.draft} onOpen={onOpenDraft} />}
        {result.notes.length > 0 && (
          <ul className="space-y-0.5 text-[11px] text-muted-foreground">
            {result.notes.map((n) => <li key={n}>• {n}</li>)}
          </ul>
        )}
      </div>
    </section>
  );
};

type ActionState = { phase: 'pending' | 'confirming' | 'done' | 'failed' | 'cancelled'; result?: ActionResult; error?: string };

export const PendingActionCard: React.FC<{ action: PendingAction; onBusy: (busy: boolean) => void }> = ({ action, onBusy }) => {
  const [state, setState] = useState<ActionState>({ phase: 'pending' });
  const [open, setOpen] = useState(false);
  const busyRef = useRef(false);

  const confirm = async () => {
    if (busyRef.current) return; // double click: one request
    busyRef.current = true;
    setState({ phase: 'confirming' });
    onBusy(true);
    try {
      const result = await copilotApi.confirmAction(action.id);
      setState({ phase: 'done', result });
      setOpen(false);
    } catch (err: unknown) {
      // TASK 26 (ISSUE-04): previews live in server memory; after a restart or
      // expiry the server no longer has it (404/410) and nothing was written.
      const gone = err instanceof ApiError && (err.status === 404 || err.status === 410);
      setState({
        phase: 'failed',
        error: gone
          ? 'Bản xem trước này không còn trên máy chủ (đã hết hạn hoặc máy chủ vừa khởi động lại). Chưa có dữ liệu nào được ghi. Vui lòng yêu cầu lại để tạo bản xem trước mới.'
          : getErrorMessage(err, 'Không thực hiện được thao tác.'),
      });
      setOpen(false);
    } finally {
      busyRef.current = false;
      onBusy(false);
    }
  };

  const cancel = async () => {
    try {
      await copilotApi.cancelAction(action.id);
      setState({ phase: 'cancelled' });
    } catch (err: unknown) {
      setState({ phase: 'failed', error: getErrorMessage(err, 'Không huỷ được thao tác.') });
    }
  };

  const done = state.phase === 'done' && state.result;
  return (
    <section
      className={cn('rounded-lg border-2 bg-background', done ? 'border-emerald-300 dark:border-emerald-800' : 'border-amber-300 dark:border-amber-800')}
      aria-label={`Thao tác chờ xác nhận: ${action.title}`}
    >
      <header className="flex flex-wrap items-center justify-between gap-2 border-b px-3 py-2">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-amber-600" aria-hidden />
          <p className="text-sm font-semibold">{action.title}</p>
        </div>
        <Badge variant={done ? 'success' : state.phase === 'cancelled' ? 'secondary' : state.phase === 'failed' ? 'danger' : 'warning'}>
          {done ? 'Đã thực hiện' : state.phase === 'cancelled' ? 'Đã huỷ' : state.phase === 'failed' ? 'Không thực hiện được' : 'Chờ bạn xác nhận'}
        </Badge>
      </header>
      <div className="space-y-3 px-3 py-3 text-sm">
        <dl className="grid grid-cols-[minmax(90px,auto)_1fr] gap-x-3 gap-y-1 text-xs">
          {action.fields.map(([k, v]) => (
            <React.Fragment key={k}><dt className="text-muted-foreground">{k}</dt><dd className="break-words">{v}</dd></React.Fragment>
          ))}
        </dl>
        <div>
          <p className="text-xs font-medium">Tác động</p>
          <ul className="mt-1 space-y-0.5 text-xs text-muted-foreground">{action.impact.map((i) => <li key={i}>• {i}</li>)}</ul>
        </div>
        {action.warnings.map((w) => (
          <p key={w} className="flex gap-1.5 rounded-md bg-amber-50 p-2 text-xs text-amber-800 dark:bg-amber-950/40 dark:text-amber-200">
            <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />{w}
          </p>
        ))}
        {done && state.result && (
          <div className="rounded-md bg-emerald-50 p-2 text-xs text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200">
            <p className="flex items-center gap-1.5 font-medium"><CheckCircle2 className="h-3.5 w-3.5" aria-hidden />{state.result.message}</p>
            <dl className="mt-1 grid grid-cols-[auto_1fr] gap-x-3">
              {state.result.record.map(([k, v]) => <React.Fragment key={k}><dt>{k}</dt><dd>{v}</dd></React.Fragment>)}
            </dl>
            {state.result.link && <Link to={state.result.link} className="mt-1 inline-flex items-center gap-1 font-medium underline">Xem trên màn hình nghiệp vụ <ExternalLink className="h-3 w-3" aria-hidden /></Link>}
          </div>
        )}
        {state.phase === 'failed' && <p className="text-xs text-rose-700 dark:text-rose-300">{state.error}</p>}
        {(state.phase === 'pending' || state.phase === 'confirming') && (
          <div className="flex flex-wrap items-center gap-2">
            <Button type="button" size="sm" onClick={() => setOpen(true)} disabled={state.phase === 'confirming'}>Xem lại và xác nhận</Button>
            <Button type="button" size="sm" variant="outline" onClick={() => void cancel()} disabled={state.phase === 'confirming'}>Bỏ qua</Button>
            <span className="text-[11px] text-muted-foreground">Hết hạn lúc {formatVnDateTime(action.expires_at)}</span>
          </div>
        )}
      </div>
      <Dialog open={open} onOpenChange={(v) => state.phase !== 'confirming' && setOpen(v)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Xác nhận: {action.title}</DialogTitle>
            <DialogDescription>Dữ liệu chỉ được ghi khi bạn bấm “Xác nhận ghi dữ liệu”. Hệ thống sẽ kiểm tra lại quyền và dữ liệu trước khi ghi.</DialogDescription>
          </DialogHeader>
          <dl className="grid grid-cols-[minmax(90px,auto)_1fr] gap-x-3 gap-y-1 text-sm">
            {action.fields.map(([k, v]) => <React.Fragment key={k}><dt className="text-muted-foreground">{k}</dt><dd className="break-words">{v}</dd></React.Fragment>)}
          </dl>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => setOpen(false)} disabled={state.phase === 'confirming'}>Quay lại</Button>
            <Button type="button" onClick={() => void confirm()} isLoading={state.phase === 'confirming'}>Xác nhận ghi dữ liệu</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </section>
  );
};

/** Read / pause / resume / stop for one answer. */
export const SpeakControls: React.FC<{ id: string; text: string; tts: SpeechOutput }> = ({ id, text, tts }) => {
  if (!tts.supported) return null;
  const active = tts.speakingId === id;
  if (!active) {
    return (
      <Button type="button" variant="ghost" size="sm" className="h-7 gap-1 px-2 text-xs" onClick={() => tts.speak(id, text)} aria-label="Đọc câu trả lời">
        <Volume2 className="h-3.5 w-3.5" aria-hidden /> Đọc
      </Button>
    );
  }
  return (
    <div className="flex items-center gap-1" role="group" aria-label="Điều khiển đọc">
      {tts.state === 'paused' ? (
        <Button type="button" variant="ghost" size="sm" className="h-7 gap-1 px-2 text-xs" onClick={tts.resume}><Play className="h-3.5 w-3.5" aria-hidden /> Tiếp tục</Button>
      ) : (
        <Button type="button" variant="ghost" size="sm" className="h-7 gap-1 px-2 text-xs" onClick={tts.pause}><Pause className="h-3.5 w-3.5" aria-hidden /> Tạm dừng</Button>
      )}
      <Button type="button" variant="ghost" size="sm" className="h-7 gap-1 px-2 text-xs" onClick={tts.stop}><Square className="h-3.5 w-3.5" aria-hidden /> Dừng</Button>
    </div>
  );
};

/** Plain text with code chips (DH-01…) explained on hover. */
export const AnswerText: React.FC<{ text: string; refs: Record<string, string> }> = ({ text, refs }) => {
  const parts = text.split(/(\b(?:DH|CH|TX|XE|TL)-\d{2,3}\b)/g);
  return (
    <p className="whitespace-pre-wrap text-sm leading-relaxed">
      {parts.map((part, i) =>
        refs[part] ? (
          <abbr key={i} title={refs[part]} className="rounded bg-muted px-1 font-mono text-[12px] no-underline">{part}</abbr>
        ) : (
          <React.Fragment key={i}>{part}</React.Fragment>
        ),
      )}
    </p>
  );
};

export const SourceIcon: React.FC<{ via?: 'voice' | 'text' }> = ({ via }) =>
  via === 'voice' ? <Mic className="h-3 w-3" aria-label="Nhập bằng giọng nói" /> : <FileText className="h-3 w-3" aria-hidden />;
