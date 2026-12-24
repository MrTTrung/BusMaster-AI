import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Fuel, Plus, Receipt } from 'lucide-react';
import { PageHeader } from '@/components/layout/PageHeader';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Pagination } from '@/components/ui/pagination';
import { FormAlert } from '@/components/ui/form-field';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { useToast } from '@/components/ui/toast';
import { useAuth } from '@/context/AuthContext';
import { getErrorMessage } from '@/lib/api-client';
import { LoadState, Section, nativeSelect } from '@/components/domain/ride-parts';
import { formatVnd } from '@/services/mobility';
import { vehicleService } from '@/services/vehicles';
import type { Vehicle } from '@/types';
import {
  COST_CATEGORY_LABELS, vehicleCostService, type CostCategory, type CostInput, type CostSummary, type VehicleCost,
} from '@/services/vehicle-costs';

/* Vehicle running costs (ERP-1, Q-03): record fuel, tolls and other costs;
 * totals per vehicle add maintenance costs. ADMIN voids a wrong row. */

const PAGE = 20;
const iso = (d: Date) => new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh' }).format(d); // YYYY-MM-DD in VN time
const todayVn = () => iso(new Date());
const monthStartVn = () => `${todayVn().slice(0, 8)}01`;
const label = (k: keyof typeof COST_CATEGORY_LABELS) => COST_CATEGORY_LABELS[k];

