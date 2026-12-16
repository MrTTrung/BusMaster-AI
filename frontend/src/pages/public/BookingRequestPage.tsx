import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Bus, MapPin, Users, Info, CheckCircle2, Phone, LogIn, AlertCircle, Loader2 } from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { bookingService } from '@/services/bookings';
import { businessInputToIso } from '@/lib/utils';

export const BookingRequestPage: React.FC = () => {
  const { user, isAuthenticated } = useAuth();
  const navigate = useNavigate();

  const [submitted, setSubmitted] = useState(false);
  const [createdBookingCode, setCreatedBookingCode] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const [formData, setFormData] = useState({
    fullName: user?.fullName || '',
    phone: user?.email ? '' : '',
    email: user?.email || '',
    pickup: '',
    destination: '',
    departure: '',
    returnTime: '',
    passengers: 30,
    vehicleType: '35',
    stops: 1,
    notes: '',
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);

    if (!isAuthenticated || user?.role?.toUpperCase() !== 'CUSTOMER') {
      setErrorMessage('Đặt xe khách vãng lai chưa được mở. Tài khoản CUSTOMER có thể gửi yêu cầu; ADMIN và STAFF tạo đơn trong mục Đơn đặt xe.');
      return;
    }

    // D-09: the typed wall time is Asia/Ho_Chi_Minh, whatever the browser timezone.
    const departureIso = businessInputToIso(formData.departure);
    const returnIso = formData.returnTime ? businessInputToIso(formData.returnTime) : undefined;
    if (!departureIso || returnIso === null) {
      setErrorMessage('Thời gian không hợp lệ.');
      return;
    }

    setIsSubmitting(true);
    try {

      const created = await bookingService.createBooking({
        pickupAddress: formData.pickup,
        destination: formData.destination,
        departureTime: departureIso,
        returnTime: returnIso,
        passengerCount: Number(formData.passengers),
        requestedSeatCapacity: Number(formData.vehicleType),
        notes: formData.notes || undefined,
      });

      setCreatedBookingCode(created.id);
      setSubmitted(true);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Không thể gửi yêu cầu đặt xe. Vui lòng thử lại hoặc gọi Hotline.';
      setErrorMessage(msg);
    } finally {
      setIsSubmitting(false);
    }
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
            Mã bản ghi: <span className="font-mono font-bold text-primary">{createdBookingCode}</span>
          </CardDescription>

          <div className="my-6 p-4 rounded-lg bg-background border text-left text-xs space-y-2">
            <p><span className="text-muted-foreground">Người liên hệ:</span> <strong className="text-foreground">{formData.fullName} ({formData.phone})</strong></p>
            <p><span className="text-muted-foreground">Tuyến đường:</span> <strong className="text-foreground">{formData.pickup} → {formData.destination}</strong></p>
            <p><span className="text-muted-foreground">Sức chứa yêu cầu:</span> <strong className="text-foreground">{formData.vehicleType}</strong></p>
          </div>

          <p className="text-xs text-muted-foreground mb-6">
            Đơn đang chờ nhân viên xử lý. Hệ thống chưa có báo giá tự động và chưa có tra cứu khách vãng lai.
          </p>

          <div className="flex flex-col sm:flex-row gap-3">
            <Button onClick={() => setSubmitted(false)} variant="outline" className="flex-1">
              Gửi thêm yêu cầu khác
            </Button>
            <Button onClick={() => navigate('/')} className="flex-1">
              Về trang chủ
            </Button>
          </div>
        </Card>
      </div>
    );
  }

  return (
    <div className="max-w-3xl mx-auto py-12 px-4 space-y-6">
      <div className="text-center space-y-2">
        <h1 className="text-2xl sm:text-3xl font-extrabold text-foreground">Yêu Cầu Đặt Xe Trực Tuyến</h1>
        <p className="text-sm text-muted-foreground">
          Điền thông tin lộ trình và dòng xe để nhận báo giá dự toán ngay lập tức.
        </p>
      </div>

      {/* Decision D-03 Information Banner */}
      {!isAuthenticated && (
        <div className="p-4 rounded-xl border border-amber-200 bg-amber-50 dark:bg-amber-950/30 dark:border-amber-800 text-amber-900 dark:text-amber-200 text-xs flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 shadow-xs">
          <div className="flex items-start gap-2.5">
            <AlertCircle className="w-5 h-5 text-amber-600 mt-0.5 shrink-0" />
            <div>
              <p className="font-semibold text-sm">Quý khách chưa đăng nhập tài khoản</p>
              <p className="text-amber-700 dark:text-amber-300 mt-0.5">
                Theo quy định bảo mật hệ thống (Quyết định D-03), đặt xe trực tuyến qua API yêu cầu đăng nhập. Quý khách có thể đăng nhập hoặc liên hệ trực tiếp điều hành để được phục vụ ngay.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0 w-full sm:w-auto">
            <Button size="sm" onClick={() => navigate('/login?redirect=/book')} className="text-xs h-8 gap-1.5 w-full sm:w-auto">
              <LogIn className="w-3.5 h-3.5" /> Đăng nhập
            </Button>
            <a
              href="tel:0912345678"
              className="inline-flex items-center justify-center gap-1.5 px-3 h-8 rounded-md bg-amber-600 text-white font-medium hover:bg-amber-700 transition-colors text-xs shrink-0"
            >
              <Phone className="w-3.5 h-3.5" /> Hotline 24/7
            </a>
          </div>
        </div>
      )}

      {errorMessage && (
        <div className="p-4 rounded-lg border border-rose-200 bg-rose-50 text-rose-800 dark:bg-rose-950/40 dark:border-rose-800 dark:text-rose-300 text-xs flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}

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
              <label htmlFor="f-bookingrequest-1" className="text-xs font-medium text-foreground">Họ và tên *</label>
              <Input id="f-bookingrequest-1"
                required
                placeholder="Nguyễn Văn An"
                value={formData.fullName}
                onChange={(e) => setFormData({ ...formData, fullName: e.target.value })}
              />
            </div>
            <div className="space-y-1">
              <label htmlFor="f-bookingrequest-2" className="text-xs font-medium text-foreground">Số điện thoại liên hệ *</label>
              <Input id="f-bookingrequest-2"
                required
                type="tel"
                placeholder="0912345678"
                value={formData.phone}
                onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
              />
            </div>
            <div className="sm:col-span-2 space-y-1">
              <label htmlFor="f-bookingrequest-3" className="text-xs font-medium text-foreground">Email (Không bắt buộc)</label>
              <Input id="f-bookingrequest-3"
                type="email"
                placeholder="an.nguyen@example.com (để nhận phiếu xác nhận)"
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
                <label htmlFor="f-bookingrequest-4" className="text-xs font-medium text-foreground">Điểm đón khách *</label>
                <Input id="f-bookingrequest-4"
                  required
                  placeholder="Ví dụ: Bến xe Mỹ Đình, Hà Nội"
                  value={formData.pickup}
                  onChange={(e) => setFormData({ ...formData, pickup: e.target.value })}
                />
              </div>
              <div className="space-y-1">
                <label htmlFor="f-bookingrequest-5" className="text-xs font-medium text-foreground">Điểm đến *</label>
                <Input id="f-bookingrequest-5"
                  required
                  placeholder="Ví dụ: TP. Thái Nguyên hoặc Sầm Sơn, Thanh Hóa"
                  value={formData.destination}
                  onChange={(e) => setFormData({ ...formData, destination: e.target.value })}
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="space-y-1">
                <label htmlFor="f-bookingrequest-6" className="text-xs font-medium text-foreground">Ngày & Giờ khởi hành * <span className="font-normal text-muted-foreground">(giờ Việt Nam)</span></label>
                <Input id="f-bookingrequest-6"
                  required
                  type="datetime-local"
                  value={formData.departure}
                  onChange={(e) => setFormData({ ...formData, departure: e.target.value })}
                />
              </div>
              <div className="space-y-1">
                <label htmlFor="f-bookingrequest-7" className="text-xs font-medium text-foreground">Ngày & Giờ về (Nếu đi khứ hồi) <span className="font-normal text-muted-foreground">(giờ Việt Nam)</span></label>
                <Input id="f-bookingrequest-7"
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
                  <p className="text-base font-bold">{seats} Chỗ</p>
                  <span className="text-[10px] font-normal">Đời mới VIP</span>
                </div>
              ))}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="space-y-1">
                <label htmlFor="f-bookingrequest-8" className="text-xs font-medium text-foreground">Số lượng hành khách ước tính</label>
                <Input id="f-bookingrequest-8"
                  type="number"
                  min="1"
                  max="50"
                  value={formData.passengers}
                  onChange={(e) => setFormData({ ...formData, passengers: parseInt(e.target.value) || 1 })}
                />
              </div>
              <div className="space-y-1">
                <label htmlFor="f-bookingrequest-9" className="text-xs font-medium text-foreground">Số điểm đón/trả phát sinh</label>
                <Input id="f-bookingrequest-9"
                  type="number"
                  min="0"
                  max="10"
                  value={formData.stops}
                  onChange={(e) => setFormData({ ...formData, stops: parseInt(e.target.value) || 0 })}
                />
              </div>
            </div>

            <div className="space-y-1">
              <label htmlFor="f-bookingrequest-10" className="text-xs font-medium text-foreground">Ghi chú hoặc yêu cầu đặc biệt</label>
              <Input id="f-bookingrequest-10"
                placeholder="Ví dụ: Đón thêm 5 người ở cầu Thăng Long, mang theo hành lý cồng kềnh..."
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
              <p className="font-semibold text-foreground">Chưa có báo giá</p>
              <p className="text-muted-foreground">
                Công thức giá chưa được chốt. Đơn được gửi không kèm giá.
              </p>
            </div>
          </div>
          <Button type="submit" size="lg" className="w-full sm:w-auto font-bold shrink-0 gap-1.5" disabled={isSubmitting}>
            {isSubmitting ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" /> Đang gửi yêu cầu...
              </>
            ) : (
              'Gửi yêu cầu đặt xe'
            )}
          </Button>
        </div>
      </form>
    </div>
  );
};
