import React, { useState } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Search, Bus, Phone } from 'lucide-react';
import { BookingStatusBadge } from '@/components/domain/booking-status-badge';
import { formatVND } from '@/lib/utils';

export const BookingLookupPage: React.FC = () => {
  const [phone, setPhone] = useState('');
  const [code, setCode] = useState('');
  const [hasSearched, setHasSearched] = useState(false);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setHasSearched(true);
  };

  return (
    <div className="max-w-2xl mx-auto py-12 px-4 space-y-8">
      <div className="text-center space-y-2">
        <h1 className="text-2xl sm:text-3xl font-extrabold text-foreground">Tra Cứu Thông Tin Chuyến Đi</h1>
        <p className="text-sm text-muted-foreground">
          Nhập số điện thoại đặt xe và mã đơn để kiểm tra tiến độ xếp xe và thông tin tài xế.
        </p>
      </div>

      <Card>
        <CardContent className="pt-6">
          <form onSubmit={handleSearch} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="space-y-1">
                <label className="text-xs font-medium text-foreground">Số điện thoại *</label>
                <Input
                  required
                  placeholder="0912 345 678"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-foreground">Mã đơn đặt xe (Nếu có)</label>
                <Input
                  placeholder="BK-202611-01"
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                />
              </div>
            </div>

            <Button type="submit" className="w-full">
              <Search className="w-4 h-4 mr-2" />
              Tra cứu đơn
            </Button>
          </form>
        </CardContent>
      </Card>

      {hasSearched && (
        <Card className="border-primary/30 shadow-md">
          <CardHeader className="pb-3 border-b flex flex-row items-center justify-between">
            <div>
              <span className="text-xs font-mono text-muted-foreground">Mã đơn: #BK-202611-01</span>
              <CardTitle className="text-lg">Thái Nguyên → Hà Nội (Khứ hồi)</CardTitle>
            </div>
            <BookingStatusBadge status="CONFIRMED" />
          </CardHeader>
          <CardContent className="p-6 space-y-4 text-sm">
            <div className="grid grid-cols-2 gap-4">
              <div>
                <span className="text-xs text-muted-foreground">Khởi hành:</span>
                <p className="font-semibold text-foreground">05/11/2026 06:00</p>
              </div>
              <div>
                <span className="text-xs text-muted-foreground">Dự kiến về:</span>
                <p className="font-semibold text-foreground">05/11/2026 18:00</p>
              </div>
            </div>

            <div className="p-3 rounded-lg bg-muted/60 border space-y-1.5">
              <div className="flex justify-between items-center text-xs">
                <span className="text-muted-foreground">Giá hợp đồng đã chốt:</span>
                <span className="font-bold text-foreground font-tabular text-sm">{formatVND(7000000)}</span>
              </div>
              <div className="flex justify-between items-center text-xs">
                <span className="text-muted-foreground">Tiền đặt cọc đã thanh toán:</span>
                <span className="font-semibold text-emerald-600 font-tabular">{formatVND(2000000)}</span>
              </div>
              <div className="flex justify-between items-center text-xs pt-1 border-t">
                <span className="font-semibold text-foreground">Còn phải thanh toán khi kết thúc:</span>
                <span className="font-bold text-rose-600 font-tabular">{formatVND(5000000)}</span>
              </div>
            </div>

            <div className="p-4 rounded-lg bg-card border flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="p-2 rounded-lg bg-primary/10 text-primary">
                  <Bus className="w-5 h-5" />
                </div>
                <div>
                  <p className="font-bold text-xs">Xe 45 chỗ đời mới: 29B-999.45</p>
                  <p className="text-xs text-muted-foreground">Tài xế: Nguyễn Văn Hùng</p>
                </div>
              </div>
              <a
                href="tel:0988776655"
                className="inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-md bg-emerald-600 text-white hover:bg-emerald-700"
              >
                <Phone className="w-3.5 h-3.5" />
                <span>Gọi tài xế</span>
              </a>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
};
