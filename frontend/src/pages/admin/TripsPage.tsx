import React, { useState, useMemo } from 'react';
import {
  Navigation, CheckCircle2, XCircle, AlertTriangle, Clock,
  ArrowRight, Bus, UserCheck, Play, Flag, Siren
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { StatCard } from '@/components/domain/stat-card';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog';
import { Textarea } from '@/components/ui/textarea';
import { mockTrips, TRIP_STATUS_LABELS } from '@/lib/mock-data';
import type { Trip, TripStatusType } from '@/lib/mock-data';
import { formatVND, formatDateTime, cn } from '@/lib/utils';

type TabKey = 'ALL' | TripStatusType;
const TABS: { key: TabKey; label: string }[] = [
  { key: 'ALL', label: 'Tất cả' },
  { key: 'STARTED', label: 'Đang chạy' },
  { key: 'PLANNED', label: 'Đã lên lịch' },
  { key: 'COMPLETED', label: 'Hoàn thành' },
  { key: 'INCIDENT', label: 'Sự cố' },
];

const STATUS_STYLES: Record<TripStatusType, string> = {
  PLANNED: 'bg-blue-50 dark:bg-blue-950/40 border-blue-200 text-blue-700 dark:text-blue-300',
  STARTED: 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 text-emerald-700 dark:text-emerald-300',
  ARRIVED_PICKUP: 'bg-indigo-50 dark:bg-indigo-950/40 border-indigo-200 text-indigo-700 dark:text-indigo-300',
  COMPLETED: 'bg-muted border-border text-muted-foreground',
  INCIDENT: 'bg-rose-50 dark:bg-rose-950/40 border-rose-200 text-rose-700 dark:text-rose-300',
};

export const TripsPage: React.FC = () => {
  const [trips, setTrips] = useState<Trip[]>(mockTrips);
  const [activeTab, setActiveTab] = useState<TabKey>('ALL');
  const [incidentOpen, setIncidentOpen] = useState(false);
  const [selectedTrip, setSelectedTrip] = useState<Trip | null>(null);
  const [incidentDesc, setIncidentDesc] = useState('');
  const [alert, setAlert] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const kpi = useMemo(() => ({
    total: trips.length,
    running: trips.filter(t => t.status === 'STARTED' || t.status === 'ARRIVED_PICKUP').length,
    completed: trips.filter(t => t.status === 'COMPLETED').length,
    planned: trips.filter(t => t.status === 'PLANNED').length,
  }), [trips]);

  const filtered = useMemo(() => trips.filter(t =>
    activeTab === 'ALL' || t.status === activeTab
  ), [trips, activeTab]);

  const tabCount = (key: TabKey) => key === 'ALL' ? trips.length : trips.filter(t => t.status === key).length;

  const showAlert = (type: 'success' | 'error', msg: string) => {
    setAlert({ type, msg });
    setTimeout(() => setAlert(null), 3500);
  };

  const updateStatus = (id: string, status: TripStatusType) => {
    setTrips(ts => ts.map(t => {
      if (t.id !== id) return t;
      const now = new Date().toISOString();
      return {
        ...t, status,
        actualStart: status === 'STARTED' ? (t.actualStart || now) : t.actualStart,
        actualEnd: status === 'COMPLETED' ? now : t.actualEnd,
      };
    }));
    showAlert('success', `Đã cập nhật trạng thái: ${TRIP_STATUS_LABELS[status]}`);
  };

  const handleIncident = () => {
    if (!selectedTrip || !incidentDesc.trim()) {
      showAlert('error', 'Vui lòng mô tả sự cố');
      return;
    }
    setTrips(ts => ts.map(t => t.id === selectedTrip.id ? { ...t, status: 'INCIDENT' as TripStatusType } : t));
    setIncidentOpen(false);
    showAlert('error', `⚠️ Đã ghi nhận sự cố cho chuyến ${selectedTrip.bookingCode}`);
  };

  return (
    <div className="space-y-6">
      {alert && (
        <div className={cn('flex items-center gap-2 px-4 py-3 rounded-lg border text-sm font-medium',
          alert.type === 'success'
            ? 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 text-emerald-800 dark:text-emerald-300'
            : 'bg-rose-50 dark:bg-rose-950/40 border-rose-200 text-rose-800 dark:text-rose-300')}>
          {alert.type === 'success' ? <CheckCircle2 className="w-4 h-4" /> : <XCircle className="w-4 h-4" />}
          {alert.msg}
        </div>
      )}

      <div>
        <h1 className="text-xl font-bold tracking-tight flex items-center gap-2">
          <Navigation className="w-5 h-5 text-primary" /> Chuyến đang chạy
        </h1>
        <p className="text-xs text-muted-foreground mt-0.5">Giám sát thực tế, cập nhật trạng thái và báo cáo sự cố</p>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard title="Tổng chuyến" value={kpi.total} icon={Navigation} variant="default" />
        <StatCard title="Đang chạy" value={kpi.running} icon={Play} variant="primary" />
        <StatCard title="Đã hoàn thành" value={kpi.completed} icon={CheckCircle2} variant="success" />
        <StatCard title="Đã lên lịch" value={kpi.planned} icon={Clock} variant="default" />
      </div>

      {/* Tabs */}
      <div className="flex gap-1 overflow-x-auto pb-1">
        {TABS.map(t => (
          <button key={t.key} onClick={() => setActiveTab(t.key)}
            className={cn('flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium whitespace-nowrap transition-colors',
              activeTab === t.key ? 'bg-primary text-primary-foreground' : 'bg-muted text-muted-foreground hover:bg-muted/80')}>
            {t.label}
            <span className={cn('px-1.5 py-0.5 rounded-full text-[10px] font-bold',
              activeTab === t.key ? 'bg-white/20' : 'bg-background')}>
              {tabCount(t.key)}
            </span>
          </button>
        ))}
      </div>

      {/* Trips */}
      {filtered.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-16 text-center">
          <Navigation className="w-12 h-12 text-muted-foreground/40 mb-3" />
          <p className="font-medium text-muted-foreground">Không có chuyến nào</p>
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map(t => (
            <Card key={t.id} className={cn('transition-all', t.status === 'INCIDENT' && 'border-rose-300 dark:border-rose-700')}>
              <CardContent className="p-4">
                <div className="flex flex-col sm:flex-row gap-3">
                  {/* Status badge */}
                  <div className="flex items-start justify-between sm:block sm:w-32 shrink-0">
                    <span className={cn('inline-flex items-center px-2 py-1 rounded-full text-xs font-medium border',
                      STATUS_STYLES[t.status])}>
                      {t.status === 'STARTED' && <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse mr-1.5" />}
                      {TRIP_STATUS_LABELS[t.status]}
                    </span>
                    <span className="font-mono text-xs text-muted-foreground sm:mt-1">{t.bookingCode}</span>
                  </div>

                  {/* Trip info */}
                  <div className="flex-1 space-y-2">
                    <div className="flex flex-wrap items-center gap-3">
                      <span className="flex items-center gap-1 text-sm font-semibold">
                        <Bus className="w-3.5 h-3.5 text-primary" /> {t.vehiclePlate}
                      </span>
                      <span className="flex items-center gap-1 text-sm text-muted-foreground">
                        <UserCheck className="w-3.5 h-3.5" /> {t.driverName}
                      </span>
                    </div>
                    <p className="text-sm flex items-center gap-1 font-medium">
                      {t.route.split('→')[0]?.trim()}
                      <ArrowRight className="w-3.5 h-3.5 text-muted-foreground" />
                      {t.route.split('→')[1]?.trim()}
                    </p>
                    <div className="flex flex-wrap gap-4 text-xs text-muted-foreground">
                      <span>KH: {formatDateTime(t.plannedStart)}</span>
                      {t.actualStart && <span className="text-emerald-600">TT: {formatDateTime(t.actualStart)}</span>}
                      <span>{t.distanceKm} km</span>
                      <span>{t.passengerCount} khách</span>
                    </div>
                  </div>

                  {/* Price and Actions */}
                  <div className="flex flex-row sm:flex-col items-center sm:items-end gap-2 sm:gap-2 justify-between sm:justify-start sm:w-40">
                    <span className="font-mono font-bold text-sm text-foreground">{formatVND(t.confirmedPrice)}</span>
                    <div className="flex gap-1 flex-wrap justify-end">
                      {t.status === 'PLANNED' && (
                        <Button size="sm" className="h-7 text-xs gap-1" onClick={() => updateStatus(t.id, 'STARTED')}>
                          <Play className="w-3 h-3" /> Bắt đầu
                        </Button>
                      )}
                      {t.status === 'STARTED' && (
                        <Button size="sm" className="h-7 text-xs gap-1 bg-emerald-600 hover:bg-emerald-700 text-white" onClick={() => updateStatus(t.id, 'COMPLETED')}>
                          <Flag className="w-3 h-3" /> Hoàn thành
                        </Button>
                      )}
                      {(t.status === 'STARTED' || t.status === 'PLANNED') && (
                        <Button size="sm" variant="destructive" className="h-7 text-xs gap-1"
                          onClick={() => { setSelectedTrip(t); setIncidentDesc(''); setIncidentOpen(true); }}>
                          <Siren className="w-3 h-3" /> Sự cố
                        </Button>
                      )}
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Incident Dialog */}
      <Dialog open={incidentOpen} onOpenChange={setIncidentOpen}>
        <DialogContent className="max-w-sm">
          <DialogHeader>
            <DialogTitle className="text-rose-600 flex items-center gap-2">
              <AlertTriangle className="w-5 h-5" /> Báo cáo sự cố
            </DialogTitle>
          </DialogHeader>
          <div className="space-y-3 py-2">
            <p className="text-sm text-muted-foreground">Chuyến: <strong>{selectedTrip?.bookingCode}</strong> — {selectedTrip?.route}</p>
            <div>
              <label className="block text-xs font-medium mb-1">Mô tả sự cố *</label>
              <Textarea value={incidentDesc} onChange={e => setIncidentDesc(e.target.value)} placeholder="Mô tả chi tiết sự cố đã xảy ra..." rows={4} />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setIncidentOpen(false)}>Hủy</Button>
            <Button variant="destructive" onClick={handleIncident}>Báo cáo sự cố</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};
