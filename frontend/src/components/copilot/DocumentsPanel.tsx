import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AlertTriangle, CheckCircle2, FileUp, Search, Trash2 } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Select } from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import { ApiError, getErrorMessage } from '@/lib/api-client';
import { cn } from '@/lib/utils';
import { formatVnDateTime } from '@/services/ai';
import {
  copilotApi, DOCUMENT_TASKS, formatBytes, isPiiReview,
  type CopilotCapabilities, type PiiReviewRequired, type DocumentAnswer, type DocumentInfo, type DocumentSearchHit, type DocumentTask,
} from '@/services/ai-copilot';

const KIND_LABEL: Record<string, string> = { pdf: 'PDF', docx: 'Word', xlsx: 'Excel', csv: 'CSV', txt: 'Văn bản', image: 'Ảnh' };

const describe = (d: DocumentInfo): string => {
  const parts = [KIND_LABEL[d.kind] ?? d.kind, formatBytes(d.size)];
  if (d.pages) parts.push(`${d.pages} trang`);
  if (d.sheets.length) parts.push(`${d.sheets.length} sheet`);
  if (d.rows) parts.push(`${d.rows} dòng`);
  if (d.width && d.height) parts.push(`${d.width}×${d.height}px`);
  return parts.join(' · ');
};

