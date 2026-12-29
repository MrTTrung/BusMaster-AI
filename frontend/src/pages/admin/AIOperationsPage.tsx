import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle, Bus, CalendarClock, CheckCircle2, ClipboardList, ExternalLink, HelpCircle, Lightbulb, Loader2,
  RefreshCw, Route, Send, UserCheck, Wrench,
} from 'lucide-react';
import { PageHeader } from '@/components/layout/PageHeader';
import { KpiStrip, type KpiItem } from '@/components/domain/kpi-strip';
import { Badge } from '@/components/ui/badge';
import { Button, buttonVariants } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { Input } from '@/components/ui/input';
import { Select } from '@/components/ui/select';
import { Skeleton } from '@/components/ui/skeleton';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { getErrorMessage } from '@/lib/api-client';
import { INCIDENT_CATEGORY_LABELS, INCIDENT_TYPE_LABELS, NO_TRIP_END, TRIP_STATUS_LABELS, VEHICLE_STATUS_LABELS } from '@/lib/status-labels';
import { cn } from '@/lib/utils';
import { describeAIError, formatVnDateTime, type AIErrorInfo } from '@/services/ai';
import {
  HORIZON_OPTIONS, aiOperationsService,
  type OperationsAnswer, type OperationsSnapshot, type OpsCount, type SchedulingItem, type SchedulingReport,
} from '@/services/ai-operations';

/**
 * TASK 23 – Operations copilot (ADMIN, STAFF).
 *
 * The snapshot and the scheduling report come from fixed read-only queries
 * and load without AI. The AI only explains that snapshot on request; its
 * answer is shown in four labelled parts (facts, insights, suggestions, what
 * the data cannot settle). Nothing on this page writes: there is no apply
 * button, only links to the screens where a person makes the change.
 */

const QUESTIONS = [
  'Những chuyến nào cần xử lý trước?',
  'Xe nào đang không khả dụng và vì sao?',
  'Tài xế nào có vấn đề về trạng thái hoặc bằng lái?',
  'Tình hình bảo dưỡng trong khoảng này thế nào?',
  'Có bao nhiêu đơn sắp đi chưa có chuyến?',
];

const MAINT_STATE: Record<string, { label: string; variant: 'info' | 'warning' | 'danger' | 'secondary' }> = {
  ongoing: { label: 'Đang bảo dưỡng', variant: 'warning' },
  upcoming: { label: 'Sắp bảo dưỡng', variant: 'info' },
  due: { label: 'Đến hạn', variant: 'warning' },
  overdue: { label: 'Quá hạn', variant: 'danger' },
};

const vnDate = (iso: string) => `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}`;
const metric = (s: OperationsSnapshot | null, key: string): number | null | undefined => {
  if (!s) return undefined;
  const found = s.metrics.find((m) => m.key === key);
  return found ? Number(found.value) : null;
};

