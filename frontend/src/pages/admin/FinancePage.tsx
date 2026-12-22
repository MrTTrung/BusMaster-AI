import React, { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { FileJson } from 'lucide-react';
import { PageHeader } from '@/components/layout/PageHeader';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { FormAlert, FormField } from '@/components/ui/form-field';
import { EmptyState } from '@/components/ui/empty-state';
import { ErrorState } from '@/components/ui/error-state';
import { Skeleton } from '@/components/ui/skeleton';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { useToast } from '@/components/ui/toast';
import { useAuth } from '@/context/AuthContext';
import { priceRuleService, type PriceRule } from '@/services/finance';
import { PaymentsSection } from '@/components/domain/payments-section';
import { RefundsSection } from '@/components/domain/refunds-section';
import { getErrorMessage } from '@/lib/api-client';

/*
 * Payments, refunds and price rules. There is no payment gateway: nothing is
 * marked successful automatically and no debt is computed. Price rule payloads
 * are stored as opaque JSON and never interpreted as a pricing formula (D-06).
 */

type Tab = 'payments' | 'refunds' | 'rules';
const TABS: Tab[] = ['payments', 'refunds', 'rules'];
const EMPTY_RULE = { selector: 'type' as 'type' | 'seats', vehicleType: '', seats: '', payload: '{}', active: true };

export const FinancePage: React.FC = () => {
  const { user } = useAuth();
  const isAdmin = user?.role?.toUpperCase() === 'ADMIN';
  const { toast } = useToast();
  const [params, setParams] = useSearchParams();
  const tab: Tab = TABS.includes(params.get('tab') as Tab) ? (params.get('tab') as Tab) : 'payments';

  const [rules, setRules] = useState<PriceRule[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  // Bumped when a refund changes on the server so payments re-read their
  // totals and status from the API (TASK 18.2).
  const [paymentsRefreshKey, setPaymentsRefreshKey] = useState(0);
  const handlePaymentChanged = useCallback(() => setPaymentsRefreshKey((k) => k + 1), []);
  const [ruleForm, setRuleForm] = useState(EMPTY_RULE);
  const [ruleTouched, setRuleTouched] = useState(false);
  const [ruleError, setRuleError] = useState<string | null>(null);
  const [savingRule, setSavingRule] = useState(false);
  const [togglingId, setTogglingId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const rulePage = await priceRuleService.list();
      setRules(rulePage.items);
    } catch (err: unknown) {
      setLoadError(getErrorMessage(err, 'Không tải được quy tắc giá.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  // Field checks mirror what the API accepts; the payload must be a JSON object.
  const payloadError = (() => {
    try {
      const parsed: unknown = JSON.parse(ruleForm.payload);
      return parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? undefined : 'Nội dung phải là một object JSON, ví dụ {}.';
    } catch {
      return 'JSON không hợp lệ.';
    }
  })();
  const seats = Number(ruleForm.seats);
  const selectorError =
    ruleForm.selector === 'type'
      ? ruleForm.vehicleType.trim() ? undefined : 'Nhập loại xe áp dụng.'
      : Number.isInteger(seats) && seats > 0 ? undefined : 'Số chỗ phải là số nguyên lớn hơn 0.';

  const createRule = async () => {
    setRuleTouched(true);
    if (payloadError || selectorError) return;
    setSavingRule(true);
    setRuleError(null);
    try {
      await priceRuleService.create({
        vehicleType: ruleForm.selector === 'type' ? ruleForm.vehicleType.trim() : undefined,
        seatCapacity: ruleForm.selector === 'seats' ? seats : undefined,
        rulePayload: JSON.parse(ruleForm.payload) as Record<string, unknown>,
        isActive: ruleForm.active,
      });
      toast('success', 'Đã lưu quy tắc. Nội dung không được diễn giải thành công thức giá.');
      setRuleForm(EMPTY_RULE);
      setRuleTouched(false);
      await load();
    } catch (err: unknown) {
      setRuleError(getErrorMessage(err, 'Không lưu được quy tắc.'));
    } finally {
      setSavingRule(false);
    }
  };

  const toggleRule = async (rule: PriceRule) => {
    setTogglingId(rule.id);
    try {
      await priceRuleService.setActive(rule.id, !rule.isActive);
      await load();
    } catch (err: unknown) {
      toast('error', getErrorMessage(err, 'Không đổi được trạng thái quy tắc.'));
    } finally {
      setTogglingId(null);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Thanh toán & giá"
        breadcrumb={[{ label: 'Tài chính & an toàn' }]}
        description="Không có cổng thanh toán, không tự đánh dấu thành công, không tính công nợ."
      />

      <Tabs value={tab} onValueChange={(v) => setParams(v === 'payments' ? {} : { tab: v }, { replace: true })}>
        <TabsList>
          <TabsTrigger value="payments">Thanh toán</TabsTrigger>
          <TabsTrigger value="refunds">Hoàn tiền</TabsTrigger>
          <TabsTrigger value="rules">Quy tắc giá</TabsTrigger>
        </TabsList>

        {/* forceMount keeps each section's filters and lets a refund refresh payments, as before. */}
        <TabsContent value="payments" forceMount className="mt-4 data-[state=inactive]:hidden">
          <PaymentsSection refreshKey={paymentsRefreshKey} />
        </TabsContent>
        <TabsContent value="refunds" forceMount className="mt-4 data-[state=inactive]:hidden">
          <RefundsSection onPaymentChanged={handlePaymentChanged} />
        </TabsContent>

        <TabsContent value="rules" forceMount className="mt-4 data-[state=inactive]:hidden">
          <div className="grid gap-6 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
            <section aria-labelledby="rules-list" className="rounded-xl border bg-card shadow-xs">
              <div className="border-b px-5 py-4">
                <h2 id="rules-list" className="text-sm font-semibold">Quy tắc giá đã lưu</h2>
                <p className="mt-0.5 text-xs text-muted-foreground">Hệ thống chưa tự tính giá; nội dung quy tắc được lưu nguyên văn chờ công thức được phê duyệt.</p>
              </div>
              {loading && rules === null ? (
                <div className="space-y-3 p-4">{Array.from({ length: 2 }).map((_, i) => <Skeleton key={i} className="h-16 w-full" />)}</div>
              ) : loadError ? (
                <div className="p-4"><ErrorState message={loadError} onRetry={() => void load()} /></div>
              ) : !rules || rules.length === 0 ? (
                <EmptyState icon={FileJson} title="Chưa có quy tắc giá" description={isAdmin ? 'Dùng biểu mẫu “Thêm quy tắc” để tạo quy tắc đầu tiên.' : 'Quản trị viên chưa thêm quy tắc nào.'} />
              ) : (
                <ul className="divide-y">
                  {rules.map((rule) => (
                    <li key={rule.id} className="space-y-2 px-5 py-4">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="text-sm font-medium">{rule.vehicleType || `${rule.seatCapacity} chỗ`}</p>
                        <Badge variant={rule.isActive ? 'success' : 'secondary'}>{rule.isActive ? 'Đang dùng' : 'Ngừng dùng'}</Badge>
                        {isAdmin && (
                          <Button size="sm" variant="outline" className="ml-auto h-8" isLoading={togglingId === rule.id} onClick={() => void toggleRule(rule)}>
                            {rule.isActive ? 'Ngừng dùng' : 'Dùng lại'}
                          </Button>
                        )}
                      </div>
                      <pre className="max-h-40 overflow-auto rounded-md bg-muted/50 p-3 font-mono text-xs">{JSON.stringify(rule.rulePayload, null, 2)}</pre>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section aria-labelledby="rules-form" className="h-fit rounded-xl border bg-card p-5 shadow-xs">
              <h2 id="rules-form" className="text-sm font-semibold">Thêm quy tắc</h2>
              {isAdmin ? (
                <form className="mt-4 space-y-4" noValidate onSubmit={(e) => { e.preventDefault(); void createRule(); }}>
                  {ruleError && <FormAlert tone="error">{ruleError}</FormAlert>}
                  <fieldset className="space-y-2">
                    <legend className="text-sm font-medium">Áp dụng theo</legend>
                    <div className="flex gap-4 text-sm">
                      <label className="flex items-center gap-2">
                        <input type="radio" name="rule-selector" className="accent-primary" checked={ruleForm.selector === 'type'} onChange={() => setRuleForm((f) => ({ ...f, selector: 'type' }))} />
                        Loại xe
                      </label>
                      <label className="flex items-center gap-2">
                        <input type="radio" name="rule-selector" className="accent-primary" checked={ruleForm.selector === 'seats'} onChange={() => setRuleForm((f) => ({ ...f, selector: 'seats' }))} />
                        Số chỗ
                      </label>
                    </div>
                  </fieldset>
                  {ruleForm.selector === 'type' ? (
                    <FormField id="rule-type" label="Loại xe áp dụng" required error={ruleTouched ? selectorError : undefined}>
                      {({ error: _e, ...c }) => <Input {...c} placeholder="Ví dụ: Coach" value={ruleForm.vehicleType} onChange={(e) => setRuleForm((f) => ({ ...f, vehicleType: e.target.value }))} />}
                    </FormField>
                  ) : (
                    <FormField id="rule-seats" label="Số chỗ áp dụng" required error={ruleTouched ? selectorError : undefined}>
                      {({ error: _e, ...c }) => <Input {...c} inputMode="numeric" placeholder="Ví dụ: 45" value={ruleForm.seats} onChange={(e) => setRuleForm((f) => ({ ...f, seats: e.target.value }))} />}
                    </FormField>
                  )}
                  <FormField id="rule-payload" label="Nội dung quy tắc (JSON)" required hint="Lưu nguyên văn, không được diễn giải thành giá." error={ruleTouched ? payloadError : undefined}>
                    {({ error: _e, ...c }) => <Textarea {...c} rows={5} className="font-mono text-xs" value={ruleForm.payload} onChange={(e) => setRuleForm((f) => ({ ...f, payload: e.target.value }))} />}
                  </FormField>
                  <label className="flex items-center gap-2 text-sm">
                    <input type="checkbox" className="accent-primary" checked={ruleForm.active} onChange={(e) => setRuleForm((f) => ({ ...f, active: e.target.checked }))} />
                    Dùng ngay sau khi lưu
                  </label>
                  <Button type="submit" className="w-full" isLoading={savingRule}>Lưu quy tắc</Button>
                </form>
              ) : (
                <p className="mt-2 text-sm text-muted-foreground">Nhân viên xem được quy tắc. Chỉ quản trị viên tạo và đổi trạng thái.</p>
              )}
            </section>
          </div>
        </TabsContent>
      </Tabs>
    </div>
  );
};
