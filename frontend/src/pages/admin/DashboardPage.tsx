import React from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Bus,
  Clock,
  CircleDollarSign,
  TrendingUp,
  AlertOctagon,
  Sparkles,
  CalendarDays,
  ArrowRight,
  CheckCircle2,
} from 'lucide-react';
import { StatCard } from '@/components/domain/stat-card';
import { BookingStatusBadge } from '@/components/domain/booking-status-badge';
import { VehicleStatusBadge } from '@/components/domain/vehicle-status-badge';
import { Button } from '@/components/ui/button';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
import { formatVND } from '@/lib/utils';
import { BackendHealthCheck } from '@/components/health/BackendHealthCheck';

export const DashboardPage: React.FC = () => {
  const navigate = useNavigate();

  const recentBookings = [
    {
      id: 'BK-202611-01',
      customer: 'Nguyễn Văn An',
      phone: '0912 *** 678',
      route: 'Thái Nguyên → Hà Nội',
      seats: '45 Chỗ',
      plate: '29B-999.45',
      driver: 'Trần Văn Bình',
      departure: '05/11 06:00',
      price: 7000000,
      status: 'CONFIRMED' as const,
    },
    {
      id: 'BK-202611-02',
      customer: 'Cty Du Lịch Á Châu',
      phone: '0988 *** 999',
      route: 'Hà Nội → Hạ Long (2N1Đ)',
      seats: '35 Chỗ',
      plate: 'Chưa phân',
      driver: 'Chưa phân',
      departure: '08/11 05:00',
      price: 12500000,
      status: 'PENDING' as const,
    },
    {
      id: 'BK-202611-03',
      customer: 'Trường THCS Lê Quý Đôn',
      phone: '0903 *** 123',
      route: 'Hà Nội → Ba Vì',
      seats: '29 Chỗ',
      plate: '29B-123.45',
      driver: 'Lê Văn Hùng',
      departure: '10/11 07:30',
      price: 4500000,
      status: 'QUOTED' as const,
    },
  ];

  const vehicles = [
    { plate: '29B-123.45', capacity: 29, status: 'AVAILABLE' as const, driver: 'Lê Văn Hùng', odo: 124500 },
    { plate: '29B-888.99', capacity: 35, status: 'AVAILABLE' as const, driver: 'Hoàng Minh', odo: 89200 },
    { plate: '29B-999.45', capacity: 45, status: 'IN_TRIP' as const, driver: 'Trần Văn Bình', odo: 145000 },
  ];

  return (
    <div className="space-y-6">
      {/* Top Welcome & AI Command Ribbon */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-4 rounded-xl bg-gradient-to-r from-primary/10 via-primary/5 to-background border">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-foreground flex items-center gap-2">
            <span>Bảng Điều Hành Đội Xe</span>
            <span className="text-xs px-2 py-0.5 rounded-full bg-primary/15 text-primary font-semibold">
              Quy mô 1–3 xe
            </span>
          </h1>
          <p className="text-xs text-muted-foreground mt-0.5">
            Hệ thống quản lý lịch trình, đối soát tài chính và trợ lý AI thông minh
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button
            size="sm"
            variant="ai"
            onClick={() => navigate('/admin/ai-assistant')}
            className="text-xs font-semibold gap-1.5 shadow-sm"
          >
            <Sparkles className="w-4 h-4" />
            <span>Hỏi đáp hoặc Nhập đơn AI</span>
          </Button>
          <Button size="sm" onClick={() => navigate('/admin/bookings')} className="text-xs">
            Xem 3 đơn mới
          </Button>
        </div>
      </div>

      {/* 8 Operational KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Tổng quy mô xe"
          value="3 Xe"
          subtitle="29 chỗ, 35 chỗ, 45 chỗ"
          icon={Bus}
          variant="primary"
        />
        <StatCard
          title="Xe đang sẵn sàng"
          value="2 Xe"
          change={{ value: 66.7, trend: 'up', label: 'tỷ lệ rảnh' }}
          icon={CheckCircle2}
          variant="success"
        />
        <StatCard
          title="Đơn chờ xác nhận"
          value="3 Đơn"
          subtitle="Cần báo giá và chốt lịch"
          icon={Clock}
          variant="warning"
        />
        <StatCard
          title="Doanh thu tháng này"
          value={formatVND(142500000)}
          change={{ value: 14.2, trend: 'up', label: 'so với tháng trước' }}
          icon={CircleDollarSign}
          variant="success"
        />
      </div>

      {/* Second Row KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Xe đang chạy tour"
          value="1 Xe"
          subtitle="29B-999.45 (Đi Thái Nguyên)"
          icon={Bus}
          variant="primary"
        />
        <StatCard
          title="Lợi nhuận ước tính"
          value={formatVND(48200000)}
          change={{ value: 8.5, trend: 'up', label: 'biên độ 33.8%' }}
          icon={TrendingUp}
          variant="success"
        />
        <StatCard
          title="Tổng công nợ khách"
          value={formatVND(16000000)}
          subtitle="2 hợp đồng chưa tất toán"
          icon={AlertOctagon}
          variant="danger"
        />
        <StatCard
          title="Tỷ lệ sử dụng xe"
          value="78%"
          subtitle="Dự kiến tuần tới: 85%"
          icon={CalendarDays}
          variant="default"
        />
      </div>

      {/* Backend Health */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <BackendHealthCheck />
      </div>

      {/* Fleet Status Snapshot & Recent Bookings */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Vehicles Quick Card */}
        <Card className="lg:col-span-1">
          <CardHeader className="p-4 pb-2 flex flex-row items-center justify-between">
            <CardTitle className="text-base font-bold flex items-center gap-2">
              <Bus className="w-4 h-4 text-primary" />
              <span>Hiện trạng 3 xe</span>
            </CardTitle>
            <Button variant="ghost" size="sm" onClick={() => navigate('/admin/vehicles')} className="text-xs h-7">
              Xem tất cả
            </Button>
          </CardHeader>
          <CardContent className="p-4 pt-2 space-y-3">
            {vehicles.map((v) => (
              <div key={v.plate} className="p-3 rounded-lg border bg-muted/30 flex items-center justify-between text-xs">
                <div>
                  <p className="font-mono font-bold text-foreground">{v.plate}</p>
                  <p className="text-muted-foreground">{v.capacity} chỗ • TX: {v.driver}</p>
                </div>
                <div className="text-right space-y-1">
                  <VehicleStatusBadge status={v.status} />
                  <p className="font-mono text-[10px] text-muted-foreground">{v.odo.toLocaleString()} km</p>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>

        {/* Recent Bookings Queue */}
        <Card className="lg:col-span-2">
          <CardHeader className="p-4 pb-2 flex flex-row items-center justify-between">
            <div>
              <CardTitle className="text-base font-bold">Hàng đợi đơn đặt xe mới nhất</CardTitle>
              <p className="text-xs text-muted-foreground">Theo dõi và chốt giá hợp đồng cho khách hàng</p>
            </div>
            <Button variant="outline" size="sm" onClick={() => navigate('/admin/bookings')} className="text-xs h-8">
              Mở hòm thư đơn
              <ArrowRight className="w-3.5 h-3.5 ml-1" />
            </Button>
          </CardHeader>
          <CardContent className="p-4 pt-2 overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead>
                <tr className="border-b text-muted-foreground uppercase text-[10px]">
                  <th className="py-2 font-medium">Mã đơn</th>
                  <th className="py-2 font-medium">Khách hàng</th>
                  <th className="py-2 font-medium">Tuyến đường</th>
                  <th className="py-2 font-medium">Khởi hành</th>
                  <th className="py-2 font-medium text-right">Giá chốt</th>
                  <th className="py-2 font-medium text-center">Trạng thái</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {recentBookings.map((b) => (
                  <tr key={b.id} className="hover:bg-muted/40 transition-colors">
                    <td className="py-3 font-mono font-semibold text-primary">{b.id}</td>
                    <td className="py-3">
                      <p className="font-medium text-foreground">{b.customer}</p>
                      <p className="text-[10px] text-muted-foreground">{b.phone}</p>
                    </td>
                    <td className="py-3 text-foreground">{b.route}</td>
                    <td className="py-3 text-muted-foreground">{b.departure}</td>
                    <td className="py-3 text-right font-mono font-bold text-foreground font-tabular">
                      {formatVND(b.price)}
                    </td>
                    <td className="py-3 text-center">
                      <BookingStatusBadge status={b.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      </div>
    </div>
  );
};