export const AIOperationsPage: React.FC = () => {
  const [horizon, setHorizon] = useState<number>(7);
  const [snapshot, setSnapshot] = useState<OperationsSnapshot | null>(null);
  const [report, setReport] = useState<SchedulingReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [question, setQuestion] = useState('');
  const [asking, setAsking] = useState(false);
  const askingRef = useRef(false);
  const [answer, setAnswer] = useState<OperationsAnswer | null>(null);
  const [askError, setAskError] = useState<AIErrorInfo | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const [snap, rep] = await Promise.all([aiOperationsService.snapshot(horizon), aiOperationsService.schedulingReport(horizon)]);
      setSnapshot(snap);
      setReport(rep);
    } catch (err: unknown) {
      setLoadError(getErrorMessage(err, 'Không tải được dữ liệu vận hành.'));
    } finally {
      setLoading(false);
    }
  }, [horizon]);
  useEffect(() => { void load(); }, [load]);

  const ask = async (q: string) => {
    const text = q.trim();
    if (text.length < 3 || askingRef.current) return;
    askingRef.current = true;
    setQuestion(text);
    setAsking(true);
    setAskError(null);
    try {
      const res = await aiOperationsService.ask(text, horizon);
      setAnswer(res);
      setSnapshot(res.snapshot); // the numbers the answer was based on
    } catch (err: unknown) {
      setAskError(describeAIError(err));
    } finally {
      askingRef.current = false;
      setAsking(false);
    }
  };

  const kpis: KpiItem[] = [
    { label: 'Xe cần kiểm tra', value: metric(snapshot, 'vehicles_with_issues'), icon: Bus, tone: 'warning' },
    { label: 'Tài xế cần kiểm tra', value: metric(snapshot, 'drivers_with_issues'), icon: UserCheck, tone: 'warning' },
    { label: 'Chuyến cần kiểm tra', value: metric(snapshot, 'trips_with_issues'), icon: Route, tone: 'warning' },
    { label: 'Cặp chuyến trùng', value: metric(snapshot, 'trip_conflicts'), icon: CalendarClock, tone: 'danger' },
    { label: 'Đơn chưa có chuyến', value: metric(snapshot, 'bookings_upcoming_without_trip'), icon: ClipboardList },
    { label: 'Đang bảo dưỡng', value: metric(snapshot, 'maintenance_ongoing'), icon: Wrench },
  ];
  if (loadError) kpis.forEach((k) => { k.value = null; });

  return (
    <div className="space-y-6">
      <PageHeader
        breadcrumb={[{ label: 'Vận hành' }]}
        title="Copilot vận hành"
        description="Tổng hợp từ dữ liệu thật về xe, tài xế, chuyến, đơn, bảo dưỡng và sự cố. AI chỉ giải thích và đề xuất; mọi thay đổi do người có quyền thực hiện trên màn hình nghiệp vụ."
        actions={(
          <div className="flex items-end gap-2">
            <div className="w-40">
              <Select id="ops-horizon" label="Khoảng xem xét" value={horizon} onChange={(e) => setHorizon(Number(e.target.value))} className="h-9">
                {HORIZON_OPTIONS.map((d) => <option key={d} value={d}>{d === 1 ? '24 giờ tới' : `${d} ngày tới`}</option>)}
              </Select>
            </div>
            <Button variant="outline" size="sm" className="h-9 gap-1.5" onClick={() => void load()} disabled={loading}>
              <RefreshCw className={cn('h-4 w-4', loading && 'animate-spin')} aria-hidden /> Làm mới
            </Button>
          </div>
        )}
      />

      {loadError ? (
        <ErrorState message={loadError} onRetry={() => void load()} variant="inline" />
      ) : snapshot ? (
        <p className="text-xs text-muted-foreground">
          Dữ liệu lấy lúc {formatVnDateTime(snapshot.generated_at)} · khoảng xem xét {formatVnDateTime(snapshot.window_start)} – {formatVnDateTime(snapshot.window_end)} (giờ Việt Nam).
        </p>
      ) : null}

      <KpiStrip items={kpis} label="Chỉ số vận hành" />

      <Tabs defaultValue="ask">
        <div className="overflow-x-auto">
          <TabsList>
            <TabsTrigger value="ask">Hỏi Copilot</TabsTrigger>
            <TabsTrigger value="conflicts">Xung đột và phương án{report && report.items.length > 0 ? ` (${report.items.length})` : ''}</TabsTrigger>
            <TabsTrigger value="vehicles">Xe và bảo dưỡng</TabsTrigger>
            <TabsTrigger value="drivers">Tài xế</TabsTrigger>
            <TabsTrigger value="trips">Chuyến</TabsTrigger>
            <TabsTrigger value="bookings">Đơn và sự cố</TabsTrigger>
          </TabsList>
        </div>

        <TabsContent value="ask" className="mt-4">
          <AskPanel question={question} setQuestion={setQuestion} onAsk={(q) => void ask(q)} asking={asking}
            disabled={loading && !snapshot} answer={answer} error={askError} />
        </TabsContent>

        <TabsContent value="conflicts" className="mt-4">
          {loading && !report ? <Skeleton className="h-40 w-full" /> : report && <SchedulingPanel report={report} />}
        </TabsContent>

        <TabsContent value="vehicles" className="mt-4 space-y-4">
          {loading && !snapshot ? <Skeleton className="h-40 w-full" /> : snapshot && <VehiclesPanel s={snapshot} />}
        </TabsContent>

        <TabsContent value="drivers" className="mt-4 space-y-4">
          {loading && !snapshot ? <Skeleton className="h-40 w-full" /> : snapshot && <DriversPanel s={snapshot} />}
        </TabsContent>

        <TabsContent value="trips" className="mt-4 space-y-4">
          {loading && !snapshot ? <Skeleton className="h-40 w-full" /> : snapshot && <TripsPanel s={snapshot} />}
        </TabsContent>

        <TabsContent value="bookings" className="mt-4 space-y-4">
          {loading && !snapshot ? <Skeleton className="h-40 w-full" /> : snapshot && <BookingsPanel s={snapshot} />}
        </TabsContent>
      </Tabs>

      {snapshot && (
        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-sm">Phạm vi và giới hạn của dữ liệu</CardTitle></CardHeader>
          <CardContent>
            <ul className="list-disc space-y-1 pl-5 text-xs text-muted-foreground">
              {snapshot.notes.map((n) => <li key={n}>{n}</li>)}
            </ul>
          </CardContent>
        </Card>
      )}
    </div>
  );
};

