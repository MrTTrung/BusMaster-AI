import React, { useCallback, useEffect, useState } from 'react';
import { AlertOctagon, Loader2, MapPin } from 'lucide-react';
import { Card, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog';
import { Textarea } from '@/components/ui/textarea';
import { Select } from '@/components/ui/select';
import { tripService, type TripStop } from '@/services/trips';
import type { Trip } from '@/types';

export const DriverTripsPage: React.FC = () => {
  const [trips, setTrips] = useState<Trip[]>([]);
  const [stops, setStops] = useState<TripStop[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [incidentOpen, setIncidentOpen] = useState(false);
  const [incidentCategory, setIncidentCategory] = useState<'BREAKDOWN' | 'COLLISION' | 'SEVERE_TRAFFIC' | 'CUSTOMER_LATE' | 'OTHER'>('BREAKDOWN');
  const [incidentType, setIncidentType] = useState<'VEHICLE' | 'DRIVER' | 'PASSENGER' | 'ROUTE' | 'OTHER'>('VEHICLE');
  const [incidentDesc, setIncidentDesc] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [alert, setAlert] = useState<string | null>(null);

  const loadTrips = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await tripService.getTrips({ limit: 50 });
      setTrips(response.items);
      setSelectedId((current) => current ?? response.items[0]?.id ?? null);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Không tải được chuyến đi');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadTrips();
  }, [loadTrips]);

  useEffect(() => {
    if (!selectedId) {
      setStops([]);
      return;
    }
    let cancelled = false;
    tripService.getTripStops(selectedId).then((items) => {
      if (!cancelled) setStops(items);
    }).catch(() => {
      if (!cancelled) setStops([]);
    });
    return () => {
      cancelled = true;
    };
  }, [selectedId]);

  const selected = trips.find((trip) => trip.id === selectedId) ?? null;

  const handleReportIncident = async () => {
    if (!selected || !incidentDesc.trim()) {
      setAlert('Chọn chuyến và nhập mô tả.');
      return;
    }
    setIsSubmitting(true);
    try {
      await tripService.reportIncident(selected.id, {
        incidentType,
        category: incidentCategory,
        description: incidentDesc,
      });
      setIncidentOpen(false);
      setIncidentDesc('');
      setAlert('Đã gửi báo cáo sự cố. Trạng thái chuyến không tự đổi.');
    } catch (err: unknown) {
      setAlert(err instanceof Error ? err.message : 'Không gửi được sự cố');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="p-4 rounded-xl bg-primary text-primary-foreground space-y-1">
        <p className="text-xs uppercase tracking-wider">Chuyến được phép xem</p>
        <p className="text-xs opacity-90">Chỉ hiển thị các chuyến được phân công cho hồ sơ tài xế của tài khoản đang đăng nhập (máy chủ lọc). Đổi trạng thái chuyến thuộc ADMIN/STAFF.</p>
      </div>
      {alert && <div className="p-3 rounded-lg border text-xs">{alert}</div>}
      {error && <div className="p-3 rounded-lg border border-rose-200 text-xs text-rose-700">{error}</div>}
      {isLoading ? (
        <div className="flex justify-center py-10"><Loader2 className="w-6 h-6 animate-spin" /></div>
      ) : trips.length === 0 ? (
        <Card><CardContent className="p-6 text-sm text-muted-foreground">Không có chuyến.</CardContent></Card>
      ) : (
        trips.map((trip) => (
          <button key={trip.id} type="button" onClick={() => setSelectedId(trip.id)} className="w-full text-left">
            <Card className={trip.id === selectedId ? 'border-primary' : ''}>
              <CardContent className="p-3 space-y-1">
                <p className="text-xs font-semibold">{trip.status} · {trip.vehiclePlate || 'Chưa có biển số'}</p>
                <p className="text-[11px] text-muted-foreground">Tài xế: {trip.driverName || '—'}</p>
                <p className="font-mono text-[10px] break-all">Booking {trip.bookingId}</p>
              </CardContent>
            </Card>
          </button>
        ))
      )}

      {selected && (
        <Card>
          <CardContent className="p-3 space-y-2">
            <p className="text-xs font-semibold flex items-center gap-1"><MapPin className="w-3.5 h-3.5" /> Điểm dừng</p>
            {stops.length === 0 ? (
              <p className="text-xs text-muted-foreground">Chưa có điểm dừng.</p>
            ) : (
              stops.map((stop) => (
                <p key={stop.id} className="text-xs">{stop.stopOrder}. {stop.stopType} — {stop.address}</p>
              ))
            )}
            <Button size="sm" variant="destructive" className="w-full" onClick={() => setIncidentOpen(true)}>
              <AlertOctagon className="w-3.5 h-3.5 mr-1" /> Báo sự cố
            </Button>
          </CardContent>
        </Card>
      )}

      <Dialog open={incidentOpen} onOpenChange={setIncidentOpen}>
        <DialogContent>
          <DialogHeader><DialogTitle>Báo sự cố</DialogTitle></DialogHeader>
          <div className="space-y-2">
            <Select value={incidentType} onChange={(e) => setIncidentType(e.target.value as typeof incidentType)}>
              <option value="VEHICLE">VEHICLE</option>
              <option value="DRIVER">DRIVER</option>
              <option value="PASSENGER">PASSENGER</option>
              <option value="ROUTE">ROUTE</option>
              <option value="OTHER">OTHER</option>
            </Select>
            <Select value={incidentCategory} onChange={(e) => setIncidentCategory(e.target.value as typeof incidentCategory)}>
              <option value="BREAKDOWN">BREAKDOWN</option>
              <option value="COLLISION">COLLISION</option>
              <option value="SEVERE_TRAFFIC">SEVERE_TRAFFIC</option>
              <option value="CUSTOMER_LATE">CUSTOMER_LATE</option>
              <option value="OTHER">OTHER</option>
            </Select>
            <Textarea value={incidentDesc} onChange={(e) => setIncidentDesc(e.target.value)} rows={4} placeholder="Mô tả" />
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setIncidentOpen(false)}>Đóng</Button>
            <Button variant="destructive" onClick={() => void handleReportIncident()} isLoading={isSubmitting}>Gửi</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
