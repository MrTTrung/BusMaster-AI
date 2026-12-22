import React, { useCallback, useEffect, useRef, useState } from 'react';
import { PageHeader } from '@/components/layout/PageHeader';
import { ChevronRight, IdCard, Search } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { Input } from '@/components/ui/input';
import { Pagination } from '@/components/ui/pagination';
import { Select } from '@/components/ui/select';
import { Sheet, SheetContent, SheetDescription, SheetTitle } from '@/components/ui/sheet';
import { TableSkeleton } from '@/components/ui/skeleton';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { Textarea } from '@/components/ui/textarea';
import { useToast } from '@/components/ui/toast';
import { ApplicationStatusBadge, ApplicationTimeline, formatIsoDate } from '@/components/domain/driver-application';
import { getErrorMessage } from '@/lib/api-client';
import { useMediaQuery } from '@/lib/use-media-query';
import { cn } from '@/lib/utils';
import { formatVnDateTime } from '@/services/ai';
import { ROLE_LABELS } from '@/services/users';
import { APPLICATION_STATUS_LABELS, driverApplicationService, type DriverApplication } from '@/services/driver-applications';

/**
 * ADMIN review of driver applications (TASK 21, redesigned TASK 22). The
 * backend refuses STAFF and others; the route and nav link are ADMIN-only as
 * well. Approval turns the CUSTOMER account into a DRIVER and creates an
 * INACTIVE driver profile in one transaction; rejection needs a reason and
 * leaves the role alone. Every status shown comes from the API response.
 */

const PAGE_SIZE = 20;
const MIN_REASON = 5;
const COUNTED = ['', 'PENDING', 'APPROVED', 'REJECTED'] as const;
type Counts = Partial<Record<(typeof COUNTED)[number], number>>;
type Decision = { kind: 'approve' | 'reject'; application: DriverApplication };

const roleLabel = (role?: string | null) => (role ? ROLE_LABELS[role] ?? role : '—');

const Detail: React.FC<{ rows: [string, React.ReactNode][] }> = ({ rows }) => (
  <dl className="grid grid-cols-[120px_minmax(0,1fr)] gap-x-4 gap-y-2 text-sm">
    {rows.map(([k, v]) => (
      <React.Fragment key={k}><dt className="text-muted-foreground">{k}</dt><dd className="min-w-0 break-words text-foreground">{v}</dd></React.Fragment>
    ))}
  </dl>
);

