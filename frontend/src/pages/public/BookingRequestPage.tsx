import React, { useState } from 'react';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Bus, MapPin, Users, Info, CheckCircle2 } from 'lucide-react';
import { formatVND } from '@/lib/utils';

export const BookingRequestPage: React.FC = () => {
  const [submitted, setSubmitted] = useState(false);
  const [formData, setFormData] = useState({
    fullName: '',
    phone: '',
    email: '',
    pickup: '',
    destination: '',
    departure: '',
    returnTime: '',
    passengers: 30,
    vehicleType: '35',
    stops: 1,
    notes: '',
  });

  const estimatedPrice = 6800000;

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitted(true);
  };

  if (submitted) {
    return (
      <div className="max-w-xl mx-auto py-16 px-4">
        <Card className="text-center p-8 border-emerald-200 bg-emerald-50/30 dark:bg-emerald-950/20">
          <div className="w-16 h-16 rounded-full bg-emerald-100 text-emerald-600 flex items-center justify-center mx-auto mb-4">
            <CheckCircle2 className="w-8 h-8" />
          </div>
          <CardTitle className="text-2xl font-bold text-foreground">Gửi Yêu Cầu Thành Công!</CardTitle>
          <CardDescription className="text-muted-foreground mt-2">
            Mã yêu cầu của quý khách: <span className="font-mono font-bold text-primary">#BK-202611-99</span>
          </CardDescription>

          <div className="my-6 p-4 rounded-lg bg-background border text-left text-xs space-y-2">
            <p><span className="text-muted-foreground">Người liên hệ:</span> <strong className="text-foreground">{formData.fullName} ({formData.phone})</strong></p>
            <p><span className="text-muted-foreground">Tuyến đường:</span> <strong className="text-foreground">{formData.pickup} → {formData.destination}</strong></p>
            <p><span className="text-muted-foreground">Loại xe yêu cầu:</span> <strong className="text-foreground">Xe {formData.vehicleType} chỗ</strong></p>
            <p><span className="text-muted-foreground">Báo giá ước tính:</span> <strong className="text-primary font-tabular text-sm">{formatVND(estimatedPrice)}</strong></p>
          </div>

          <p className="text-xs text-muted-foreground mb-6">
            Nhân viên điều hành sẽ gọi điện cho quý khách trong vòng 15 phút để kiểm tra lịch xe và chốt giá hợp đồng chính thức.
          </p>

          <Button onClick={() => setSubmitted(false)} variant="outline" className="w-full">
            Gửi thêm yêu cầu khác
          </Button>
        </Card>
      </div>
    );
  }

  return (
    <div className="max-w-3xl mx-auto py-12 px-4 space-y-6">
      <div className="text-center space-y-2">
        <h1 className="text-2xl sm:text-3xl font-extrabold text-foreground">Yêu Cầu Đặt Xe Trực Tuyến</h1>
        <p className="text-sm text-muted-foreground">
          Quý khách không cần tài khoản. Vui lòng điền thông tin để nhận báo giá ước tính ngay lập tức.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-6">
        {/* Contact Info */}
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base flex items-center gap-2">
              <Users className="w-4 h-4 text-primary" />
              <span>1. Thông tin người đặt xe</span>
            </CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="space-y-1">
              <label className="text-xs font-medium text-foreground">Họ và tên *</label>
              <Input
                required
                placeholder="Nguyễn Văn An"
                value={formData.fullName}
                onChange={(e) => setFormData({ ...formData, fullName: e.target.value })}
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium text-foreground">Số điện thoại liên hệ *</label>
              <Input
                required
                type="tel"
                placeholder="0912 345 678"
                value={formData.phone}
                onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
              />
            </div>
            <div className="sm:col-span-2 space-y-1">
              <label className="text-xs font-medium text-foreground">Email (Không bắt buộc)</label>
              <Input
                type="email"
                placeholder="an.nguyen@example.com (để nhận xác nhận đơn)"
                value={formData.email}
                onChange={(e) => setFormData({ ...formData, email: e.target.value })}
              />
            </div>
          </CardContent>
        </Card>

        {/* Itinerary */}
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base flex items-center gap-2">
              <MapPin className="w-4 h-4 text-primary" />
              <span>2. Lịch trình di chuyển</span>
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="space-y-1">
                <label className="text-xs font-medium text-foreground">Điểm đón khách *</label>
                <Input
                  required
                  placeholder="Ví dụ: Bến xe Mỹ Đình, Hà Nội"
                  value={formData.pickup}
                  onChange={(e) => setFormData({ ...formData, pickup: e.target.value })}
                />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-foreground">Điểm đến *</label>
                <Input
                  required
                  placeholder="Ví dụ: TP. Thái Nguyên hoặc Sầm Sơn, Thanh Hóa"
                  value={formData.destination}
                  onChange={(e) => setFormData({ ...formData, destination: e.target.value })}
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="space-y-1">
                <label className="text-xs font-medium text-foreground">Ngày & Giờ khởi hành *</label>
                <Input
                  required
                  type="datetime-local"
                  value={formData.departure}
                  onChange={(e) => setFormData({ ...formData, departure: e.target.value })}
                />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-foreground">Ngày & Giờ về (Nếu đi khứ hồi)</label>
                <Input
                  type="datetime-local"
                  value={formData.returnTime}
                  onChange={(e) => setFormData({ ...formData, returnTime: e.target.value })}
                />
              </div>
            </div>
          </CardContent>
        </Card>

        {/* Bus selection */}
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base flex items-center gap-2">
              <Bus className="w-4 h-4 text-primary" />
              <span>3. Lựa chọn dòng xe</span>
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-3 gap-3">
              {['29', '35', '45'].map((seats) => (
                <div
                  key={seats}
                  onClick={() => setFormData({ ...formData, vehicleType: seats })}
                  className={`p-3 rounded-lg border text-center cursor-pointer transition-all ${
                    formData.vehicleType === seats
                      ? 'border-primary bg-primary/10 text-primary font-bold shadow-xs'
                      : 'hover:bg-muted text-muted-foreground'
                  }`}
                >
                  <p className="text-base">{seats} Chỗ</p>
                  <span className="text-[10px] font-normal">Đời mới VIP</span>
                </div>
              ))}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="space-y-1">
                <label className="text-xs font-medium text-foreground">Số lượng hành khách ước tính</label>
                <Input
                  type="number"
                  min="1"
                  max="50"
                  value={formData.passengers}
                  onChange={(e) => setFormData({ ...formData, passengers: parseInt(e.target.value) || 1 })}
                />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-foreground">Số điểm dừng phát sinh trên tuyến</label>
                <Input
                  type="number"
                  min="0"
                  max="10"
                  value={formData.stops}
                  onChange={(e) => setFormData({ ...formData, stops: parseInt(e.target.value) || 0 })}
                />
              </div>
            </div>

            <div className="space-y-1">
              <label className="text-xs font-medium text-foreground">Ghi chú hoặc yêu cầu đặc biệt</label>
              <Input
                placeholder="Ví dụ: Xe đón thêm 5 người ở cầu Thăng Long, cần mang theo hành lý cồng kềnh..."
                value={formData.notes}
                onChange={(e) => setFormData({ ...formData, notes: e.target.value })}
              />
            </div>
          </CardContent>
        </Card>

        {/* Price Estimate Banner */}
        <div className="p-4 rounded-xl bg-primary/5 border border-primary/20 flex flex-col sm:flex-row items-center justify-between gap-3">
          <div className="flex items-start gap-2.5">
            <Info className="w-5 h-5 text-primary mt-0.5 shrink-0" />
            <div className="text-xs space-y-0.5">
              <p className="font-semibold text-foreground">Báo giá ước tính sơ bộ: <span className="text-primary font-tabular text-sm font-bold">{formatVND(estimatedPrice)}</span></p>
              <p className="text-muted-foreground">
                Giá ước tính tính theo khoảng cách tiêu chuẩn và loại xe {formData.vehicleType} chỗ. Chưa bao gồm thuế VAT (nếu xuất hóa đơn).
              </p>
            </div>
          </div>
          <Button type="submit" size="lg" className="w-full sm:w-auto font-bold shrink-0">
            Gửi yêu cầu đặt xe
          </Button>
        </div>
      </form>
    </div>
  );
};
