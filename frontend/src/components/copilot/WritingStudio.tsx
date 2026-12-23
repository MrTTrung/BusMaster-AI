import React, { useEffect, useRef, useState } from 'react';
import { AlertTriangle, Copy, Download } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Select } from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import { getErrorMessage } from '@/lib/api-client';
import { copilotApi, WRITING_TASKS, type WritingRequest, type WritingResponse, type WritingTask } from '@/services/ai-copilot';

const Field: React.FC<React.ComponentProps<typeof Input> & { label: string; id: string }> = ({ label, id, ...props }) => (
  <div className="space-y-1">
    <label htmlFor={id} className="block text-xs font-medium text-foreground">{label}</label>
    <Input id={id} {...props} />
  </div>
);

const download = (name: string, text: string, type: string) => {
  const url = URL.createObjectURL(new Blob([text], { type: `${type};charset=utf-8` }));
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
};

export const WritingStudio: React.FC<{
  initialDraft: WritingResponse | null;
  onStatus: (s: 'idle' | 'thinking') => void;
  registerStop: (stop: (() => void) | null) => void;
  micSlot?: (append: (text: string) => void) => React.ReactNode;
}> = ({ initialDraft, onStatus, registerStop, micSlot }) => {
  const [req, setReq] = useState<WritingRequest>({ task: 'email', text: '', target_language: 'vi', tone: 'formal' });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<WritingResponse | null>(initialDraft);
  const [title, setTitle] = useState(initialDraft?.title ?? '');
  const [content, setContent] = useState(initialDraft?.content ?? '');
  const [copied, setCopied] = useState(false);
  const busyRef = useRef(false);

  useEffect(() => {
    if (!initialDraft) return;
    setResult(initialDraft);
    setTitle(initialDraft.title);
    setContent(initialDraft.content);
  }, [initialDraft]);

  const set = <K extends keyof WritingRequest>(key: K, value: WritingRequest[K]) => setReq((r) => ({ ...r, [key]: value }));

  const run = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busyRef.current || !req.text.trim()) return;
    busyRef.current = true;
    const controller = new AbortController();
    registerStop(() => controller.abort());
    setBusy(true);
    setError(null);
    onStatus('thinking');
    try {
      const res = await copilotApi.write(
        { ...req, text: req.text.trim(), instructions: req.instructions?.trim() || undefined, audience: req.audience?.trim() || undefined },
        controller.signal,
      );
      setResult(res);
      setTitle(res.title);
      setContent(res.content);
    } catch (err: unknown) {
      if (!controller.signal.aborted) setError(getErrorMessage(err, 'Không soạn được văn bản.'));
    } finally {
      busyRef.current = false;
      setBusy(false);
      onStatus('idle');
      registerStop(null);
    }
  };

  const full = title ? `${title}\n\n${content}` : content;
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(full);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      setError('Trình duyệt không cho phép sao chép. Hãy chọn văn bản và sao chép thủ công.');
    }
  };

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <form onSubmit={(e) => void run(e)} className="space-y-3" aria-labelledby="writing-title">
        <h2 id="writing-title" className="text-sm font-semibold">Yêu cầu soạn thảo</h2>
        <div className="grid gap-3 sm:grid-cols-3">
          <Select id="w-task" label="Loại văn bản" value={req.task} onChange={(e) => set('task', e.target.value as WritingTask)}>
            {WRITING_TASKS.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
          </Select>
          <Select id="w-lang" label="Ngôn ngữ" value={req.target_language} onChange={(e) => set('target_language', e.target.value as WritingRequest['target_language'])}>
            <option value="vi">Tiếng Việt</option>
            <option value="en">English</option>
            <option value="ko">한국어</option>
          </Select>
          <Select id="w-tone" label="Giọng văn" value={req.tone} onChange={(e) => set('tone', e.target.value as WritingRequest['tone'])}>
            <option value="formal">Trang trọng</option>
            <option value="friendly">Thân thiện</option>
            <option value="neutral">Trung tính</option>
          </Select>
        </div>
        <Textarea
          id="w-text"
          label="Nội dung hoặc ý chính"
          rows={7}
          maxLength={8000}
          value={req.text}
          onChange={(e) => set('text', e.target.value)}
          placeholder="Ví dụ: Thông báo cho khách tuyến Hà Nội – Hạ Long ngày 12/5 rằng xe khởi hành muộn 30 phút do bảo dưỡng."
        />
        {micSlot?.((text) => setReq((r) => ({ ...r, text: r.text ? `${r.text.trimEnd()} ${text}` : text })))}
        <div className="grid gap-3 sm:grid-cols-2">
          <Field id="w-aud" label="Người nhận (tuỳ chọn)" value={req.audience ?? ''} maxLength={120} onChange={(e) => set('audience', e.target.value)} />
          <Field id="w-ins" label="Yêu cầu thêm (tuỳ chọn)" value={req.instructions ?? ''} maxLength={1000} onChange={(e) => set('instructions', e.target.value)} />
        </div>
        <p className="text-[11px] text-muted-foreground">
          Email và số điện thoại được thay bằng mã tạm trước khi gửi cho AI và khôi phục trong bản nháp. AI không gửi văn bản đi đâu cả.
        </p>
        {error && <p role="alert" className="text-sm text-rose-700 dark:text-rose-300">{error}</p>}
        <Button type="submit" isLoading={busy} disabled={!req.text.trim()}>Soạn bản nháp</Button>
      </form>

      <section aria-labelledby="draft-title" className="space-y-3">
        <h2 id="draft-title" className="text-sm font-semibold">Bản nháp (có thể chỉnh sửa)</h2>
        {!result ? (
          <p className="rounded-md border border-dashed p-6 text-center text-xs text-muted-foreground">Bản nháp sẽ hiện ở đây.</p>
        ) : (
          <>
            <Field id="d-title" label="Tiêu đề" value={title} onChange={(e) => setTitle(e.target.value)} />
            <Textarea id="d-content" label="Nội dung" rows={12} value={content} onChange={(e) => setContent(e.target.value)} />
            {result.placeholders.length > 0 && <p className="text-xs text-muted-foreground">Cần điền trước khi dùng: {result.placeholders.join(', ')}</p>}
            {[...result.warnings, ...(result.unverified_numbers.length ? [`Số chưa có trong nội dung gốc: ${result.unverified_numbers.join(', ')}`] : [])].map((w) => (
              <p key={w} className="flex gap-1.5 text-xs text-amber-700 dark:text-amber-300"><AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />{w}</p>
            ))}
            {result.notes.length > 0 && <ul className="text-[11px] text-muted-foreground">{result.notes.map((n) => <li key={n}>• {n}</li>)}</ul>}
            <div className="flex flex-wrap gap-2">
              <Button type="button" variant="outline" size="sm" className="gap-1.5" onClick={() => void copy()}><Copy className="h-3.5 w-3.5" aria-hidden />{copied ? 'Đã sao chép' : 'Sao chép'}</Button>
              <Button type="button" variant="outline" size="sm" className="gap-1.5" onClick={() => download('ban-nhap.txt', full, 'text/plain')}><Download className="h-3.5 w-3.5" aria-hidden />Tải .txt</Button>
              <Button type="button" variant="outline" size="sm" className="gap-1.5" onClick={() => download('ban-nhap.md', title ? `# ${title}\n\n${content}` : content, 'text/markdown')}><Download className="h-3.5 w-3.5" aria-hidden />Tải .md</Button>
            </div>
          </>
        )}
      </section>
    </div>
  );
};