// ---- Ask ----------------------------------------------------------------------

const AskPanel: React.FC<{
  question: string; setQuestion: (q: string) => void; onAsk: (q: string) => void; asking: boolean; disabled: boolean;
  answer: OperationsAnswer | null; error: AIErrorInfo | null;
}> = ({ question, setQuestion, onAsk, asking, disabled, answer, error }) => (
  <Card>
    <CardHeader className="pb-3">
      <CardTitle className="text-base">Hỏi về tình hình vận hành</CardTitle>
      <CardDescription className="text-xs">
        AI nhận số liệu tổng hợp và danh sách cần kiểm tra; tên tài xế được thay bằng mã, không gửi số điện thoại, dữ liệu khách hay mô tả sự cố.
      </CardDescription>
    </CardHeader>
    <CardContent className="space-y-3">
      <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); onAsk(question); }}>
        <label htmlFor="ops-question" className="sr-only">Câu hỏi</label>
        <Input id="ops-question" value={question} maxLength={500} placeholder="Ví dụ: Những chuyến nào cần xử lý trước?"
          onChange={(e) => setQuestion(e.target.value)} disabled={disabled} />
        <Button type="submit" className="gap-1.5" disabled={asking || disabled || question.trim().length < 3}>
          {asking ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> : <Send className="h-4 w-4" aria-hidden />}
          <span className="hidden sm:inline">Hỏi</span>
        </Button>
      </form>
      <div className="flex flex-wrap gap-1.5">
        {QUESTIONS.map((q) => (
          <button key={q} type="button" onClick={() => onAsk(q)} disabled={asking || disabled}
            className="rounded-full border px-2.5 py-1 text-left text-xs text-muted-foreground hover:bg-accent disabled:opacity-50">{q}</button>
        ))}
      </div>

      <div aria-live="polite" className="space-y-3">
        {asking && <p className="flex items-center gap-1.5 text-xs text-muted-foreground"><Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden /> Đang phân tích dữ liệu vận hành…</p>}
        {error && !asking && (
          <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-300">
            <p className="font-medium">{error.title}</p>
            <p>{error.message} Các tab số liệu vẫn dùng được khi AI không khả dụng.</p>
          </div>
        )}
        {answer && !asking && <AnswerView answer={answer} />}
      </div>
    </CardContent>
  </Card>
);

