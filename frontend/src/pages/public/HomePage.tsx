import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Bus, Users, Shield, Clock, ArrowRight, CheckCircle2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';

export const HomePage: React.FC = () => {
  const navigate = useNavigate();

  const fleetTypes = [
    {
      capacity: '29 Chỗ',
      model: 'Hyundai County / Thaco TB82',
      suitableFor: 'Phù hợp đoàn gia đình, cơ quan nhỏ, rước dâu',
      features: ['Ghế ngả cao cấp', 'Điều hòa 2 chiều', 'Cốp hành lý rộng', 'Wifi & Nước uống'],
      badge: 'Phổ biến nhất',
    },
    {
      capacity: '35 Chỗ',
      model: 'Thaco Meadow / Samco Felix',
      suitableFor: 'Đoàn học sinh, du lịch cơ quan, công tác dài ngày',
      features: ['Bầu hơi êm ái', 'Màn hình TV LCD', 'Micro hướng dẫn viên', 'Cổng sạc USB'],
      badge: 'Êm ái & Tiện nghi',
    },
    {
      capacity: '45 Chỗ',
      model: 'Hyundai Universe / Thaco Bluesky',
      suitableFor: 'Đoàn đông người, tour du lịch liên tỉnh, đại hội',
      features: ['Đẳng cấp Universe', 'Động cơ mạnh mẽ', 'Hầm hàng cực lớn', 'Ghế bọc da VIP'],
      badge: 'Sang trọng & Rộng rãi',
    },
  ];

  return (
    <div className="space-y-16 pb-16">
      {/* Hero Section */}
      <section className="relative bg-gradient-to-b from-primary/10 via-background to-background py-16 px-4">
        <div className="max-w-5xl mx-auto text-center space-y-6">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-primary/10 text-primary text-xs font-semibold">
            <Bus className="w-3.5 h-3.5" />
            <span>Nền tảng đặt xe thông minh AI Smart Bus</span>
          </div>

          <h1 className="text-3xl sm:text-5xl font-extrabold tracking-tight text-foreground leading-tight">
            Thuê Xe Du Lịch 29 – 35 – 45 Chỗ <br />
            <span className="text-primary">Minh Bạch Giá & Đúng Giờ Tuyệt Đối</span>
          </h1>

          <p className="text-muted-foreground text-sm sm:text-base max-w-2xl mx-auto">
            Hệ thống đặt xe trực tuyến 24/7. Nhận báo giá ước tính ngay lập tức. Điều phối xe chuyên nghiệp, không lo trùng lịch, tài xế kinh nghiệm phục vụ tận tâm.
          </p>

          <div className="flex flex-col sm:flex-row items-center justify-center gap-3 pt-2">
            <Button size="lg" onClick={() => navigate('/book')} className="w-full sm:w-auto font-semibold">
              Gửi yêu cầu đặt xe ngay
              <ArrowRight className="w-4 h-4 ml-2" />
            </Button>
            <Button size="lg" variant="outline" onClick={() => navigate('/lookup')} className="w-full sm:w-auto">
              Tra cứu tiến độ chuyến đi
            </Button>
          </div>
        </div>
      </section>

      {/* Fleet Showcase */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
        <div className="text-center space-y-2">
          <h2 className="text-2xl font-bold tracking-tight text-foreground">Đội Xe Đời Mới Phục Vụ Quý Khách</h2>
          <p className="text-sm text-muted-foreground">Toàn bộ xe được kiểm định định kỳ, bảo hiểm hành khách đầy đủ</p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {fleetTypes.map((bus) => (
            <Card key={bus.capacity} className="overflow-hidden border hover:border-primary/50 transition-all shadow-xs">
              <div className="p-6 space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-xl font-bold text-foreground">{bus.capacity}</h3>
                  <span className="text-xs px-2.5 py-0.5 rounded-full bg-primary/10 text-primary font-semibold">
                    {bus.badge}
                  </span>
                </div>

                <p className="font-medium text-sm text-primary">{bus.model}</p>
                <p className="text-xs text-muted-foreground">{bus.suitableFor}</p>

                <div className="pt-2 border-t space-y-2">
                  {bus.features.map((f, i) => (
                    <div key={i} className="flex items-center gap-2 text-xs text-foreground">
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                      <span>{f}</span>
                    </div>
                  ))}
                </div>

                <Button className="w-full mt-4" variant="secondary" onClick={() => navigate('/book')}>
                  Đặt xe {bus.capacity}
                </Button>
              </div>
            </Card>
          ))}
        </div>
      </section>

      {/* Core Values Banner */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-6 p-8 rounded-2xl bg-muted/40 border">
          <div className="flex items-start gap-4">
            <div className="p-3 rounded-xl bg-primary/10 text-primary">
              <Shield className="w-6 h-6" />
            </div>
            <div>
              <h4 className="font-bold text-sm text-foreground">An toàn là trên hết</h4>
              <p className="text-xs text-muted-foreground mt-1">Xe đăng kiểm định kỳ, tài xế bằng D/E trên 5 năm kinh nghiệm đường dài.</p>
            </div>
          </div>

          <div className="flex items-start gap-4">
            <div className="p-3 rounded-xl bg-emerald-500/10 text-emerald-600">
              <Clock className="w-6 h-6" />
            </div>
            <div>
              <h4 className="font-bold text-sm text-foreground">Đúng giờ & Cam kết</h4>
              <p className="text-xs text-muted-foreground mt-1">Xe có mặt trước giờ đón 30 phút. Tránh xung đột lịch bằng hệ thống thông minh.</p>
            </div>
          </div>

          <div className="flex items-start gap-4">
            <div className="p-3 rounded-xl bg-violet-500/10 text-violet-600">
              <Users className="w-6 h-6" />
            </div>
            <div>
              <h4 className="font-bold text-sm text-foreground">Báo giá rõ ràng</h4>
              <p className="text-xs text-muted-foreground mt-1">Không phát sinh chi phí ẩn. Hợp đồng rõ ràng, hóa đơn VAT đầy đủ theo yêu cầu.</p>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
};