export const VehicleCostsPage: React.FC = () => {
  const { user } = useAuth();
  const isAdmin = user?.role?.toUpperCase() === 'ADMIN';
  const { toast } = useToast();
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  useEffect(() => { vehicleService.getVehicles({ limit: 500 }).then((p) => setVehicles(p.items)).catch(() => setVehicles([])); }, []);

  const [filters, setFilters] = useState({ vehicleId: '', category: '' as CostCategory | '', dateFrom: monthStartVn(), dateTo: todayVn(), includeVoided: false });
  const [pageNo, setPageNo] = useState(0);
  const [list, setList] = useState<{ items: VehicleCost[] | null; total: number }>({ items: null, total: 0 });
  const [totals, setTotals] = useState<CostSummary[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const rangeBad = filters.dateFrom > filters.dateTo;

  const load = useCallback(async () => {
    if (rangeBad) return;
    setLoading(true); setError(null);
    try {
      const [page, sum] = await Promise.all([
        vehicleCostService.list({ ...filters, skip: pageNo * PAGE, limit: PAGE }),
        vehicleCostService.summary(filters.dateFrom, filters.dateTo, filters.vehicleId || undefined),
      ]);
      setList(page); setTotals(sum);
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không tải được chi phí xe.'));
    } finally { setLoading(false); }
  }, [filters, pageNo, rangeBad]);
  useEffect(() => { void load(); }, [load]);
  const setFilter = <K extends keyof typeof filters>(k: K, v: (typeof filters)[K]) => { setFilters((f) => ({ ...f, [k]: v })); setPageNo(0); };

  const grand = useMemo(() => (totals ?? []).reduce((acc, r) => ({
    fuel: acc.fuel + Number(r.fuel), toll: acc.toll + Number(r.toll), other: acc.other + Number(r.other),
    maintenance: acc.maintenance + Number(r.maintenance), total: acc.total + Number(r.total),
  }), { fuel: 0, toll: 0, other: 0, maintenance: 0, total: 0 }), [totals]);

  const [adding, setAdding] = useState(false);
  const [voiding, setVoiding] = useState<VehicleCost | null>(null);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const doVoid = async () => {
    if (!voiding) return;
    setBusy(true);
    try { await vehicleCostService.void(voiding.id, reason); toast('success', 'Đã huỷ dòng chi phí.'); setVoiding(null); await load(); } catch (err: unknown) {
      toast('error', getErrorMessage(err, 'Không huỷ được dòng chi phí.'));
    } finally { setBusy(false); }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Chi phí xe" breadcrumb={[{ label: 'Tài nguyên' }]}
        description="Ghi nhận nhiên liệu, cầu đường và chi phí khác của từng xe; tổng hợp cộng thêm chi phí bảo dưỡng. Số liệu ghi nhận, chưa phải sổ kế toán."
        actions={<Button size="sm" onClick={() => setAdding(true)}><Plus className="mr-1 h-4 w-4" aria-hidden />Ghi chi phí</Button>} />

      <div className="flex flex-col flex-wrap gap-2 sm:flex-row sm:items-end">
        <select aria-label="Xe" className={nativeSelect} value={filters.vehicleId} onChange={(e) => setFilter('vehicleId', e.target.value)}>
          <option value="">Mọi xe</option>
          {vehicles.map((v) => <option key={v.id} value={v.id}>{v.licensePlate}</option>)}
        </select>
        <select aria-label="Loại chi phí" className={nativeSelect} value={filters.category} onChange={(e) => setFilter('category', e.target.value as CostCategory | '')}>
          <option value="">Mọi loại</option>
          {(Object.keys(COST_CATEGORY_LABELS) as CostCategory[]).map((c) => <option key={c} value={c}>{label(c)}</option>)}
        </select>
        <Input type="date" aria-label="Từ ngày" className="sm:w-40" value={filters.dateFrom} onChange={(e) => setFilter('dateFrom', e.target.value)} />
        <Input type="date" aria-label="Đến ngày" className="sm:w-40" value={filters.dateTo} onChange={(e) => setFilter('dateTo', e.target.value)} />
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={filters.includeVoided} onChange={(e) => setFilter('includeVoided', e.target.checked)} /> Hiện dòng đã huỷ
        </label>
      </div>
      {rangeBad && <FormAlert tone="error">"Từ ngày" phải trước hoặc bằng "Đến ngày".</FormAlert>}

      <dl className="grid grid-cols-2 gap-3 md:grid-cols-5" aria-label="Tổng chi phí trong kỳ">
        {([['fuel', 'Nhiên liệu'], ['toll', 'Cầu đường'], ['other', 'Chi phí khác'], ['maintenance', 'Bảo dưỡng'], ['total', 'Tổng cộng']] as const).map(([k, name]) => (
          <div key={k} className={`rounded-xl border bg-card p-4 shadow-xs ${k === 'total' ? 'col-span-2 md:col-span-1' : ''}`}>
            <dt className="text-xs text-muted-foreground">{name}</dt>
            <dd className="mt-1 text-lg font-semibold tabular-nums">{totals === null ? '—' : formatVnd(String(grand[k]))}</dd>
          </div>
        ))}
      </dl>

      {totals && totals.length > 1 && (
        <Section id="cost-by-vehicle" title="Theo xe">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-xs text-muted-foreground">
                <tr><th className="px-5 py-2 font-medium">Xe</th><th className="px-3 py-2 text-right font-medium">Nhiên liệu</th><th className="px-3 py-2 text-right font-medium">Lít</th>
                  <th className="px-3 py-2 text-right font-medium">Cầu đường</th><th className="px-3 py-2 text-right font-medium">Khác</th><th className="px-3 py-2 text-right font-medium">Bảo dưỡng</th><th className="px-5 py-2 text-right font-medium">Tổng</th></tr>
              </thead>
              <tbody className="divide-y">
                {totals.map((r) => (
                  <tr key={r.vehicleId} className="tabular-nums">
                    <td className="px-5 py-2 font-medium">{r.vehiclePlate}</td><td className="px-3 py-2 text-right">{formatVnd(r.fuel)}</td>
                    <td className="px-3 py-2 text-right">{Number(r.fuelLiters).toLocaleString('vi-VN')}</td><td className="px-3 py-2 text-right">{formatVnd(r.toll)}</td>
                    <td className="px-3 py-2 text-right">{formatVnd(r.other)}</td><td className="px-3 py-2 text-right">{formatVnd(r.maintenance)}</td>
                    <td className="px-5 py-2 text-right font-semibold">{formatVnd(r.total)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Section>
      )}

      <Section id="cost-rows" title="Các khoản đã ghi">
        <LoadState items={list.items} loading={loading} error={error} onRetry={() => void load()} empty={{ icon: Receipt, title: 'Chưa có chi phí trong kỳ này' }}>
          {(items) => (
            <>
              <ul className="divide-y">
                {items.map((c) => (
                  <li key={c.id} className="flex flex-col gap-2 px-5 py-3 text-sm sm:flex-row sm:items-center sm:justify-between">
                    <div className="min-w-0 space-y-0.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-medium">{c.vehiclePlate}</span><Badge variant="secondary">{label(c.category)}</Badge>
                        {c.status === 'VOIDED' && <Badge variant="danger">Đã huỷ</Badge>}
                        <span className={`tabular-nums ${c.status === 'VOIDED' ? 'text-muted-foreground line-through' : 'font-semibold'}`}>{formatVnd(c.amount)}</span>
                      </div>
                      <p className="text-xs text-muted-foreground">
                        {new Date(`${c.incurredOn}T00:00:00`).toLocaleDateString('vi-VN')}
                        {c.liters && ` · ${Number(c.liters).toLocaleString('vi-VN')} lít`}{c.odometer && ` · ${Number(c.odometer).toLocaleString('vi-VN')} km`}
                        {c.note && ` · ${c.note}`} · {c.recordedByName}{c.voidReason && ` · lý do huỷ: ${c.voidReason}`}
                      </p>
                    </div>
                    {isAdmin && c.status === 'RECORDED' && <Button size="sm" variant="ghost" onClick={() => { setVoiding(c); setReason(''); }}>Huỷ dòng</Button>}
                  </li>
                ))}
              </ul>
              <Pagination className="border-t px-5 py-3" page={pageNo} pageSize={PAGE} total={list.total} onPageChange={setPageNo} disabled={loading} itemLabel="khoản" />
            </>
          )}
        </LoadState>
      </Section>

      <CostDialog open={adding} vehicles={vehicles} onClose={() => setAdding(false)} onSaved={() => { setAdding(false); void load(); }} />
      <Dialog open={voiding !== null} onOpenChange={(o) => { if (!o) setVoiding(null); }}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Huỷ dòng chi phí</DialogTitle>
            <DialogDescription>Dòng không bị xoá; nó được đánh dấu đã huỷ, ra khỏi các tổng và lý do được lưu vào nhật ký. Nếu nhập sai, hãy ghi lại dòng đúng.</DialogDescription>
          </DialogHeader>
          <Input aria-label="Lý do huỷ" placeholder="Lý do (≥ 5 ký tự)" value={reason} onChange={(e) => setReason(e.target.value)} />
          <DialogFooter>
            <Button variant="outline" onClick={() => setVoiding(null)}>Thôi</Button>
            <Button variant="destructive" isLoading={busy} disabled={reason.trim().length < 5} onClick={() => void doVoid()}>Huỷ dòng</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};

function CostDialog({ open, vehicles, onClose, onSaved }: { open: boolean; vehicles: Vehicle[]; onClose: () => void; onSaved: () => void }) {
  const { toast } = useToast();
  const empty = (): CostInput => ({ vehicleId: '', category: 'FUEL', amount: '', incurredOn: todayVn(), liters: '', odometer: '', note: '' });
  const [f, setF] = useState<CostInput>(empty);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { if (open) { setF(empty()); setError(null); } }, [open]);
  const set = (k: keyof CostInput) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF((x) => ({ ...x, [k]: e.target.value }));
  const amountOk = /^\d{1,10}(\.\d{1,2})?$/.test(f.amount.trim()) && Number(f.amount) > 0;
  const future = f.incurredOn > todayVn();
  const valid = f.vehicleId && amountOk && f.incurredOn && !future;

  const save = async () => {
    setSaving(true); setError(null);
    try { await vehicleCostService.create(f); toast('success', 'Đã ghi chi phí.'); onSaved(); } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không ghi được chi phí.'));
    } finally { setSaving(false); }
  };
  const field = (id: string, text: string, input: React.ReactNode, hint?: string) => (
    <div className="space-y-1"><label htmlFor={id} className="block text-xs font-medium">{text}</label>{input}{hint && <p className="text-xs text-rose-600">{hint}</p>}</div>
  );

  return (
    <Dialog open={open} onOpenChange={(o) => { if (!o) onClose(); }}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Ghi chi phí xe</DialogTitle>
          <DialogDescription>Số tiền theo chứng từ (VND). Chưa hỗ trợ đính kèm hoá đơn.</DialogDescription>
        </DialogHeader>
        {error && <FormAlert tone="error">{error}</FormAlert>}
        <div className="grid gap-3 sm:grid-cols-2">
          {field('cost-vehicle', 'Xe *', <select id="cost-vehicle" className={`${nativeSelect} w-full`} value={f.vehicleId} onChange={set('vehicleId')}>
            <option value="">Chọn xe</option>{vehicles.map((v) => <option key={v.id} value={v.id}>{v.licensePlate}</option>)}</select>)}
          {field('cost-category', 'Loại *', <select id="cost-category" className={`${nativeSelect} w-full`} value={f.category} onChange={set('category')}>
            {(Object.keys(COST_CATEGORY_LABELS) as CostCategory[]).map((c) => <option key={c} value={c}>{label(c)}</option>)}</select>)}
          {field('cost-amount', 'Số tiền (VND) *', <Input id="cost-amount" inputMode="decimal" value={f.amount} onChange={set('amount')} />,
            f.amount && !amountOk ? 'Số tiền phải lớn hơn 0, tối đa 2 chữ số thập phân.' : undefined)}
          {field('cost-date', 'Ngày phát sinh *', <Input id="cost-date" type="date" max={todayVn()} value={f.incurredOn} onChange={set('incurredOn')} />,
            future ? 'Không ghi chi phí cho ngày trong tương lai.' : undefined)}
          {f.category === 'FUEL' && field('cost-liters', 'Số lít', <Input id="cost-liters" inputMode="decimal" value={f.liters} onChange={set('liters')} />)}
          {field('cost-odometer', 'Số km trên đồng hồ', <Input id="cost-odometer" inputMode="decimal" value={f.odometer} onChange={set('odometer')} />)}
          <div className="sm:col-span-2">{field('cost-note', 'Ghi chú', <Input id="cost-note" maxLength={500} value={f.note} onChange={set('note')} />)}</div>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>Thôi</Button>
          <Button isLoading={saving} disabled={!valid} onClick={() => void save()}><Fuel className="mr-1 h-4 w-4" aria-hidden />Ghi chi phí</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