export const DocumentsPanel: React.FC<{
  caps: CopilotCapabilities;
  onStatus: (s: 'idle' | 'reading') => void;
  registerStop: (stop: (() => void) | null) => void;
}> = ({ caps, onStatus, registerStop }) => {
  const [docs, setDocs] = useState<DocumentInfo[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [task, setTask] = useState<DocumentTask>('qa');
  const [question, setQuestion] = useState('');
  const [consent, setConsent] = useState(false);
  // TASK 26: phrases the server could not mask; sent only after an explicit second confirmation.
  const [review, setReview] = useState<PiiReviewRequired | null>(null);
  const [reviewOk, setReviewOk] = useState(false);
  const [asking, setAsking] = useState(false);
  const [answer, setAnswer] = useState<DocumentAnswer | null>(null);
  const [query, setQuery] = useState('');
  const [hits, setHits] = useState<DocumentSearchHit[] | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const askRef = useRef(false);

  const load = useCallback(async () => {
    try {
      const res = await copilotApi.documents();
      setDocs(res.items);
      setSelected((cur) => cur.filter((id) => res.items.some((d) => d.id === id)));
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không tải được danh sách tài liệu.'));
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const upload = async (file: File) => {
    setError(null);
    if (file.size > caps.documents.max_bytes) {
      setError(`Tệp lớn hơn giới hạn ${formatBytes(caps.documents.max_bytes)}.`);
      return;
    }
    setUploading(true);
    try {
      const info = await copilotApi.uploadDocument(file);
      setDocs((cur) => [info, ...cur.filter((d) => d.id !== info.id)]);
      setSelected([info.id]);
      setAnswer(null);
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không đọc được tệp.'));
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = '';
    }
  };

  const remove = async (id: string) => {
    try {
      await copilotApi.deleteDocument(id);
      setDocs((cur) => cur.filter((d) => d.id !== id));
      setSelected((cur) => cur.filter((x) => x !== id));
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không xoá được tài liệu.'));
    }
  };

  const toggle = (id: string) =>
    setSelected((cur) => (cur.includes(id) ? cur.filter((x) => x !== id) : [...cur, id].slice(-2)));

  const needTwo = task === 'compare';
  const canAsk = consent && question.trim().length >= 3 && selected.length >= (needTwo ? 2 : 1) && !asking
    && (!review || reviewOk);

  // A new question, task or selection needs a new review.
  useEffect(() => { setReview(null); setReviewOk(false); }, [question, task, selected]);

  const ask = async () => {
    if (askRef.current || !canAsk) return;
    askRef.current = true;
    const controller = new AbortController();
    registerStop(() => controller.abort());
    setAsking(true);
    setError(null);
    onStatus('reading');
    try {
      const res = await copilotApi.askDocuments(
        {
          document_ids: needTwo ? selected.slice(0, 2) : selected.slice(0, 1), question: question.trim(), task, consent,
          ...(review && reviewOk ? { allow_unmasked_personal_data: true } : {}),
        },
        controller.signal,
      );
      setAnswer(res);
      // Consent is per question: ask again before the next one.
      setConsent(false);
      setReview(null);
      setReviewOk(false);
    } catch (err: unknown) {
      if (err instanceof ApiError && err.status === 409 && isPiiReview(err.details)) {
        setAnswer(null);
        setReview(err.details);
        setReviewOk(false);
      } else if (!controller.signal.aborted) {
        setError(getErrorMessage(err, 'Không phân tích được tài liệu.'));
      }
    } finally {
      askRef.current = false;
      setAsking(false);
      onStatus('idle');
      registerStop(null);
    }
  };

  const search = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected[0] || query.trim().length < 2) return;
    try {
      const res = await copilotApi.searchDocument(selected[0], query.trim());
      setHits(res.hits);
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không tìm được trong tài liệu.'));
    }
  };

  const selectedDocs = docs.filter((d) => selected.includes(d.id));
  const hasImage = selectedDocs.some((d) => d.kind === 'image');

  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(260px,340px)_1fr]">
      <section aria-labelledby="docs-title" className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 id="docs-title" className="text-sm font-semibold">Tài liệu tạm thời</h2>
          <span className="text-xs text-muted-foreground">{docs.length}/{caps.documents.max_per_user}</span>
        </div>
        <input
          ref={fileRef}
          type="file"
          className="sr-only"
          id="copilot-file"
          accept={caps.documents.extensions.map((e) => `.${e}`).join(',')}
          onChange={(e) => { const f = e.target.files?.[0]; if (f) void upload(f); }}
        />
        <Button
          type="button"
          variant="outline"
          className="w-full gap-2"
          onClick={() => fileRef.current?.click()}
          isLoading={uploading}
          disabled={docs.length >= caps.documents.max_per_user}
        >
          <FileUp className="h-4 w-4" aria-hidden /> Tải tệp lên
        </Button>
        <p className="text-[11px] leading-relaxed text-muted-foreground">
          {caps.documents.extensions.map((e) => e.toUpperCase()).join(', ')} · tối đa {formatBytes(caps.documents.max_bytes)},
          {' '}{caps.documents.max_pages} trang, {caps.documents.max_rows} dòng. Tệp chỉ lưu trong bộ nhớ máy chủ
          {' '}{Math.round(caps.documents.ttl_seconds / 60)} phút, không ghi vào cơ sở dữ liệu. Macro và mã trong tệp không được chạy.
        </p>
        {docs.length === 0 ? (
          <p className="rounded-md border border-dashed p-4 text-center text-xs text-muted-foreground">Chưa có tài liệu nào.</p>
        ) : (
          <ul className="space-y-2">
            {docs.map((d) => {
              const on = selected.includes(d.id);
              return (
                <li key={d.id} className={cn('rounded-md border p-2', on && 'border-primary ring-1 ring-primary')}>
                  <div className="flex items-start gap-2">
                    <input
                      type="checkbox"
                      id={`doc-${d.id}`}
                      className="mt-1 h-4 w-4"
                      checked={on}
                      onChange={() => toggle(d.id)}
                    />
                    <label htmlFor={`doc-${d.id}`} className="min-w-0 flex-1 cursor-pointer">
                      <span className="block truncate text-sm font-medium">{d.name}</span>
                      <span className="block text-[11px] text-muted-foreground">{describe(d)}</span>
                      <span className="block text-[11px] text-muted-foreground">Tự xoá lúc {formatVnDateTime(d.expires_at)}</span>
                    </label>
                    <Button type="button" variant="ghost" size="icon" className="h-8 w-8" onClick={() => void remove(d.id)} aria-label={`Xoá ${d.name}`}>
                      <Trash2 className="h-4 w-4" aria-hidden />
                    </Button>
                  </div>
                  {d.personal_data_found > 0 && (
                    <p className="mt-1 text-[11px] text-amber-700 dark:text-amber-300">
                      Có {d.personal_data_found} thông tin cá nhân (email, số điện thoại, tên, địa chỉ…) — sẽ được che trước khi gửi cho AI.
                    </p>
                  )}
                  {d.warnings.map((w) => <p key={w} className="mt-1 text-[11px] text-amber-700 dark:text-amber-300">{w}</p>)}
                </li>
              );
            })}
          </ul>
        )}
      </section>

      <section aria-labelledby="docs-ask" className="space-y-4">
        <h2 id="docs-ask" className="text-sm font-semibold">Hỏi về tài liệu đã chọn</h2>
        {error && <p role="alert" className="rounded-md bg-rose-50 p-2 text-sm text-rose-700 dark:bg-rose-950/40 dark:text-rose-300">{error}</p>}
        <div className="grid gap-3 sm:grid-cols-[220px_1fr]">
          <Select id="doc-task" label="Việc cần làm" value={task} onChange={(e) => setTask(e.target.value as DocumentTask)}>
            {DOCUMENT_TASKS.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
          </Select>
          <p className="self-end text-xs text-muted-foreground">
            {selectedDocs.length === 0 ? 'Chọn tài liệu ở danh sách bên trái.' : `Đang chọn: ${selectedDocs.map((d) => d.name).join(' và ')}`}
            {needTwo && selectedDocs.length < 2 ? ' · cần chọn 2 tài liệu để so sánh.' : ''}
          </p>
        </div>
        <Textarea
          id="doc-question"
          label="Câu hỏi"
          rows={3}
          maxLength={1000}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ví dụ: Tổng số chuyến trong tháng 5 là bao nhiêu? Trích dẫn dòng nguồn."
        />
        <label className="flex items-start gap-2 rounded-md border bg-muted/30 p-3 text-xs leading-relaxed">
          <input type="checkbox" className="mt-0.5 h-4 w-4" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
          <span>
            Tôi đồng ý gửi {hasImage ? 'ảnh đã xoá metadata' : 'các đoạn trích liên quan (đã che thông tin cá nhân)'} cho nhà cung cấp AI
            để trả lời câu hỏi này. Nội dung trong tệp chỉ được xem là dữ liệu, không phải chỉ dẫn.
          </span>
        </label>
        {review && (
          <div role="alert" className="space-y-2 rounded-md border border-amber-300 bg-amber-50 p-3 text-xs dark:border-amber-700 dark:bg-amber-950/30">
            <p className="flex gap-1.5 font-medium text-amber-800 dark:text-amber-200">
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
              Chưa gửi gì cho AI. {review.message}
            </p>
            <ul className="list-disc space-y-0.5 pl-5 text-amber-900 dark:text-amber-100">
              {review.phrases.map((p) => <li key={p} className="break-words">{p}</li>)}
              {review.more > 0 && <li>… và {review.more} cụm khác</li>}
            </ul>
            <label className="flex items-start gap-2">
              <input type="checkbox" id="doc-pii-ok" className="mt-0.5 h-4 w-4" checked={reviewOk} onChange={(e) => setReviewOk(e.target.checked)} />
              <span>Tôi đã xem các cụm trên. Chúng không phải thông tin cá nhân, hoặc tôi được phép gửi chúng cho nhà cung cấp AI.</span>
            </label>
          </div>
        )}
        <Button type="button" onClick={() => void ask()} disabled={!canAsk} isLoading={asking}>
          {review ? 'Gửi sau khi đã xem' : 'Phân tích'}
        </Button>

        {answer && (
          <article className="space-y-3 rounded-lg border p-4" aria-live="polite">
            <div className="flex flex-wrap items-center gap-2">
              {answer.insufficient_information
                ? <Badge variant="warning">Tài liệu chưa đủ thông tin</Badge>
                : <Badge variant="success">Có nguồn trích dẫn</Badge>}
              <span className="text-[11px] text-muted-foreground">
                Đã gửi {answer.excerpts_sent}/{answer.total_excerpts} đoạn · che {answer.masked_items} thông tin cá nhân
                {answer.unmasked_phrases_confirmed ? ` · ${answer.unmasked_phrases_confirmed} cụm gửi nguyên theo xác nhận của bạn` : ''}
              </span>
            </div>
            <p className="whitespace-pre-wrap text-sm leading-relaxed">{answer.answer}</p>
            {answer.key_points.length > 0 && (
              <ul className="list-disc space-y-0.5 pl-5 text-sm">{answer.key_points.map((k) => <li key={k}>{k}</li>)}</ul>
            )}
            {answer.missing.length > 0 && <p className="text-xs text-muted-foreground">Thiếu: {answer.missing.join('; ')}</p>}
            {answer.unverified_numbers.length > 0 && (
              <p className="flex gap-1.5 text-xs text-amber-700 dark:text-amber-300">
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
                Các số sau không tìm thấy trong đoạn trích, cần kiểm tra lại: {answer.unverified_numbers.join(', ')}
              </p>
            )}
            {answer.coverage_note && <p className="text-xs text-muted-foreground">{answer.coverage_note}</p>}
            {answer.citations.length > 0 && (
              <div>
                <p className="text-xs font-medium">Nguồn</p>
                <ul className="mt-1 space-y-1.5">
                  {answer.citations.map((c, i) => (
                    <li key={`${c.source_id}-${i}`} className="rounded-md bg-muted/40 p-2 text-xs">
                      <span className="font-medium">{c.document_name} · {c.label}</span>
                      {c.verified
                        ? <CheckCircle2 className="ml-1 inline h-3.5 w-3.5 text-emerald-600" aria-label="Đã đối chiếu với tài liệu" />
                        : <span className="ml-1 text-amber-700 dark:text-amber-300">(chưa đối chiếu được)</span>}
                      {c.quote && <blockquote className="mt-1 border-l-2 pl-2 text-muted-foreground">“{c.quote}”</blockquote>}
                    </li>
                  ))}
                </ul>
                {answer.dropped_citations > 0 && (
                  <p className="mt-1 text-[11px] text-muted-foreground">Đã bỏ {answer.dropped_citations} trích dẫn không khớp đoạn nguồn.</p>
                )}
              </div>
            )}
          </article>
        )}

        <form onSubmit={(e) => void search(e)} className="space-y-2 border-t pt-4" role="search" aria-label="Tìm trong tài liệu">
          <p className="text-xs font-medium">Tìm nhanh trong tài liệu đầu tiên đã chọn (không dùng AI)</p>
          <div className="flex gap-2">
            <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Từ khoá…" aria-label="Từ khoá tìm kiếm" maxLength={200} />
            <Button type="submit" variant="outline" className="gap-1.5" disabled={!selected[0]}><Search className="h-4 w-4" aria-hidden />Tìm</Button>
          </div>
          {hits && (hits.length === 0
            ? <p className="text-xs text-muted-foreground">Không tìm thấy.</p>
            : (
              <ul className="space-y-1">
                {hits.map((h) => (
                  <li key={h.chunk_id} className="rounded-md bg-muted/40 p-2 text-xs"><span className="font-medium">{h.label}:</span> {h.snippet}</li>
                ))}
              </ul>
            ))}
        </form>
      </section>
    </div>
  );
};