const Section: React.FC<{ icon: React.ComponentType<{ className?: string }>; title: string; badge: React.ReactNode; children: React.ReactNode }> = ({ icon: Icon, title, badge, children }) => (
  <section className="rounded-lg border p-3">
    <h3 className="mb-2 flex items-center gap-2 text-sm font-medium"><Icon className="h-4 w-4 text-muted-foreground" aria-hidden /> {title} {badge}</h3>
    {children}
  </section>
);

const AnswerView: React.FC<{ answer: OperationsAnswer }> = ({ answer }) => (
  <div className="space-y-3">
    <div className="rounded-lg bg-muted/50 p-3 text-sm">
      <p className="text-xs text-muted-foreground">Hỏi: {answer.question}</p>
      <p className="mt-1 whitespace-pre-line">{answer.answer}</p>
      {!answer.answerable && <p className="mt-1 text-xs text-amber-700 dark:text-amber-300">AI cho biết dữ liệu hiện có không đủ để trả lời câu hỏi này.</p>}
    </div>
    {answer.unverified_numbers.length > 0 && (
      <p className="flex gap-1.5 text-xs text-amber-800 dark:text-amber-300">
        <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
        Các số sau không có trong dữ liệu gốc, đừng dùng khi chưa kiểm tra: {answer.unverified_numbers.join(', ')}
      </p>
    )}
    <div className="grid gap-3 lg:grid-cols-2">
      <Section icon={CheckCircle2} title="Dữ liệu thực tế" badge={<Badge variant="success">từ hệ thống</Badge>}>
        {answer.facts.length ? (
          <ul className="space-y-1 text-xs">
            {answer.facts.map((f) => <li key={f.key} className="flex justify-between gap-3"><span className="text-muted-foreground">{f.label}</span><span className="tabular-nums font-medium">{f.value}</span></li>)}
          </ul>
        ) : <p className="text-xs text-muted-foreground">AI không trích dẫn số liệu nào.</p>}
      </Section>
      <Section icon={Lightbulb} title="Nhận định của AI" badge={<Badge variant="ai">AI</Badge>}>
        {answer.insights.length ? (
          <ul className="list-disc space-y-1 pl-4 text-xs">{answer.insights.map((x) => <li key={x}>{x}</li>)}</ul>
        ) : <p className="text-xs text-muted-foreground">Không có nhận định.</p>}
      </Section>
      <Section icon={Route} title="Đề xuất của AI" badge={<Badge variant="ai">cần người quyết định</Badge>}>
        {answer.suggestions.length ? (
          <ul className="space-y-2 text-xs">
            {answer.suggestions.map((sg) => (
              <li key={sg.text}><p className="font-medium text-foreground">{sg.text}</p><p className="text-muted-foreground">Lý do: {sg.reason}</p></li>
            ))}
          </ul>
        ) : <p className="text-xs text-muted-foreground">Không có đề xuất.</p>}
      </Section>
      <Section icon={HelpCircle} title="Chưa đủ dữ liệu để kết luận" badge={<Badge variant="secondary">giới hạn</Badge>}>
        {answer.insufficient_data.length ? (
          <ul className="list-disc space-y-1 pl-4 text-xs">{answer.insufficient_data.map((x) => <li key={x}>{x}</li>)}</ul>
        ) : <p className="text-xs text-muted-foreground">AI không nêu điểm thiếu dữ liệu.</p>}
      </Section>
    </div>
    <p className="text-[11px] text-muted-foreground">
      Mô hình: {answer.model}. Hệ thống không tự thực hiện đề xuất nào; dùng <Link to="/admin/trips" className="underline underline-offset-2">Chuyến đi</Link>,{' '}
      <Link to="/admin/vehicles" className="underline underline-offset-2">Đội xe</Link> hoặc <Link to="/admin/drivers" className="underline underline-offset-2">Tài xế</Link> để thay đổi.
    </p>
  </div>
);

// ---- Scheduling -------------------------------------------------------------------

