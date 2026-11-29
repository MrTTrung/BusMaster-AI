import React, { useState } from 'react';
import { MapPin, Navigation, Phone, CheckCircle2, AlertOctagon } from 'lucide-react';
import { Card, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';

export const DriverTripsPage: React.FC = () => {
  const [tripStep, setTripStep] = useState<number>(1);
  const [gpsActive, setGpsActive] = useState<boolean>(true);

  const steps = [
    { label: 'Bắt đầu di chuyển đón khách', next: 'Xác nhận: Đã xuất phát từ bãi xe' },
    { label: 'Đã đến điểm đón (Thái Nguyên)', next: 'Xác nhận: Đã đón đủ khách và khởi hành' },
    { label: 'Đang trên đường đến Hà Nội', next: 'Xác nhận: Đã trả khách & Hoàn thành chuyến' },
    { label: 'Chuyến đi đã hoàn tất', next: 'Đã hoàn thành xuất sắc' },
  ];

  return (
    <div className="space-y-4">
      {/* Active Trip Header */}
      <div className="p-3 rounded-xl bg-primary text-primary-foreground space-y-1">
        <div className="flex items-center justify-between text-xs">
          <span className="font-semibold uppercase tracking-wider opacity-90">Chuyến hiện tại</span>
          <span className="font-mono bg-white/20 px-2 py-0.5 rounded">#TRIP-202611-01</span>
        </div>
        <h2 className="text-base font-bold">Thái Nguyên → Hà Nội</h2>
        <p className="text-xs opacity-90">Xe 45 chỗ: 29B-999.45 • 42 khách</p>
      </div>

      {/* GPS Sharing Toggle */}
      <div className="p-3 rounded-lg border bg-card flex items-center justify-between text-xs">
        <div className="flex items-center gap-2">
          <Navigation className={`w-4 h-4 ${gpsActive ? 'text-emerald-600 animate-pulse' : 'text-muted-foreground'}`} />
          <div>
            <p className="font-bold text-foreground">Chia sẻ vị trí xe (GPS)</p>
            <p className="text-[10px] text-muted-foreground">Chủ xe đang theo dõi lộ trình thời gian thực</p>
          </div>
        </div>
        <Button
          size="sm"
          variant={gpsActive ? 'default' : 'outline'}
          onClick={() => setGpsActive(!gpsActive)}
          className="text-xs h-7 px-2"
        >
          {gpsActive ? 'Đang bật' : 'Đã tắt'}
        </Button>
      </div>

      {/* Customer Contact Card */}
      <Card>
        <CardContent className="p-4 space-y-3">
          <div className="flex items-center justify-between">
            <div>
              <span className="text-[10px] text-muted-foreground uppercase font-semibold">Trưởng đoàn khách</span>
              <p className="font-bold text-sm text-foreground">Nguyễn Văn An</p>
              <p className="text-xs font-mono text-muted-foreground">0912 345 678</p>
            </div>
            <a
              href="tel:0912345678"
              className="h-10 px-4 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs flex items-center gap-2 shadow-xs"
            >
              <Phone className="w-4 h-4" />
              <span>Gọi ngay</span>
            </a>
          </div>

          <div className="p-2.5 rounded bg-muted/60 text-xs space-y-1">
            <div className="flex items-start gap-1.5">
              <MapPin className="w-3.5 h-3.5 text-primary mt-0.5 shrink-0" />
              <p><strong className="text-foreground">Điểm đón:</strong> Cổng chính ĐH Sư Phạm Thái Nguyên (06:00)</p>
            </div>
            <div className="flex items-start gap-1.5">
              <MapPin className="w-3.5 h-3.5 text-rose-500 mt-0.5 shrink-0" />
              <p><strong className="text-foreground">Điểm trả:</strong> Khách sạn Daewoo, Ba Đình, Hà Nội</p>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Big Touch Action Progression Button */}
      <div className="pt-2">
        {tripStep < 4 ? (
          <Button
            size="lg"
            className="w-full h-14 text-sm font-bold bg-primary hover:bg-primary/90 text-primary-foreground shadow-lg flex items-center justify-center gap-2"
            onClick={() => setTripStep((prev) => Math.min(prev + 1, 4))}
          >
            <CheckCircle2 className="w-5 h-5" />
            <span>{steps[tripStep - 1].next}</span>
          </Button>
        ) : (
          <div className="p-4 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 text-center text-xs space-y-1">
            <CheckCircle2 className="w-6 h-6 text-emerald-600 mx-auto" />
            <p className="font-bold text-emerald-800 dark:text-emerald-300">Chuyến đi đã hoàn tất thành công!</p>
            <p className="text-muted-foreground">Dữ liệu km và thời gian đã được lưu vào sổ nhật ký điều hành.</p>
          </div>
        )}
      </div>

      {/* Emergency Incident Report Trigger */}
      <div className="pt-2">
        <Button
          variant="outline"
          className="w-full text-xs text-rose-600 hover:text-rose-700 hover:bg-rose-50 dark:hover:bg-rose-950/30 border-rose-200"
          onClick={() => alert('Mở form báo cáo sự cố khẩn cấp (Hỏng xe, va chạm, tắc đường nặng).')}
        >
          <AlertOctagon className="w-4 h-4 mr-1.5" />
          <span>Báo cáo sự cố trên đường</span>
        </Button>
      </div>
    </div>
  );
};
