import React, { useCallback, useEffect, useRef, useState } from 'react';
import { IdCard, Search } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { Input } from '@/components/ui/input';
import { Select } from '@/components/ui/select';
import { TableSkeleton } from '@/components/ui/skeleton';
import { Textarea } from '@/components/ui/textarea';
import { useToast } from '@/components/ui/toast';
import { getErrorMessage } from '@/lib/api-client';
import { formatVnDateTime } from '@/services/ai';
import { ROLE_LABELS } from '@/services/users';
import {
  APPLICATION_STATUS_LABELS,
  driverApplicationService,
  type DriverApplication,
} from '@/services/driver-applications';
import { ApplicationStatusBadge } from '@/pages/public/DriverApplicationPages';

/**
 * ADMIN review of driver applications (TASK 21). The backend refuses STAFF
 * and others; the route and nav link are ADMIN-only as well. Approval turns
 * the CUSTOMER account into a DRIVER and creates an INACTIVE driver profile
 * in one transaction; rejection needs a reason and leaves the role alone.
 */

const PAGE_SIZE = 20;
const MIN_REASON = 5;

type Decision = { kind: 'approve' | 'reject'; application: DriverApplication };

export const DriverApplicationsPage: React.FC = () => {
  const { toast } = useToast();
  const [status, setStatus] = useState('PENDING');
  const [search, setSearch] = useState('');
  const [debounced, setDebounced] = useState('');
  const [skip, setSkip] = useState(0);
  const [items, setItems] = useState<DriverApplication[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [decision, setDecision] = useState<Decision | null>(null);
  const [text, setText] = useState('');
  const [textError, setTextError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const inFlight = useRef(false);

  useEffect(() => {
    const t = window.setTimeout(() => setDebounced(search.trim()), 300);
    return () => window.clearTimeout(t);
  }, [search]);
  useEffect(() => { setSkip(0); }, [status, debounced]);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await driverApplicationService.list({ status: status || undefined, search: debounced || undefined, skip, limit: PAGE_SIZE });
      setItems(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(getErrorMessage(err, 'Không tải được danh sách đơn.'));
    } finally {
      setLoading(false);
    }
  }, [status, debounced, skip]);

  useEffect(() => { void load(); }, [load]);

  const open = (kind: Decision['kind'], application: DriverApplication) => {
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
      if (decision.kind === 'approve') {
        await driverApplicationService.approve(application.id, text);
        toast('success', `Đã duyệt đơn của ${application.fullName}. Hồ sơ tài xế đang ở trạng thái chờ kích hoạt.`);
      } else {
        await driverApplicationService.reject(application.id, text);
        toast('success', `Đã từ chối đơn của ${application.fullName}`);
      }
      setDecision(null);
      await load();
    } catch (err) {
      setTextError(getErrorMessage(err, 'Không xử lý được đơn'));
    } finally {
      inFlight.current = false;
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Đơn đăng ký tài xế</h1>
        <p className="text-sm text-muted-foreground">Khách hàng đăng ký làm tài xế. Duyệt đơn sẽ đổi vai trò tài khoản sang Tài xế và tạo hồ sơ tài xế chờ kích hoạt.</p>
      </div>

      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" aria-hidden />
          <Input aria-label="Tìm theo tên, SĐT, email, số GPLX" placeholder="Tìm theo tên, SĐT, email, số GPLX" className="pl-8" value={search} onChange={(e) => setSearch(e.target.value)} maxLength={100} />
        </div>
        <Select aria-label="Lọc theo trạng thái" value={status} onChange={(e) => setStatus(e.target.value)} className="sm:w-48">
          <option value="">Tất cả trạng thái</option>
          {Object.entries(APPLICATION_STATUS_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </Select>
      </div>

      {loading ? (
        <TableSkeleton rows={4} columns={4} label="Đang tải đơn" />
      ) : error ? (
        <ErrorState message={error} onRetry={() => void load()} />
      ) : items.length === 0 ? (
        <EmptyState icon={IdCard} title="Không có đơn nào" description={status || debounced ? 'Thử đổi bộ lọc hoặc từ khóa.' : 'Chưa có khách hàng nào gửi đơn.'} />
      ) : (
        <ul className="space-y-3">
          {items.map((a) => (
            <li key={a.id}>
              <Card>
                <CardContent className="p-4 space-y-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="font-semibold text-foreground">{a.fullName}</p>
                      <p className="text-xs text-muted-foreground"><span className="break-all">{a.applicantEmail}</span> ·{a.phone} · tài khoản hiện là {ROLE_LABELS[a.applicantRole ?? ''] ?? a.applicantRole}</p>
                    </div>
                    <ApplicationStatusBadge status={a.status} />
                  </div>
                  <dl className="grid grid-cols-[auto_1fr] sm:grid-cols-[auto_1fr_auto_1fr] gap-x-4 gap-y-1 text-sm">
                    <dt className="text-muted-foreground">Số GPLX</dt><dd className="font-mono">{a.licenseNumber}</dd>
                    <dt className="text-muted-foreground">Hạng</dt><dd>{a.licenseClass}</dd>
                    <dt className="text-muted-foreground">Hết hạn</dt><dd>{a.licenseExpiry.split('-').reverse().join('/')}</dd>
                    <dt className="text-muted-foreground">Kinh nghiệm</dt><dd>{a.experienceYears} năm</dd>
                    <dt className="text-muted-foreground">Gửi lúc</dt><dd>{formatVnDateTime(a.createdAt)}</dd>
                    {a.reviewedAt && <><dt className="text-muted-foreground">Xử lý</dt><dd>{formatVnDateTime(a.reviewedAt)}{a.reviewerName ? ` · ${a.reviewerName}` : ''}</dd></>}
                  </dl>
                  {a.note && <p className="rounded-md bg-muted/40 p-2 text-sm whitespace-pre-line"><span className="text-muted-foreground">Ghi chú của ứng viên: </span>{a.note}</p>}
                  {a.decisionReason && <p className="text-sm whitespace-pre-line"><span className="text-muted-foreground">{a.status === 'REJECTED' ? 'Lý do từ chối: ' : 'Ghi chú xử lý: '}</span>{a.decisionReason}</p>}
                  {a.status === 'PENDING' && (
                    <div className="flex flex-wrap justify-end gap-2">
                      <Button size="sm" variant="outline" onClick={() => open('reject', a)}>Từ chối</Button>
                      <Button size="sm" onClick={() => open('approve', a)}>Duyệt</Button>
                    </div>
                  )}
                </CardContent>
              </Card>
            </li>
          ))}
        </ul>
      )}

      {total > PAGE_SIZE && (
        <div className="flex items-center justify-between text-xs text-muted-foreground">
          <span>{skip + 1}–{Math.min(skip + PAGE_SIZE, total)} / {total}</span>
          <div className="flex gap-2">
            <Button size="sm" variant="outline" disabled={skip === 0 || loading} onClick={() => setSkip(Math.max(0, skip - PAGE_SIZE))}>Trước</Button>
            <Button size="sm" variant="outline" disabled={skip + PAGE_SIZE >= total || loading} onClick={() => setSkip(skip + PAGE_SIZE)}>Sau</Button>
          </div>
        </div>
      )}

      <Dialog open={Boolean(decision)} onOpenChange={(o) => { if (!o && !saving) setDecision(null); }}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>{decision?.kind === 'approve' ? 'Duyệt đơn đăng ký tài xế?' : 'Từ chối đơn đăng ký tài xế?'}</DialogTitle>
          </DialogHeader>
          {decision && (
            <div className="space-y-3 text-sm">
              <p className="text-muted-foreground">
                {decision.kind === 'approve'
                  ? <>Tài khoản <span className="font-medium text-foreground">{decision.application.applicantEmail}</span> sẽ chuyển từ Khách hàng sang Tài xế. Hồ sơ tài xế được tạo ở trạng thái <span className="font-medium text-foreground">chờ kích hoạt</span>; lịch sử đặt xe được giữ nguyên.</>
                  : <>Vai trò tài khoản không thay đổi. Ứng viên sẽ thấy lý do bên dưới.</>}
              </p>
              <div className="space-y-1.5">
                <label htmlFor="da-decision-text" className="text-xs font-medium">{decision.kind === 'approve' ? 'Ghi chú (không bắt buộc)' : 'Lý do từ chối *'}</label>
                <Textarea id="da-decision-text" rows={3} maxLength={1000} value={text}
                  onChange={(e) => { setText(e.target.value); setTextError(null); }}
                  aria-invalid={Boolean(textError) || undefined} aria-describedby={textError ? 'da-decision-error' : undefined} />
                {textError && <p id="da-decision-error" role="alert" className="text-xs text-rose-600 dark:text-rose-400">{textError}</p>}
              </div>
            </div>
          )}
          <DialogFooter>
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