const SchedulingPanel: React.FC<{ report: SchedulingReport }> = ({ report }) => (
  <div className="space-y-4">
    {report.items.length === 0 ? (
      <EmptyState icon={CalendarClock} title="Không có chuyến trùng hay xe/tài xế không hoạt động"
        description={`Trong khoảng ${formatVnDateTime(report.window_start)} – ${formatVnDateTime(report.window_end)}.`} />
    ) : report.items.map((item, i) => <SchedulingCard key={`${item.resolution.trip_id}-${i}`} item={item} />)}
    <ul className="list-disc space-y-1 pl-5 text-xs text-muted-foreground">{report.notes.map((n) => <li key={n}>{n}</li>)}</ul>
  </div>
);

const tripEnd = (end: string | null) => (end ? formatVnDateTime(end) : NO_TRIP_END);

const SchedulingCard: React.FC<{ item: SchedulingItem }> = ({ item }) => {
  const r = item.resolution;
  const missingEnd = !r.end_time || (item.conflict !== null && (!item.conflict.end_time || !item.conflict.other_end_time));
  return (
    <Card>
      <CardHeader className="pb-2">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={item.kind === 'conflict' ? 'danger' : 'warning'}>{item.kind === 'conflict' ? 'Trùng lịch' : 'Xe/tài xế không hoạt động'}</Badge>
          <CardTitle className="text-sm">Chuyến {formatVnDateTime(r.departure_time)} – {tripEnd(r.end_time)}</CardTitle>
          <span className="font-mono text-[11px] text-muted-foreground">#{r.trip_id.slice(0, 8)}</span>
        </div>
        <ul className="mt-1 list-disc pl-5 text-xs text-muted-foreground">{item.reasons.map((x) => <li key={x}>{x}</li>)}</ul>
      </CardHeader>
      <CardContent className="space-y-3">
        <p className="text-xs text-muted-foreground">Cần xe tối thiểu {r.required_seats} chỗ.{r.end_time ? ' Phương án do quy tắc kiểm tra khả dụng tạo ra, chưa được áp dụng.' : ''}</p>
        {r.end_time && <div className="grid gap-3 md:grid-cols-2">
          {r.replace.includes('vehicle') && (
            <div>
              <p className="mb-1 text-xs font-medium">Xe có thể thay</p>
              {r.vehicle_alternatives.length ? (
                <ul className="space-y-2">
                  {r.vehicle_alternatives.map((v) => (
                    <li key={v.vehicle_id} className="rounded-md border p-2 text-xs">
                      <p className="font-medium">{v.license_plate} · {v.vehicle_type} · {v.seat_capacity} chỗ</p>
                      <p className="text-muted-foreground">{v.reason}</p>
                      {v.warnings.map((w) => <p key={w} className="text-amber-700 dark:text-amber-300">⚠ {w}</p>)}
                    </li>
                  ))}
                </ul>
              ) : <p className="text-xs text-muted-foreground">Không có xe trống phù hợp.</p>}
            </div>
          )}
          {r.replace.includes('driver') && (
            <div>
              <p className="mb-1 text-xs font-medium">Tài xế có thể thay</p>
              {r.driver_alternatives.length ? (
                <ul className="space-y-2">
                  {r.driver_alternatives.map((d) => (
                    <li key={d.driver_id} className="rounded-md border p-2 text-xs">
                      <p className="font-medium">{d.full_name} · hạng {d.license_class}</p>
                      <p className="text-muted-foreground">{d.reason}</p>
                    </li>
                  ))}
                </ul>
              ) : <p className="text-xs text-muted-foreground">Không có tài xế trống phù hợp.</p>}
            </div>
          )}
        </div>}
        {r.notes.map((n) => <p key={n} className="text-xs text-amber-800 dark:text-amber-300">{n}</p>)}
        <div className="flex flex-wrap gap-2">
          {missingEnd && (
            <Link to="/admin/bookings" className={cn(buttonVariants({ variant: 'outline', size: 'sm' }), 'gap-1.5')}>
              Mở Đơn đặt xe để bổ sung giờ về <ExternalLink className="h-3.5 w-3.5" aria-hidden />
            </Link>
          )}
          <Link to="/admin/trips" className={cn(buttonVariants({ variant: 'outline', size: 'sm' }), 'gap-1.5')}>
            Mở màn hình Chuyến đi để xem xét <ExternalLink className="h-3.5 w-3.5" aria-hidden />
          </Link>
        </div>
      </CardContent>
    </Card>
  );
};

