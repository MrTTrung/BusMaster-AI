import React, { useEffect, useMemo, useState } from 'react';
import { ArrowDown, Plus, Route as RouteIcon, Trash2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { FormAlert, FormField } from '@/components/ui/form-field';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { useToast } from '@/components/ui/toast';
import { getErrorMessage } from '@/lib/api-client';
import { LoadState, Section, nativeSelect, useList } from '@/components/domain/ride-parts';
import {
  CODE_PATTERN, formatVnd, mobilityService, validateRouteStops,
  type Fare, type RideRoute, type RouteStopInput, type Stop,
} from '@/services/mobility';

/* Routes (SM-B2) and per-pair fares (SM-B3). Fares are typed in by ADMIN for
 * each pair of stops; nothing is computed (decision SM-Q1). */

type Row = { stopId: string; minutes: string };

export const RoutesTab: React.FC<{ isAdmin: boolean }> = ({ isAdmin }) => {
  const { toast } = useToast();
  const list = useList(async () => (await mobilityService.listRoutes()).items, 'Không tải được tuyến.');
  const { reload } = list;
  const [approved, setApproved] = useState<Stop[]>([]);
  useEffect(() => { void reload(); }, [reload]);
  useEffect(() => {
    mobilityService.listStops({ status: 'APPROVED' }).then((p) => setApproved(p.items)).catch(() => setApproved([]));
  }, []);

  const [code, setCode] = useState('');
  const [name, setName] = useState('');
  const [rows, setRows] = useState<Row[]>([{ stopId: '', minutes: '0' }, { stopId: '', minutes: '' }]);
  const [touched, setTouched] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [fareRoute, setFareRoute] = useState<RideRoute | null>(null);

  const stops: RouteStopInput[] = rows.map((r) => ({ stopId: r.stopId, minutesFromStart: r.minutes === '' ? NaN : Number(r.minutes) }));
  const stopsError = rows.some((r) => !r.stopId) ? 'Chọn điểm dừng cho mọi dòng.' : validateRouteStops(stops);
  const codeError = CODE_PATTERN.test(code.trim()) ? undefined : 'Mã gồm chữ, số, "-" hoặc "_".';
  const nameError = name.trim() ? undefined : 'Nhập tên tuyến.';

  const create = async () => {
    setTouched(true);
    if (stopsError || codeError || nameError) return;
    setSaving(true); setFormError(null);
    try {
      await mobilityService.createRoute({ code, name, stops });
      toast('success', 'Đã tạo tuyến.');
      setCode(''); setName(''); setRows([{ stopId: '', minutes: '0' }, { stopId: '', minutes: '' }]); setTouched(false);
      await reload();
    } catch (err: unknown) {
      setFormError(getErrorMessage(err, 'Không tạo được tuyến.'));
    } finally { setSaving(false); }
  };

  const setRow = (i: number, patch: Partial<Row>) => setRows((rs) => rs.map((r, j) => (j === i ? { ...r, ...patch } : r)));

  return (
    <div className="grid gap-6 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
      <Section id="route-list" title="Tuyến">
        <LoadState {...list} onRetry={() => void reload()}
          empty={{ icon: RouteIcon, title: 'Chưa có tuyến', description: 'Tạo tuyến từ các điểm dừng đã duyệt.' }}>
          {(routes) => (
            <ul className="divide-y">
              {routes.map((r) => (
                <li key={r.id} className="px-5 py-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="font-medium">{r.name}</p>
                    <span className="font-mono text-xs text-muted-foreground">{r.code}</span>
                    <Badge variant={r.isActive ? 'success' : 'secondary'}>{r.isActive ? 'Đang dùng' : 'Ngừng'}</Badge>
                    <Button size="sm" variant="outline" className="ml-auto h-8" onClick={() => setFareRoute(r)}>
                      {isAdmin ? 'Giá theo chặng' : 'Xem giá'}
                    </Button>
                  </div>
                  <ol className="mt-3 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground">
                    {r.stops.map((s, i) => (
                      <li key={s.stopId} className="flex items-center gap-2">
                        {i > 0 && <span aria-hidden>→</span>}
                        <span><span className="text-foreground">{s.stopName}</span> +{s.minutesFromStart}′</span>
                      </li>
                    ))}
                  </ol>
                </li>
              ))}
            </ul>
          )}
        </LoadState>
      </Section>

      <section aria-labelledby="route-form" className="h-fit rounded-xl border bg-card p-5 shadow-xs">
        <h2 id="route-form" className="text-sm font-semibold">Tạo tuyến</h2>
        <p className="mt-1 text-xs text-muted-foreground">Điểm đầu có thời gian 0 phút; thời gian các điểm sau tăng dần. Chỉ điểm đã duyệt.</p>
        <form className="mt-4 space-y-4" noValidate onSubmit={(e) => { e.preventDefault(); void create(); }}>
          {formError && <FormAlert tone="error">{formError}</FormAlert>}
          <div className="grid grid-cols-2 gap-3">
            <FormField id="route-code" label="Mã tuyến" required error={touched ? codeError : undefined}>
              {({ error: _e, ...c }) => <Input {...c} value={code} onChange={(e) => setCode(e.target.value)} />}
            </FormField>
            <FormField id="route-name" label="Tên tuyến" required error={touched ? nameError : undefined}>
              {({ error: _e, ...c }) => <Input {...c} value={name} onChange={(e) => setName(e.target.value)} />}
            </FormField>
          </div>
          <fieldset className="space-y-2">
            <legend className="text-xs font-medium">Điểm dừng theo thứ tự</legend>
            {approved.length === 0 && <p className="text-xs text-muted-foreground">Chưa có điểm dừng đã duyệt.</p>}
            {rows.map((r, i) => (
              <div key={i} className="flex items-center gap-2">
                <span className="w-5 text-right text-xs tabular-nums text-muted-foreground">{i + 1}</span>
                <select aria-label={`Điểm dừng thứ ${i + 1}`} className={`${nativeSelect} min-w-0 flex-1`} value={r.stopId} onChange={(e) => setRow(i, { stopId: e.target.value })}>
                  <option value="">Chọn điểm</option>
                  {approved.map((s) => <option key={s.id} value={s.id}>{s.name} ({s.code})</option>)}
                </select>
                <Input aria-label={`Phút từ điểm đầu, điểm ${i + 1}`} className="w-20" inputMode="numeric" value={r.minutes}
                  disabled={i === 0} onChange={(e) => setRow(i, { minutes: e.target.value.replace(/\D/g, '') })} />
                <Button type="button" size="icon" variant="ghost" className="h-8 w-8" disabled={rows.length <= 2}
                  aria-label={`Bỏ điểm ${i + 1}`} onClick={() => setRows((rs) => rs.filter((_, j) => j !== i))}>
                  <Trash2 className="h-4 w-4" />
                </Button>
              </div>
            ))}
            <Button type="button" size="sm" variant="outline" onClick={() => setRows((rs) => [...rs, { stopId: '', minutes: '' }])}>
              <Plus className="mr-1 h-4 w-4" />Thêm điểm
            </Button>
            {touched && stopsError && <p className="text-xs text-rose-600" role="alert">{stopsError}</p>}
          </fieldset>
          <Button type="submit" className="w-full" isLoading={saving}>Tạo tuyến</Button>
        </form>
      </section>

      <FareDialog route={fareRoute} isAdmin={isAdmin} onClose={() => setFareRoute(null)} />
    </div>
  );
};

const FareDialog: React.FC<{ route: RideRoute | null; isAdmin: boolean; onClose: () => void }> = ({ route, isAdmin, onClose }) => {
  const { toast } = useToast();
  const pairs = useMemo(() => {
    if (!route) return [];
    const out: Array<{ from: RideRoute['stops'][number]; to: RideRoute['stops'][number] }> = [];
    route.stops.forEach((from, i) => route.stops.slice(i + 1).forEach((to) => out.push({ from, to })));
    return out;
  }, [route]);
  const [amounts, setAmounts] = useState<Record<string, string>>({});
  const [known, setKnown] = useState<Fare[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const key = (a: string, b: string) => `${a}>${b}`;

  useEffect(() => {
    if (!route) return;
    setLoading(true); setError(null); setAmounts({});
    mobilityService.listFares(route.id)
      .then((fares) => {
        setKnown(fares);
        setAmounts(Object.fromEntries(fares.filter((f) => f.isActive).map((f) => [key(f.fromStopId, f.toStopId), String(Math.round(Number(f.amountPerSeat)))])));
      })
      .catch((err: unknown) => setError(getErrorMessage(err, 'Không tải được bảng giá.')))
      .finally(() => setLoading(false));
  }, [route]);

  const save = async () => {
    if (!route) return;
    const fares: Fare[] = [];
    for (const { from, to } of pairs) {
      const k = key(from.stopId, to.stopId);
      const v = (amounts[k] ?? '').trim();
      const existed = known.some((f) => f.fromStopId === from.stopId && f.toStopId === to.stopId);
      if (v) fares.push({ fromStopId: from.stopId, toStopId: to.stopId, amountPerSeat: v, isActive: true });
      else if (existed) fares.push({ fromStopId: from.stopId, toStopId: to.stopId, amountPerSeat: known.find((f) => f.fromStopId === from.stopId && f.toStopId === to.stopId)!.amountPerSeat, isActive: false });
    }
    if (fares.some((f) => f.isActive && !(Number(f.amountPerSeat) > 0))) { setError('Giá phải lớn hơn 0.'); return; }
    setSaving(true); setError(null);
    try {
      await mobilityService.replaceFares(route.id, fares);
      toast('success', 'Đã lưu bảng giá.');
      onClose();
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không lưu được bảng giá.'));
    } finally { setSaving(false); }
  };

  return (
    <Dialog open={route !== null} onOpenChange={(open) => { if (!open) onClose(); }}>
      <DialogContent className="max-h-[85vh] overflow-y-auto sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Giá theo chặng · {route?.name}</DialogTitle>
          <DialogDescription>Giá mỗi ghế cho từng cặp điểm đón → điểm xuống. Chặng để trống thì chưa bán được.</DialogDescription>
        </DialogHeader>
        {error && <FormAlert tone="error">{error}</FormAlert>}
        {loading ? <p className="text-sm text-muted-foreground" role="status">Đang tải bảng giá…</p> : (
          <ul className="divide-y rounded-lg border">
            {pairs.map(({ from, to }) => {
              const k = key(from.stopId, to.stopId);
              return (
                <li key={k} className="flex items-center gap-3 px-3 py-2 text-sm">
                  <div className="min-w-0 flex-1">
                    <p className="truncate">{from.stopName}</p>
                    <p className="flex items-center gap-1 truncate text-muted-foreground"><ArrowDown className="h-3 w-3" aria-hidden />{to.stopName}</p>
                  </div>
                  {isAdmin ? (
                    <Input aria-label={`Giá ${from.stopName} đến ${to.stopName}`} className="w-32 text-right tabular-nums" inputMode="numeric"
                      placeholder="Chưa đặt" value={amounts[k] ?? ''} onChange={(e) => setAmounts((a) => ({ ...a, [k]: e.target.value.replace(/\D/g, '') }))} />
                  ) : (
                    <span className="tabular-nums">{amounts[k] ? formatVnd(amounts[k]) : 'Chưa đặt'}</span>
                  )}
                </li>
              );
            })}
          </ul>
        )}
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>{isAdmin ? 'Huỷ' : 'Đóng'}</Button>
          {isAdmin && <Button onClick={() => void save()} isLoading={saving} disabled={loading}>Lưu bảng giá</Button>}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