export const DriverApplicationsPage: React.FC = () => {
  const { toast } = useToast();
  const wide = useMediaQuery('(min-width: 1280px)');
  const [status, setStatus] = useState('PENDING');
  const [search, setSearch] = useState('');
  const [debounced, setDebounced] = useState('');
  const [page, setPage] = useState(0);
  const [items, setItems] = useState<DriverApplication[]>([]);
  const [total, setTotal] = useState(0);
  const [counts, setCounts] = useState<Counts>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<DriverApplication | null>(null);
  const [decision, setDecision] = useState<Decision | null>(null);
  const [text, setText] = useState('');
  const [textError, setTextError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  // Synchronous guard: a double click must not send a second decision.
  const inFlight = useRef(false);

  useEffect(() => {
    const t = window.setTimeout(() => setDebounced(search.trim()), 300);
    return () => window.clearTimeout(t);
  }, [search]);
  useEffect(() => { setPage(0); }, [status, debounced]);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await driverApplicationService.list({ status: status || undefined, search: debounced || undefined, skip: page * PAGE_SIZE, limit: PAGE_SIZE });
      setItems(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(getErrorMessage(err, 'Không tải được danh sách đơn.'));
    } finally {
      setLoading(false);
    }
  }, [status, debounced, page]);

  // Totals per status come from the API's `total` (limit=1); a failed count shows "—", never a guess.
  const loadCounts = useCallback(async () => {
    const results = await Promise.allSettled(COUNTED.map((s) => driverApplicationService.list({ status: s || undefined, limit: 1 })));
    const next: Counts = {};
    results.forEach((r, i) => { if (r.status === 'fulfilled') next[COUNTED[i]] = r.value.total; });
    setCounts(next);
  }, []);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => { void loadCounts(); }, [loadCounts]);

  const openDecision = (kind: Decision['kind'], application: DriverApplication) => {
    setDecision({ kind, application });
    setText('');
    setTextError(null);
  };

  const confirm = async () => {
    if (!decision || inFlight.current) return;
    if (decision.kind === 'reject' && text.trim().length < MIN_REASON) {
      setTextError(`Lý do từ chối tối thiểu ${MIN_REASON} ký tự`);
      return;
    }
    inFlight.current = true;
    setSaving(true);
    try {
      const { application } = decision;
      const updated = decision.kind === 'approve'
        ? await driverApplicationService.approve(application.id, text)
        : await driverApplicationService.reject(application.id, text);
      toast('success', decision.kind === 'approve'
        ? `Đã duyệt đơn của ${application.fullName}. Hồ sơ tài xế đang chờ kích hoạt.`
        : `Đã từ chối đơn của ${application.fullName}`);
      setDecision(null);
      setSelected(updated); // the panel shows the status the backend returned
      await Promise.all([load(), loadCounts()]);
    } catch (err) {
      setTextError(getErrorMessage(err, 'Không xử lý được đơn'));
    } finally {
      inFlight.current = false;
      setSaving(false);
    }
  };

  const kpis: { key: (typeof COUNTED)[number]; label: string; tone: string }[] = [
    { key: '', label: 'Tổng số đơn', tone: 'bg-slate-400' },
    { key: 'PENDING', label: 'Chờ duyệt', tone: 'bg-amber-500' },
    { key: 'APPROVED', label: 'Đã duyệt', tone: 'bg-emerald-600' },
    { key: 'REJECTED', label: 'Từ chối', tone: 'bg-rose-600' },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Đơn đăng ký tài xế"
        breadcrumb={[{ label: 'Quản trị' }]}
        description="Duyệt đơn sẽ đổi vai trò tài khoản sang Tài xế và tạo hồ sơ tài xế chờ kích hoạt. Từ chối không đổi vai trò."
      />

      {/* Counts double as status filters. */}
      <div className="grid grid-cols-2 overflow-hidden rounded-xl border bg-card md:grid-cols-4" role="group" aria-label="Số đơn theo trạng thái">
        {kpis.map((k, i) => (
          <button key={k.label} type="button" onClick={() => setStatus(k.key)} aria-pressed={status === k.key}
            className={cn('flex flex-col items-start gap-1 px-4 py-3.5 text-left transition-colors hover:bg-muted/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring',
              i % 2 === 1 && 'border-l', i >= 2 && 'border-t md:border-t-0', i === 2 && 'md:border-l',
              status === k.key && 'bg-muted/60')}>
            <span className="flex items-center gap-2 text-xs font-medium text-muted-foreground"><span className={cn('h-2 w-2 rounded-full', k.tone)} aria-hidden="true" />{k.label}</span>
            <span className="text-2xl font-semibold tabular-nums text-foreground">{counts[k.key] ?? '—'}</span>
          </button>
        ))}
      </div>

      <div className="flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
          <Input aria-label="Tìm theo tên, SĐT, email, số GPLX" placeholder="Tìm theo tên, SĐT, email, số GPLX" className="h-10 pl-9" value={search} onChange={(e) => setSearch(e.target.value)} maxLength={100} />
        </div>
        <Select aria-label="Lọc theo trạng thái" value={status} onChange={(e) => setStatus(e.target.value)} className="h-10 sm:w-52">
          <option value="">Tất cả trạng thái</option>
          {Object.entries(APPLICATION_STATUS_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </Select>
      </div>

      {loading ? (
        <TableSkeleton rows={5} columns={wide ? 7 : 3} label="Đang tải đơn" />
      ) : error ? (
        <ErrorState message={error} onRetry={() => void load()} />
      ) : items.length === 0 ? (
        <EmptyState icon={IdCard} title="Không có đơn nào" description={status || debounced ? 'Thử đổi bộ lọc hoặc từ khóa.' : 'Chưa có khách hàng nào gửi đơn.'} />
      ) : wide ? (
        <div className="overflow-hidden rounded-xl border bg-card">
          <Table>
            <TableHeader>
              <TableRow className="bg-muted/40 hover:bg-muted/40">
                <TableHead>Ứng viên</TableHead>
                <TableHead>Số điện thoại</TableHead>
                <TableHead>Giấy phép</TableHead>
                <TableHead className="text-right">Kinh nghiệm</TableHead>
                <TableHead>Ngày gửi</TableHead>
                <TableHead>Trạng thái</TableHead>
                <TableHead><span className="sr-only">Thao tác</span></TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {items.map((a) => (
                <TableRow key={a.id} onClick={() => setSelected(a)} className="cursor-pointer">
                  <TableCell>
                    <p className="font-medium text-foreground">{a.fullName}</p>
                    <p className="text-xs text-muted-foreground">{a.applicantEmail}</p>
                  </TableCell>
                  <TableCell className="tabular-nums">{a.phone}</TableCell>
                  <TableCell>
                    <p className="font-mono text-sm">{a.licenseNumber}</p>
                    <p className="text-xs text-muted-foreground">Hạng {a.licenseClass} · HH {formatIsoDate(a.licenseExpiry)}</p>
                  </TableCell>
                  <TableCell className="text-right tabular-nums">{a.experienceYears} năm</TableCell>
                  <TableCell className="whitespace-nowrap text-sm">{formatVnDateTime(a.createdAt)}</TableCell>
                  <TableCell><ApplicationStatusBadge status={a.status} /></TableCell>
                  <TableCell className="text-right">
                    <Button size="sm" variant="ghost" onClick={(e) => { e.stopPropagation(); setSelected(a); }} aria-label={`Xem đơn của ${a.fullName}`}>
                      Xem <ChevronRight className="ml-1 h-4 w-4" aria-hidden="true" />
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      ) : (
        <ul className="divide-y overflow-hidden rounded-xl border bg-card">
          {items.map((a) => (
            <li key={a.id}>
              <button type="button" onClick={() => setSelected(a)} className="flex w-full items-start justify-between gap-3 px-4 py-3.5 text-left transition-colors hover:bg-muted/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring">
                <span className="min-w-0 space-y-0.5">
                  <span className="block font-medium text-foreground">{a.fullName}</span>
                  <span className="block text-xs text-muted-foreground">{a.phone} · <span className="break-all">{a.applicantEmail}</span></span>
                  <span className="block text-xs text-muted-foreground">GPLX <span className="font-mono">{a.licenseNumber}</span> · Hạng {a.licenseClass} · {a.experienceYears} năm · {formatVnDateTime(a.createdAt)}</span>
                </span>
                <span className="flex shrink-0 items-center gap-1"><ApplicationStatusBadge status={a.status} /><ChevronRight className="h-4 w-4 text-muted-foreground" aria-hidden="true" /></span>
              </button>
            </li>
          ))}
        </ul>
      )}

      {!loading && !error && total > 0 && (
        <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPageChange={setPage} disabled={loading} itemLabel="đơn" />
      )}

      <Sheet open={Boolean(selected)} onOpenChange={(o) => { if (!o && !saving) setSelected(null); }}>
        {selected && (
          <SheetContent
            header={<>
              <SheetTitle>{selected.fullName}</SheetTitle>
              <div className="flex flex-wrap items-center gap-2"><SheetDescription>Đơn gửi {formatVnDateTime(selected.createdAt)}</SheetDescription><ApplicationStatusBadge status={selected.status} /></div>
            </>}
            footer={selected.status === 'PENDING' ? (
              <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
                <Button variant="outline" onClick={() => openDecision('reject', selected)}>Từ chối</Button>
                <Button onClick={() => openDecision('approve', selected)}>Duyệt đơn</Button>
              </div>
            ) : undefined}
          >
            <div className="space-y-6">
              <section aria-labelledby="sh-account" className="space-y-3">
                <h3 id="sh-account" className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Tài khoản</h3>
                <Detail rows={[
                  ['Email', <span className="break-all">{selected.applicantEmail ?? '—'}</span>],
                  ['Số điện thoại', selected.phone],
                  ['Vai trò hiện tại', roleLabel(selected.applicantRole)],
                ]} />
              </section>
              <section aria-labelledby="sh-licence" className="space-y-3">
                <h3 id="sh-licence" className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Giấy phép & kinh nghiệm</h3>
                <Detail rows={[
                  ['Số giấy phép', <span className="font-mono">{selected.licenseNumber}</span>],
                  ['Hạng', selected.licenseClass],
                  ['Hết hạn', formatIsoDate(selected.licenseExpiry)],
                  ['Kinh nghiệm', `${selected.experienceYears} năm`],
                ]} />
                {selected.note && <p className="whitespace-pre-line rounded-lg bg-muted/50 p-3 text-sm"><span className="font-medium">Ghi chú của ứng viên: </span>{selected.note}</p>}
              </section>
              <section aria-labelledby="sh-progress" className="space-y-3">
                <h3 id="sh-progress" className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Tiến trình</h3>
                <ApplicationTimeline application={selected} />
                {selected.reviewedAt && (
                  <p className="text-sm text-muted-foreground">Xử lý {formatVnDateTime(selected.reviewedAt)}{selected.reviewerName ? ` bởi ${selected.reviewerName}` : ''}.</p>
                )}
                {selected.decisionReason && (
                  <p className="whitespace-pre-line text-sm"><span className="font-medium">{selected.status === 'REJECTED' ? 'Lý do từ chối: ' : 'Ghi chú xử lý: '}</span>{selected.decisionReason}</p>
                )}
              </section>
            </div>
          </SheetContent>
        )}
      </Sheet>

      <Dialog open={Boolean(decision)} onOpenChange={(o) => { if (!o && !saving) setDecision(null); }}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>{decision?.kind === 'approve' ? 'Duyệt đơn đăng ký tài xế?' : 'Từ chối đơn đăng ký tài xế?'}</DialogTitle>
            <DialogDescription>
              {decision?.kind === 'approve'
                ? 'Thao tác này thay đổi vai trò tài khoản và không tự hoàn tác.'
                : 'Vai trò tài khoản không thay đổi. Ứng viên sẽ thấy lý do bạn nhập.'}
            </DialogDescription>
          </DialogHeader>
          {decision && (
            <div className="space-y-4 text-sm">
              {decision.kind === 'approve' && (
                <div className="rounded-lg border bg-muted/40 p-3">
                  <p className="font-medium text-foreground break-all">{decision.application.applicantEmail}</p>
                  <p className="mt-2 flex flex-wrap items-center gap-2">
                    <span className="rounded-md border bg-background px-2 py-0.5 text-xs font-medium">{roleLabel(decision.application.applicantRole)}</span>
                    <ChevronRight className="h-4 w-4 text-muted-foreground" aria-label="chuyển sang" />
                    <span className="rounded-md border border-brand-blue/30 bg-brand-blue/10 px-2 py-0.5 text-xs font-medium text-brand-blue">Tài xế</span>
                  </p>
                  <p className="mt-2 text-muted-foreground">Hồ sơ tài xế được tạo ở trạng thái <span className="font-medium text-foreground">chờ kích hoạt</span>; lịch sử đặt xe được giữ nguyên.</p>
                </div>
              )}
              <div className="space-y-1.5">
                <label htmlFor="da-decision-text" className="text-sm font-medium">
                  {decision.kind === 'approve' ? 'Ghi chú (không bắt buộc)' : <>Lý do từ chối <span className="text-rose-600" aria-hidden="true">*</span></>}
                </label>
                <Textarea id="da-decision-text" rows={3} maxLength={1000} value={text}
                  onChange={(e) => { setText(e.target.value); setTextError(null); }}
                  aria-invalid={Boolean(textError) || undefined} aria-describedby={textError ? 'da-decision-error' : undefined} />
                {textError && <p id="da-decision-error" role="alert" className="text-xs text-rose-600 dark:text-rose-400">{textError}</p>}
              </div>
            </div>
          )}
          <DialogFooter className="gap-2">
            <Button variant="outline" onClick={() => setDecision(null)} disabled={saving}>Hủy</Button>
            <Button variant={decision?.kind === 'reject' ? 'destructive' : 'default'} onClick={() => void confirm()} isLoading={saving} disabled={saving}>
              {!saving && (decision?.kind === 'approve' ? 'Xác nhận duyệt' : 'Xác nhận từ chối')}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
