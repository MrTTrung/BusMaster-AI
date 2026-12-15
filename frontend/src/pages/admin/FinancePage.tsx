import React, { useCallback, useEffect, useState } from 'react';
import { CircleDollarSign, Loader2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { useAuth } from '@/context/AuthContext';
import { paymentService, refundService, type PaymentRecord, type RefundRecord } from '@/services/payments';
import { priceRuleService, type PriceRule } from '@/services/finance';

const REFUND_NEXT: Record<string, Array<'APPROVED' | 'REJECTED' | 'SUCCEEDED' | 'FAILED'>> = {
  PENDING: ['APPROVED', 'REJECTED'],
  APPROVED: ['SUCCEEDED', 'FAILED'],
};

export const FinancePage: React.FC = () => {
  const { user } = useAuth();
  const isAdmin = user?.role?.toUpperCase() === 'ADMIN';
  const [payments, setPayments] = useState<PaymentRecord[]>([]);
  const [refunds, setRefunds] = useState<RefundRecord[]>([]);
  const [rules, setRules] = useState<PriceRule[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [paymentForm, setPaymentForm] = useState({
    bookingId: '', amount: '', method: '', type: '', date: '', status: '',
  });
  const [refundForm, setRefundForm] = useState({ paymentId: '', amount: '' });
  const [ruleForm, setRuleForm] = useState({ selector: 'type', vehicleType: '', seats: '', payload: '{}', active: true });

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [paymentPage, refundPage, rulePage] = await Promise.all([
        paymentService.list(),
        refundService.list(),
        priceRuleService.list(),
      ]);
      setPayments(paymentPage.items);
      setRefunds(refundPage.items);
      setRules(rulePage.items);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Không tải được dữ liệu tài chính');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const createPayment = async () => {
    setError(null);
    try {
      await paymentService.create({
        bookingId: paymentForm.bookingId.trim(),
        amount: paymentForm.amount.trim(),
        paymentMethod: paymentForm.method.trim(),
        paymentType: paymentForm.type.trim(),
        paymentDate: new Date(paymentForm.date).toISOString(),
        status: paymentForm.status.trim(),
      });
      setNotice('Đã ghi nhận thanh toán.');
      await load();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Không ghi được thanh toán');
    }
  };

  const createRefund = async () => {
    setError(null);
    try {
      await refundService.create(refundForm.paymentId.trim(), refundForm.amount.trim());
      setNotice('Đã tạo yêu cầu hoàn tiền ở trạng thái PENDING.');
      await load();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Không tạo được hoàn tiền');
    }
  };

  const createRule = async () => {
    setError(null);
    let payload: Record<string, unknown>;
    try {
      const parsed: unknown = JSON.parse(ruleForm.payload);
      if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) throw new Error('rule_payload phải là object JSON');
      payload = parsed as Record<string, unknown>;
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'JSON không hợp lệ');
      return;
    }
    try {
      await priceRuleService.create({
        vehicleType: ruleForm.selector === 'type' ? ruleForm.vehicleType.trim() : undefined,
        seatCapacity: ruleForm.selector === 'seats' ? Number(ruleForm.seats) : undefined,
        rulePayload: payload,
        isActive: ruleForm.active,
      });
      setNotice('Đã lưu quy tắc. Nội dung payload không được diễn giải thành công thức giá.');
      await load();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Không lưu được quy tắc');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold flex items-center gap-2"><CircleDollarSign className="w-5 h-5 text-primary" /> Thanh toán, hoàn tiền và quy tắc giá</h1>
        <p className="text-xs text-muted-foreground mt-1">Không có cổng thanh toán, không tự đánh dấu thành công, không tính công nợ.</p>
      </div>
      {error && <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</div>}
      {notice && <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">{notice}</div>}
      {loading && <div className="flex justify-center py-8"><Loader2 className="w-6 h-6 animate-spin" /></div>}

      <Card>
        <CardHeader><CardTitle className="text-sm">Ghi nhận thanh toán</CardTitle></CardHeader>
        <CardContent className="grid gap-2 md:grid-cols-3">
          <Input placeholder="booking_id" aria-label="Mã đơn đặt (booking_id)" value={paymentForm.bookingId} onChange={(e) => setPaymentForm((f) => ({ ...f, bookingId: e.target.value }))} />
          <Input placeholder="Số tiền" aria-label="Số tiền thanh toán" value={paymentForm.amount} onChange={(e) => setPaymentForm((f) => ({ ...f, amount: e.target.value }))} />
          <Input placeholder="Phương thức" aria-label="Phương thức thanh toán" value={paymentForm.method} onChange={(e) => setPaymentForm((f) => ({ ...f, method: e.target.value }))} />
          <Input placeholder="Loại thanh toán" aria-label="Loại thanh toán" value={paymentForm.type} onChange={(e) => setPaymentForm((f) => ({ ...f, type: e.target.value }))} />
          <Input type="datetime-local" aria-label="Thời điểm thanh toán" value={paymentForm.date} onChange={(e) => setPaymentForm((f) => ({ ...f, date: e.target.value }))} />
          <Input placeholder="Trạng thái" aria-label="Trạng thái thanh toán" value={paymentForm.status} onChange={(e) => setPaymentForm((f) => ({ ...f, status: e.target.value }))} />
          <Button onClick={() => void createPayment()}>Lưu thanh toán</Button>
        </CardContent>
      </Card>

      <div className="space-y-2">
        {payments.map((payment) => (
          <Card key={payment.id}>
            <CardContent className="p-3 text-xs space-y-1">
              <p className="font-semibold">{payment.amount} · {payment.status}</p>
              <p>Booking {payment.bookingId}</p>
              <p>Đã hoàn {payment.refundedAmount} · Đang giữ {payment.committedRefundAmount} · Còn có thể hoàn {payment.remainingRefundableAmount}</p>
            </CardContent>
          </Card>
        ))}
        {!loading && payments.length === 0 && <p className="text-sm text-muted-foreground">Chưa có thanh toán.</p>}
      </div>

      <Card>
        <CardHeader><CardTitle className="text-sm">Hoàn tiền</CardTitle></CardHeader>
        <CardContent className="space-y-3">
          <div className="grid gap-2 md:grid-cols-3">
            <Input placeholder="payment_id" aria-label="Mã thanh toán (payment_id)" value={refundForm.paymentId} onChange={(e) => setRefundForm((f) => ({ ...f, paymentId: e.target.value }))} />
            <Input placeholder="Số tiền" aria-label="Số tiền hoàn" value={refundForm.amount} onChange={(e) => setRefundForm((f) => ({ ...f, amount: e.target.value }))} />
            <Button variant="outline" onClick={() => void createRefund()}>Tạo yêu cầu</Button>
          </div>
          {refunds.map((refund) => (
            <div key={refund.id} className="flex flex-wrap items-center gap-2 text-xs border rounded-md p-2">
              <span className="font-mono">{refund.amount}</span>
              <span>{refund.status}</span>
              <span className="text-muted-foreground">{refund.paymentId}</span>
              {(REFUND_NEXT[refund.status] || []).map((status) => (
                <Button key={status} size="sm" variant="outline" onClick={() => void refundService.updateStatus(refund.id, status).then(load).catch((err: unknown) => setError(err instanceof Error ? err.message : 'Không đổi được trạng thái hoàn tiền'))}>
                  {status}
                </Button>
              ))}
            </div>
          ))}
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle className="text-sm">Quy tắc giá</CardTitle></CardHeader>
        <CardContent className="space-y-3">
          {rules.map((rule) => (
            <div key={rule.id} className="border rounded-md p-3 text-xs space-y-1">
              <p>{rule.vehicleType || `${rule.seatCapacity} chỗ`} · {rule.isActive ? 'đang dùng' : 'ngừng'}</p>
              <pre className="overflow-auto bg-muted/40 p-2 rounded">{JSON.stringify(rule.rulePayload)}</pre>
              {isAdmin && (
                <Button size="sm" variant="outline" onClick={() => void priceRuleService.setActive(rule.id, !rule.isActive).then(load).catch((err: unknown) => setError(err instanceof Error ? err.message : 'Không đổi được trạng thái quy tắc'))}>
                  {rule.isActive ? 'Ngừng dùng' : 'Dùng lại'}
                </Button>
              )}
            </div>
          ))}
          {isAdmin ? (
            <div className="grid gap-2">
              <div className="flex gap-3 text-xs">
                <label><input type="radio" checked={ruleForm.selector === 'type'} onChange={() => setRuleForm((f) => ({ ...f, selector: 'type' }))} /> Theo loại xe</label>
                <label><input type="radio" checked={ruleForm.selector === 'seats'} onChange={() => setRuleForm((f) => ({ ...f, selector: 'seats' }))} /> Theo số chỗ</label>
              </div>
              {ruleForm.selector === 'type'
                ? <Input placeholder="vehicle_type" aria-label="Loại xe áp dụng (vehicle_type)" value={ruleForm.vehicleType} onChange={(e) => setRuleForm((f) => ({ ...f, vehicleType: e.target.value }))} />
                : <Input placeholder="seat_capacity" aria-label="Số chỗ áp dụng (seat_capacity)" value={ruleForm.seats} onChange={(e) => setRuleForm((f) => ({ ...f, seats: e.target.value }))} />}
              <textarea className="min-h-24 rounded-md border bg-background p-2 text-xs font-mono" aria-label="Nội dung quy tắc giá (JSON)" value={ruleForm.payload} onChange={(e) => setRuleForm((f) => ({ ...f, payload: e.target.value }))} />
              <label className="text-xs flex items-center gap-2">
                <input type="checkbox" checked={ruleForm.active} onChange={(e) => setRuleForm((f) => ({ ...f, active: e.target.checked }))} />
                is_active
              </label>
              <Button onClick={() => void createRule()}>Lưu quy tắc</Button>
            </div>
          ) : (
            <p className="text-xs text-muted-foreground">STAFF xem được quy tắc. Chỉ ADMIN tạo và đổi trạng thái.</p>
          )}
        </CardContent>
      </Card>
    </div>
  );
};
