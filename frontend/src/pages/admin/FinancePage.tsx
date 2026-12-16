import React, { useCallback, useEffect, useState } from 'react';
import { CircleDollarSign, Loader2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { useAuth } from '@/context/AuthContext';
import { priceRuleService, type PriceRule } from '@/services/finance';
import { PaymentsSection } from '@/components/domain/payments-section';
import { RefundsSection } from '@/components/domain/refunds-section';

export const FinancePage: React.FC = () => {
  const { user } = useAuth();
  const isAdmin = user?.role?.toUpperCase() === 'ADMIN';
  const [rules, setRules] = useState<PriceRule[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  // Bumped when a refund changes on the server so payments re-read their
  // totals and status from the API (TASK 18.2).
  const [paymentsRefreshKey, setPaymentsRefreshKey] = useState(0);
  const handlePaymentChanged = useCallback(() => setPaymentsRefreshKey(k => k + 1), []);
  const [ruleForm, setRuleForm] = useState({ selector: 'type', vehicleType: '', seats: '', payload: '{}', active: true });

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      // Payments (TASK 18.1) and refunds (TASK 18.2) load in their own sections.
      const rulePage = await priceRuleService.list();
      setRules(rulePage.items);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Không tải được dữ liệu tài chính');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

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

      <PaymentsSection refreshKey={paymentsRefreshKey} />

      <RefundsSection onPaymentChanged={handlePaymentChanged} />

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