// ---- Data tabs ----------------------------------------------------------------------

const Counts: React.FC<{ title: string; items: OpsCount[]; labels?: Record<string, string> }> = ({ title, items, labels }) => (
  <div className="flex flex-wrap items-center gap-1.5 text-xs">
    <span className="text-muted-foreground">{title}:</span>
    {items.length === 0 ? <span className="text-muted-foreground">không có</span> : items.map((c) => (
      <Badge key={c.key} variant="outline" className="font-normal">{labels?.[c.key] ?? c.key}: <span className="ml-1 tabular-nums font-semibold">{c.count}</span></Badge>
    ))}
  </div>
);

const Reasons: React.FC<{ reasons: string[] }> = ({ reasons }) => (
  <ul className="list-disc pl-4 text-xs text-muted-foreground">{reasons.map((x) => <li key={x}>{x}</li>)}</ul>
);

const ListCard: React.FC<{ title: string; count: number; empty: string; children: React.ReactNode }> = ({ title, count, empty, children }) => (
  <Card>
    <CardHeader className="pb-2"><CardTitle className="text-sm">{title} <span className="font-normal text-muted-foreground">({count})</span></CardTitle></CardHeader>
    <CardContent>{count === 0 ? <p className="text-sm text-muted-foreground">{empty}</p> : children}</CardContent>
  </Card>
);

const VehiclesPanel: React.FC<{ s: OperationsSnapshot }> = ({ s }) => (
  <>
    <Counts title="Xe đang hoạt động theo trạng thái" items={s.vehicles_by_status} labels={VEHICLE_STATUS_LABELS} />
    <ListCard title="Xe cần kiểm tra" count={s.vehicle_issues.length} empty="Không có xe nào cần kiểm tra.">
      <ul className="divide-y">
        {s.vehicle_issues.map((v) => (
          <li key={v.vehicle_id} className="py-2">
            <p className="text-sm font-medium">{v.license_plate} <span className="font-normal text-muted-foreground">· {v.vehicle_type} · {v.seat_capacity} chỗ · {VEHICLE_STATUS_LABELS[v.status] ?? v.status}</span></p>
            <Reasons reasons={v.reasons} />
          </li>
        ))}
      </ul>
    </ListCard>
    <ListCard title="Bảo dưỡng" count={s.maintenance.length} empty="Không có lịch bảo dưỡng đang diễn ra, sắp tới hay đến hạn.">
      <ul className="divide-y">
        {s.maintenance.map((m, i) => (
          <li key={`${m.vehicle_id}-${i}`} className="flex flex-wrap items-center gap-2 py-2 text-xs">
            <Badge variant={MAINT_STATE[m.state].variant}>{MAINT_STATE[m.state].label}</Badge>
            <span className="font-medium">{m.license_plate}</span>
            <span className="text-muted-foreground">{m.maintenance_type} · {vnDate(m.start_date)}–{vnDate(m.end_date)}{m.next_due_date ? ` · hạn kế tiếp ${vnDate(m.next_due_date)}` : ''}</span>
          </li>
        ))}
      </ul>
    </ListCard>
    <ListCard title="Số chuyến của từng xe trong khoảng" count={s.vehicle_load.length} empty="Chưa có chuyến nào trong khoảng này.">
      <ul className="grid gap-1 text-xs sm:grid-cols-2">
        {s.vehicle_load.map((v) => <li key={v.vehicle_id} className="flex justify-between gap-3"><span>{v.license_plate}</span><span className="tabular-nums">{v.trips_in_window} chuyến</span></li>)}
      </ul>
      <p className="mt-2 text-[11px] text-muted-foreground">Số đếm thực tế, không phải hiệu suất sử dụng (chưa có định nghĩa được duyệt).</p>
    </ListCard>
  </>
);

