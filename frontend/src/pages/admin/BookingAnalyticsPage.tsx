import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { PageHeader } from '@/components/layout/PageHeader';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { AlertTriangle, Bot, CheckCircle2, Loader2, RefreshCw, Send, ShieldAlert } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Select } from '@/components/ui/select';
import { ErrorState } from '@/components/ui/error-state';
import { CardGridSkeleton } from '@/components/ui/skeleton';
import { BookingStatusBadge } from '@/components/domain/booking-status-badge';
import { useAuth } from '@/context/AuthContext';
import { getErrorMessage } from '@/lib/api-client';
import { formatMoney } from '@/lib/utils';
import { aiService, describeAIError, formatVnDateTime, isoToVn, type AIErrorInfo, type AIUsageResponse } from '@/services/ai';
import {
  bookingAnalyticsService,
  type BookingAnalytics,
  type BookingAnalyticsAnswer,
  type BookingBrief,
  type CountItem,
  type DateBasis,
} from '@/services/booking-analytics';

/**
 * Booking analytics for ADMIN/STAFF (TASK 20). Every number comes from
 * GET /api/v1/bookings/analytics; the AI panel only explains those numbers and
 * the page shows the backend's own value for every metric the AI cites.
 */

const QUESTIONS = [
  'Kỳ này có bao nhiêu booking?',
  'Tổng giá chốt của các đơn trong kỳ là bao nhiêu?',
  'So với kỳ trước, số đơn thay đổi thế nào?',
  'Ngày nào có nhu cầu đặt xe cao nhất?',
  'Có bao nhiêu booking bị hủy?',
  'Loại xe nào được yêu cầu nhiều nhất?',
  'Những booking nào đang chờ xử lý?',
];

const monthBounds = () => {
  const today = isoToVn(new Date().toISOString()).date;
  const [y, m] = today.split('-').map(Number);
  const last = new Date(Date.UTC(y, m, 0)).getUTCDate();
  return { from: `${today.slice(0, 7)}-01`, to: `${today.slice(0, 7)}-${String(last).padStart(2, '0')}` };
};

const fmtDay = (iso: string) => `${iso.slice(8, 10)}/${iso.slice(5, 7)}`;
/** "2026-12-01" (a calendar date) -> "01/12/2026". */
const vnDate = (iso: string) => `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}`;
const SHARED_LABEL = { vehicle: 'trùng xe', driver: 'trùng tài xế', 'vehicle+driver': 'trùng xe và tài xế' } as const;

export const BookingAnalyticsPage: React.FC = () => {
  const { hasRole } = useAuth();
  const isAdmin = hasRole(['ADMIN']);
  const initial = useMemo(monthBounds, []);
  const [dateFrom, setDateFrom] = useState(initial.from);
  const [dateTo, setDateTo] = useState(initial.to);
  const [basis, setBasis] = useState<DateBasis>('created');
  const [data, setData] = useState<BookingAnalytics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [question, setQuestion] = useState('');
  const [asking, setAsking] = useState(false);
  const [answer, setAnswer] = useState<BookingAnalyticsAnswer | null>(null);
  const [askError, setAskError] = useState<AIErrorInfo | null>(null);
  const [usage, setUsage] = useState<AIUsageResponse | null>(null);

  const period = { dateFrom, dateTo, basis };
  const periodError = dateFrom && dateTo && dateTo < dateFrom ? 'Ngày kết thúc phải sau ngày bắt đầu.' : null;

  const load = useCallback(async () => {
    if (periodError) return;
    setLoading(true);
    setError(null);
    try {
      setData(await bookingAnalyticsService.get({ dateFrom, dateTo, basis }));
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không tải được số liệu.'));
    } finally {
      setLoading(false);
    }
  }, [dateFrom, dateTo, basis, periodError]);

  useEffect(() => { void load(); }, [load]);

  const loadUsage = useCallback(() => {
    if (!isAdmin) return;
    aiService.usage().then(setUsage).catch(() => setUsage(null));
  }, [isAdmin]);
  useEffect(loadUsage, [loadUsage]);

  const ask = async (q: string) => {
    const text = q.trim();
    if (text.length < 3 || asking || periodError) return;
    setQuestion(text);
    setAsking(true);
    setAskError(null);
    try {
      const res = await bookingAnalyticsService.ask(text, period);
      setAnswer(res);
      setData(res.analytics); // same numbers the answer was based on
    } catch (err: unknown) {
      setAskError(describeAIError(err));
    } finally {
      setAsking(false);
      loadUsage();
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Phân tích đặt xe"
        breadcrumb={[{ label: 'Tổng quan' }, { label: 'Đơn đặt xe', to: '/admin/bookings' }]}
        description="Số liệu tổng hợp từ dữ liệu thật, giờ Việt Nam. AI chỉ diễn giải các số liệu này."
        actions={
          <form className="flex flex-wrap items-end gap-2 sm:justify-end" onSubmit={(e) => { e.preventDefault(); void load(); }}>
            <div className="space-y-1">
              <label htmlFor="ba-from" className="text-xs text-muted-foreground">Từ ngày</label>
              <Input id="ba-from" type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} className="h-9 w-[150px]" />
            </div>
            <div className="space-y-1">
              <label htmlFor="ba-to" className="text-xs text-muted-foreground">Đến ngày</label>
              <Input id="ba-to" type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} className="h-9 w-[150px]" />
            </div>
            <div className="space-y-1">
              <label htmlFor="ba-basis" className="text-xs text-muted-foreground">Tính theo</label>
              <Select id="ba-basis" value={basis} onChange={(e) => setBasis(e.target.value as DateBasis)} className="h-9">
                <option value="created">Ngày tạo đơn</option>
                <option value="departure">Ngày khởi hành</option>
              </Select>
            </div>
            <Button type="submit" variant="outline" size="icon" aria-label="Tải lại" disabled={loading || Boolean(periodError)}>
              <RefreshCw className={loading ? 'h-4 w-4 animate-spin' : 'h-4 w-4'} aria-hidden />
            </Button>
          </form>
        }
      />
      {periodError && <p role="alert" className="text-xs text-rose-600">{periodError}</p>}

      {loading && !data ? (
        <CardGridSkeleton cards={6} label="Đang tải số liệu" />
      ) : error ? (
        <ErrorState message={error} onRetry={() => void load()} />
      ) : data ? (
        <>
          <div className="grid gap-3 grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
            <Kpi label="Đơn trong kỳ" value={String(data.total_bookings)} />
            <Kpi label="Tổng số khách" value={String(data.passengers_total)} hint={data.passengers_avg ? `TB ${data.passengers_avg.replace('.', ',')} khách/đơn` : undefined} />
            <Kpi label="Đang chờ xử lý" value={String(data.pending_total)} hint="Hiện tại, mọi kỳ" />
            <Kpi label="Sắp chạy chưa có chuyến" value={String(data.upcoming_without_trip_total)} hint="Hiện tại" />
            <Kpi label="Tổng giá chốt" value={formatMoney(data.confirmed_price_sum_excluding_cancelled)} hint="Không tính đơn từ chối, đã hủy; không phải doanh thu" />
            <Kpi label="Cặp chuyến xung đột" value={String(data.trip_conflicts.length)} hint="Khởi hành trong kỳ" tone={data.trip_conflicts.length ? 'warn' : undefined} />
          </div>

          <div className="grid gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
            <ChartCard title="Số đơn theo ngày" description={basis === 'created' ? 'Theo ngày tạo đơn' : 'Theo ngày khởi hành'}
              items={data.by_day.map((d) => ({ key: d.date, label: fmtDay(d.date), count: d.count }))} />
            <AIPanel
              question={question} setQuestion={setQuestion} asking={asking} answer={answer} error={askError}
              onAsk={(q) => void ask(q)} disabled={Boolean(periodError)}
            />
          </div>

          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            <ChartCard title="Theo trạng thái" description="Giá trị trạng thái đúng như đang lưu" items={data.by_status} layout="horizontal" />
            <ChartCard title="Số chỗ xe được yêu cầu" description="Nhu cầu theo loại xe khách chọn" items={data.seat_demand} layout="horizontal" />
            <ChartCard title="Giờ khởi hành" description="Khung giờ đi của các đơn trong kỳ" items={data.by_departure_hour} />
            <ChartCard title="Theo thứ trong tuần" items={data.by_weekday} />
            <ListCard title="Xe đã xếp theo loại" empty="Chưa có chuyến nào được xếp xe trong kỳ.">
              {data.vehicle_type_demand.map((v) => (
                <li key={v.key} className="flex justify-between gap-2"><span>{v.label}</span><span className="tabular-nums font-medium">{v.count} chuyến</span></li>
              ))}
            </ListCard>
            <ListCard title="Giá theo trạng thái" empty="Không có đơn trong kỳ.">
              {data.price_by_status.map((p) => (
                <li key={p.status} className="space-y-0.5">
                  <div className="font-medium">{p.status}</div>
                  <div className="flex justify-between text-xs text-muted-foreground"><span>Giá chốt ({p.confirmed_count} đơn)</span><span className="tabular-nums text-foreground">{formatMoney(p.confirmed_sum)}</span></div>
                  <div className="flex justify-between text-xs text-muted-foreground"><span>Giá báo ({p.quoted_count} đơn)</span><span className="tabular-nums text-foreground">{formatMoney(p.quoted_sum)}</span></div>
                </li>
              ))}
            </ListCard>
          </div>

          {data.flags.length > 0 && (
            <Card className="border-amber-200 dark:border-amber-800">
              <CardHeader className="pb-2"><CardTitle className="text-base flex items-center gap-2"><ShieldAlert className="h-4 w-4 text-amber-600" aria-hidden /> Điểm cần rà soát</CardTitle></CardHeader>
              <CardContent>
                <ul className="space-y-2 text-sm">
                  {data.flags.map((f) => (
                    <li key={f.kind}>
                      <span className="font-medium">{f.label}: {f.count}</span>
                      <p className="text-xs text-muted-foreground">{f.explanation}</p>
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          )}

          <div className="grid gap-4 lg:grid-cols-2">
            <BriefList title={`Đơn chờ xử lý lâu nhất (${data.pending_total})`} items={data.pending_oldest} empty="Không có đơn PENDING." />
            <BriefList title={`Sắp khởi hành, chưa có chuyến (${data.upcoming_without_trip_total})`} items={data.upcoming_without_trip} empty="Mọi đơn sắp chạy đều đã có chuyến." />
          </div>

          {data.trip_conflicts.length > 0 && (
            <ListCard title="Chuyến trùng xe hoặc tài xế" empty="">
              {data.trip_conflicts.map((c) => (
                <li key={`${c.trip_id}-${c.other_trip_id}`} className="flex flex-wrap justify-between gap-2 text-xs">
                  <span>{formatVnDateTime(c.departure_time)} · {SHARED_LABEL[c.shared]}</span>
                  <span className="font-mono text-muted-foreground">{c.trip_id.slice(0, 8)} ↔ {c.other_trip_id.slice(0, 8)}</span>
                </li>
              ))}
            </ListCard>
          )}

          <ul className="space-y-1 text-xs text-muted-foreground">
            {data.notes.map((n) => <li key={n}>• {n}</li>)}
          </ul>

          {isAdmin && usage && <UsageCard usage={usage} />}
        </>
      ) : null}
    </div>
  );
};

const Kpi: React.FC<{ label: string; value: string; hint?: string; tone?: 'warn' }> = ({ label, value, hint, tone }) => (
  <Card className={tone === 'warn' ? 'border-amber-300 dark:border-amber-700' : undefined}>
    <CardContent className="p-4">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="mt-1 text-xl font-semibold tabular-nums text-foreground">{value}</p>
      {hint && <p className="mt-0.5 text-[11px] text-muted-foreground">{hint}</p>}
    </CardContent>
  </Card>
);

/** Single-series magnitude bars: one hue, no legend, hover tooltip, table view. */
const ChartCard: React.FC<{ title: string; description?: string; items: CountItem[]; layout?: 'vertical' | 'horizontal' }> = ({ title, description, items, layout = 'vertical' }) => {
  const total = items.reduce((s, i) => s + i.count, 0);
  const horizontal = layout === 'horizontal';
  const height = horizontal ? Math.max(120, items.length * 30 + 30) : 220;
  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-base">{title}</CardTitle>
        {description && <CardDescription className="text-xs">{description}</CardDescription>}
      </CardHeader>
      <CardContent>
        {total === 0 ? (
          <p className="py-8 text-center text-sm text-muted-foreground">Không có dữ liệu trong kỳ.</p>
        ) : (
          <div style={{ height }} role="img" aria-label={`${title}: ${items.filter((i) => i.count).map((i) => `${i.label} ${i.count}`).join(', ')}`}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={items} layout={horizontal ? 'vertical' : 'horizontal'} margin={{ top: 4, right: 12, bottom: 0, left: horizontal ? 8 : -16 }}>
                <CartesianGrid stroke="hsl(var(--border))" strokeDasharray="0" vertical={horizontal} horizontal={!horizontal} />
                {horizontal ? (
                  <>
                    <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
                    <YAxis type="category" dataKey="label" width={90} tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
                  </>
                ) : (
                  <>
                    <XAxis dataKey="label" tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} interval="preserveStartEnd" minTickGap={8} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
                  </>
                )}
                <Tooltip
                  cursor={{ fill: 'hsl(var(--muted))', opacity: 0.6 }}
                  formatter={(v) => [`${v} đơn`, 'Số đơn']}
                  contentStyle={{ fontSize: 12, borderRadius: 8, border: '1px solid hsl(var(--border))', background: 'hsl(var(--popover))', color: 'hsl(var(--popover-foreground))' }}
                />
                <Bar dataKey="count" fill="hsl(var(--primary))" maxBarSize={22} radius={horizontal ? [0, 4, 4, 0] : [4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
        {total > 0 && (
          <details className="mt-2 text-xs">
            <summary className="cursor-pointer text-muted-foreground">Xem dạng bảng</summary>
            <table className="mt-2 w-full">
              <tbody>
                {items.filter((i) => i.count).map((i) => (
                  <tr key={i.key} className="border-t"><td className="py-1">{i.label}</td><td className="py-1 text-right tabular-nums">{i.count}</td></tr>
                ))}
              </tbody>
            </table>
          </details>
        )}
      </CardContent>
    </Card>
  );
};

const ListCard: React.FC<{ title: string; empty: string; children: React.ReactNode }> = ({ title, empty, children }) => {
  const count = React.Children.count(children);
  return (
    <Card>
      <CardHeader className="pb-2"><CardTitle className="text-base">{title}</CardTitle></CardHeader>
      <CardContent>
        {count === 0 ? <p className="text-sm text-muted-foreground">{empty}</p> : <ul className="space-y-2 text-sm">{children}</ul>}
      </CardContent>
    </Card>
  );
};

const BriefList: React.FC<{ title: string; items: BookingBrief[]; empty: string }> = ({ title, items, empty }) => (
  <ListCard title={title} empty={empty}>
    {items.map((b) => (
      <li key={b.id} className="flex flex-wrap items-center justify-between gap-2 border-b pb-2 last:border-0 last:pb-0">
        <div className="min-w-0">
          <p className="truncate text-sm">{b.pickup_address} → {b.destination}</p>
          <p className="text-xs text-muted-foreground">Đi {formatVnDateTime(b.departure_time)} · tạo {formatVnDateTime(b.created_at)} · {b.passenger_count} khách</p>
        </div>
        <BookingStatusBadge status={b.status} showIcon={false} />
      </li>
    ))}
  </ListCard>
);

const AIPanel: React.FC<{
  question: string;
  setQuestion: (q: string) => void;
  asking: boolean;
  answer: BookingAnalyticsAnswer | null;
  error: AIErrorInfo | null;
  onAsk: (q: string) => void;
  disabled: boolean;
}> = ({ question, setQuestion, asking, answer, error, onAsk, disabled }) => (
  <Card>
    <CardHeader className="pb-2">
      <CardTitle className="text-base flex items-center gap-2"><Bot className="h-4 w-4 text-primary" aria-hidden /> Hỏi AI về số liệu</CardTitle>
      <CardDescription className="text-xs">AI chỉ nhận số liệu tổng hợp của kỳ đang chọn, không nhận tên, số điện thoại hay địa chỉ khách.</CardDescription>
    </CardHeader>
    <CardContent className="space-y-3">
      <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); onAsk(question); }}>
        <label htmlFor="ba-question" className="sr-only">Câu hỏi</label>
        <Input id="ba-question" value={question} maxLength={500} placeholder="Ví dụ: Ngày nào có nhiều đơn nhất?" onChange={(e) => setQuestion(e.target.value)} disabled={disabled} />
        <Button type="submit" size="icon" aria-label="Hỏi" disabled={asking || disabled || question.trim().length < 3}>
          {asking ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> : <Send className="h-4 w-4" aria-hidden />}
        </Button>
      </form>
      <div className="flex flex-wrap gap-1.5">
        {(answer?.follow_up_questions.length ? answer.follow_up_questions : QUESTIONS).map((q) => (
          <button key={q} type="button" onClick={() => onAsk(q)} disabled={asking || disabled}
            className="rounded-full border px-2.5 py-1 text-left text-xs text-muted-foreground hover:bg-accent disabled:opacity-50">{q}</button>
        ))}
      </div>
      <div aria-live="polite" className="space-y-3">
        {asking && <p className="text-xs text-muted-foreground flex items-center gap-1.5"><Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden /> AI đang đọc số liệu…</p>}
        {error && !asking && (
          <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-300">
            <p className="font-medium">{error.title}</p>
            <p>{error.message} Số liệu và biểu đồ vẫn dùng được khi AI không khả dụng.</p>
          </div>
        )}
        {answer && !asking && (
          <div className="space-y-2 rounded-lg bg-muted/50 p-3 text-sm">
            <p className="text-xs text-muted-foreground">Hỏi: {answer.question}</p>
            <p className="whitespace-pre-line">{answer.answer}</p>
            {!answer.answerable && <p className="text-xs text-amber-700 dark:text-amber-300">AI cho biết dữ liệu hiện có chưa đủ để trả lời đầy đủ.</p>}
            {answer.unverified_numbers.length > 0 && (
              <p className="flex gap-1.5 text-xs text-amber-800 dark:text-amber-300">
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
                Các số sau không có trong dữ liệu gốc, đừng dùng khi chưa kiểm tra: {answer.unverified_numbers.join(', ')}
              </p>
            )}
            {answer.cited_metrics.length > 0 && (
              <div>
                <p className="flex items-center gap-1 text-xs font-medium text-foreground"><CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" aria-hidden /> Số liệu gốc AI đã dùng</p>
                <ul className="mt-1 space-y-0.5 text-xs">
                  {answer.cited_metrics.map((m) => (
                    <li key={m.key} className="flex justify-between gap-3"><span className="text-muted-foreground">{m.label}</span><span className="tabular-nums">{m.value}</span></li>
                  ))}
                </ul>
              </div>
            )}
            {answer.previous_period && (
              <div className="rounded-md border bg-background p-2 text-xs">
                <p className="font-medium text-foreground">So với kỳ trước ({vnDate(answer.previous_period.date_from)}–{vnDate(answer.previous_period.date_to)})</p>
                <p className="mt-0.5 tabular-nums text-muted-foreground">
                  {answer.analytics.total_bookings} đơn so với {answer.previous_period.total_bookings} đơn
                  {' · '}chênh lệch {answer.previous_period.total_change > 0 ? '+' : ''}{answer.previous_period.total_change}
                  {answer.previous_period.total_percent_change !== null
                    ? ` (${Number(answer.previous_period.total_percent_change) > 0 ? '+' : ''}${answer.previous_period.total_percent_change}%)`
                    : ' (kỳ trước không có đơn, không tính phần trăm)'}
                </p>
              </div>
            )}
            <p className="text-[11px] text-muted-foreground">
              Phạm vi dữ liệu: {vnDate(answer.analytics.date_from)}–{vnDate(answer.analytics.date_to)} theo {answer.analytics.basis === 'created' ? 'ngày tạo đơn' : 'ngày khởi hành'}, lấy lúc {formatVnDateTime(answer.analytics.generated_at)}.
              {' '}Mô hình: {answer.model}. Câu trả lời là diễn giải, không phải số liệu chính thức.
            </p>
          </div>
        )}
      </div>
    </CardContent>
  </Card>
);

const FEATURE_LABEL: Record<string, string> = {
  parse_booking: 'Trợ lý lập chuyến (nhân viên)',
  customer_booking_draft: 'Trợ lý đặt xe (khách hàng)',
  booking_analytics: 'Hỏi AI về số liệu',
};

const UsageCard: React.FC<{ usage: AIUsageResponse }> = ({ usage }) => (
  <Card>
    <CardHeader className="pb-2">
      <CardTitle className="text-base">Mức dùng AI (chỉ ADMIN)</CardTitle>
      <CardDescription className="text-xs">
        Từ {formatVnDateTime(usage.since)} · mỗi {Math.round(usage.rate_limit_window_seconds / 60)} phút tối đa {usage.rate_limit_per_user || 'không giới hạn'} yêu cầu/người
        {usage.rate_limit_per_ip ? ` và ${usage.rate_limit_per_ip} yêu cầu/địa chỉ IP` : ''}
        {usage.max_output_tokens ? ` · tối đa ${usage.max_output_tokens.toLocaleString('vi-VN')} token trả lời` : ''}
        {usage.dedup_ttl_seconds ? ` · yêu cầu giống hệt trong ${usage.dedup_ttl_seconds} giây được dùng lại, không tính token` : ''}. {usage.note}
      </CardDescription>
    </CardHeader>
    <CardContent>
      {usage.rows.length === 0 ? (
        <p className="text-sm text-muted-foreground">Chưa có lần gọi AI nào.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="text-muted-foreground">
              <tr className="text-left"><th className="py-1 pr-3 font-medium">Chức năng</th><th className="py-1 pr-3 font-medium">Mô hình</th><th className="py-1 pr-3 text-right font-medium">Lần gọi</th><th className="py-1 pr-3 text-right font-medium">Dùng lại</th><th className="py-1 pr-3 text-right font-medium">Lỗi</th><th className="py-1 text-right font-medium">Token</th></tr>
            </thead>
            <tbody>
              {usage.rows.map((r) => (
                <tr key={`${r.feature}-${r.model}`} className="border-t">
                  <td className="py-1 pr-3">{FEATURE_LABEL[r.feature] ?? r.feature}</td>
                  <td className="py-1 pr-3 font-mono">{r.model}</td>
                  <td className="py-1 pr-3 text-right tabular-nums">{r.calls}</td>
                  <td className="py-1 pr-3 text-right tabular-nums">{r.reused_calls ?? 0}</td>
                  <td className="py-1 pr-3 text-right tabular-nums">{r.failures}</td>
                  <td className="py-1 text-right tabular-nums">{r.total_tokens.toLocaleString('vi-VN')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </CardContent>
  </Card>
);