const DriversPanel: React.FC<{ s: OperationsSnapshot }> = ({ s }) => (
  <>
    <Counts title="Hồ sơ tài xế theo trạng thái" items={s.drivers_by_status} />
    <ListCard title="Tài xế cần kiểm tra" count={s.driver_issues.length} empty="Không có tài xế nào cần kiểm tra.">
      <ul className="divide-y">
        {s.driver_issues.map((d) => (
          <li key={d.driver_id} className="py-2">
            <p className="text-sm font-medium">{d.full_name ?? 'Chưa có tên'} <span className="font-normal text-muted-foreground">· {d.status} · hạng {d.license_class} · hạn {vnDate(d.license_expiry)} · {d.trips_in_window} chuyến trong khoảng</span></p>
            <Reasons reasons={d.reasons} />
          </li>
        ))}
      </ul>
    </ListCard>
  </>
);

const TripsPanel: React.FC<{ s: OperationsSnapshot }> = ({ s }) => (
  <>
    <Counts title="Chuyến trong khoảng theo trạng thái" items={s.trips_by_status} labels={TRIP_STATUS_LABELS} />
    <ListCard title="Chuyến cần kiểm tra" count={s.trip_issues.length} empty="Không có chuyến nào cần kiểm tra trong khoảng này.">
      <ul className="divide-y">
        {s.trip_issues.map((t) => (
          <li key={t.trip_id} className="py-2">
            <p className="text-sm font-medium">{formatVnDateTime(t.departure_time)} – {tripEnd(t.end_time)} <span className="font-normal text-muted-foreground">· xe {t.license_plate} · {t.driver_name ?? 'tài xế chưa có tên'} · {TRIP_STATUS_LABELS[t.trip_status] ?? t.trip_status} · #{t.trip_id.slice(0, 8)}</span></p>
            <Reasons reasons={t.reasons} />
          </li>
        ))}
      </ul>
    </ListCard>
  </>
);

const BookingsPanel: React.FC<{ s: OperationsSnapshot }> = ({ s }) => (
  <>
    <Counts title="Đơn theo trạng thái (mọi thời điểm)" items={s.bookings_by_status} />
    <p className="text-xs text-muted-foreground">
      Đơn khởi hành trong khoảng chưa có chuyến: <strong className="text-foreground">{metric(s, 'bookings_upcoming_without_trip') ?? '—'}</strong>
      {' · '}<Link to="/admin/bookings" className="underline underline-offset-2">Mở Đơn đặt xe</Link>
    </p>
    <ListCard title={`Sự cố ghi nhận từ ${formatVnDateTime(s.incidents_since)}`} count={s.incidents.length} empty="Không có sự cố nào được ghi nhận trong khoảng này.">
      <ul className="divide-y">
        {s.incidents.map((i) => (
          <li key={i.id} className="flex flex-wrap items-center gap-2 py-2 text-xs">
            <Badge variant="outline">{INCIDENT_CATEGORY_LABELS[i.category] ?? i.category}</Badge>
            <span>{INCIDENT_TYPE_LABELS[i.incident_type] ?? i.incident_type}</span>
            <span className="text-muted-foreground">{formatVnDateTime(i.occurred_at)}{i.license_plate ? ` · xe ${i.license_plate}` : ''}{i.driver_name ? ` · ${i.driver_name}` : ''}</span>
          </li>
        ))}
      </ul>
      <p className="mt-2 text-[11px] text-muted-foreground">Sự cố chưa có trạng thái xử lý (Q19). Xem chi tiết tại <Link to="/admin/operations" className="underline underline-offset-2">Vận hành</Link>.</p>
    </ListCard>
  </>
);
