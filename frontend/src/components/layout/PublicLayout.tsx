import React from 'react';
import { Link, Outlet, NavLink, useLocation, useNavigate } from 'react-router-dom';
import { Bus, PhoneCall, MessageCircle, Search, ShieldCheck, UserRound } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { useAuth } from '@/context/AuthContext';
import { cn } from '@/lib/utils';

export const PublicLayout: React.FC = () => {
  const navigate = useNavigate();
  const { user, isAuthenticated, logout } = useAuth();
  const isCustomer = isAuthenticated && user?.role?.toUpperCase() === 'CUSTOMER';
  // On narrow screens the floating buttons covered the booking chat's send button
  // (TASK 21 BUG-03). The same hotline and Zalo links stay in the top bar.
  // TASK 22: the same applies to the account forms (profile, driver application).
  const hideFloatingOnMobile = ['/book', '/profile', '/driver-application', '/my-driver-application'].includes(useLocation().pathname);

  return (
    <div className="min-h-screen flex flex-col bg-background text-foreground antialiased">
      {/* Top Banner / Hotline bar */}
      <div className="bg-primary text-primary-foreground text-xs py-2 px-4">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <span className="font-semibold">Dịch vụ cho thuê xe du lịch 29 – 35 – 45 chỗ đời mới</span>
            <span className="hidden md:inline">|</span>
            <span className="hidden md:inline opacity-90">Phục vụ tham quan, cưới hỏi, công tác toàn quốc</span>
          </div>
          <div className="flex items-center gap-4">
            <a href="tel:0912345678" className="hover:underline flex items-center gap-1 font-bold">
              <PhoneCall className="w-3.5 h-3.5" />
              <span>Hotline 24/7: 0912.345.678</span>
            </a>
            <a
              href="https://zalo.me"
              target="_blank"
              rel="noreferrer"
              className="hover:underline flex items-center gap-1 text-cyan-200"
            >
              <MessageCircle className="w-3.5 h-3.5" />
              <span>Chat Zalo tư vấn</span>
            </a>
          </div>
        </div>
      </div>

      {/* Main Navbar */}
      <header className="sticky top-0 z-30 border-b bg-background/95 backdrop-blur-md">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <Link to="/" aria-label="AI Smart Bus – Trang chủ" className="flex items-center gap-3 rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2">
            <div className="h-10 w-10 rounded-xl bg-primary flex items-center justify-center text-primary-foreground shadow-sm">
              <Bus className="h-6 w-6" />
            </div>
            {/* Icon only on phones (the text wrapped into the top bar); tagline on wide screens. */}
            <div className="hidden sm:block whitespace-nowrap">
              <span className="font-extrabold text-lg tracking-tight text-foreground">AI SMART BUS</span>
              <span className="hidden xl:block text-[11px] text-muted-foreground font-medium">Đặt xe thông minh & Minh bạch giá</span>
            </div>
          </Link>

          <nav className="hidden lg:flex items-center gap-5 xl:gap-6 text-sm font-medium whitespace-nowrap">
            <NavLink
              to="/"
              className={({ isActive }) =>
                isActive ? 'text-primary font-semibold' : 'text-muted-foreground hover:text-foreground'
              }
            >
              Trang chủ
            </NavLink>
            <NavLink
              to="/book"
              className={({ isActive }) =>
                isActive ? 'text-primary font-semibold' : 'text-muted-foreground hover:text-foreground'
              }
            >
              Đặt xe trực tuyến
            </NavLink>
            <NavLink
              to="/lookup"
              className={({ isActive }) =>
                isActive ? 'text-primary font-semibold' : 'text-muted-foreground hover:text-foreground'
              }
            >
              Tra cứu đơn hàng
            </NavLink>
            {isCustomer && (
              <NavLink
                to="/my-bookings"
                className={({ isActive }) =>
                  isActive ? 'text-primary font-semibold' : 'text-muted-foreground hover:text-foreground'
                }
              >
                Đơn của tôi
              </NavLink>
            )}
            {/* Wide screens only; elsewhere it is reached from the profile page. */}
            {isCustomer && (
              <NavLink
                to="/my-driver-application"
                className={({ isActive }) =>
                  cn('hidden xl:inline', isActive ? 'text-primary font-semibold' : 'text-muted-foreground hover:text-foreground')
                }
              >
                Làm tài xế
              </NavLink>
            )}
          </nav>

          <div className="flex items-center gap-3">
            {/* Same target as the "Tra cứu đơn hàng" nav link; shown where the header has room. */}
            <Button variant="outline" size="sm" onClick={() => navigate('/lookup')} className="hidden sm:inline-flex lg:hidden 2xl:inline-flex text-xs">
              <Search className="w-3.5 h-3.5 mr-1" />
              Tra cứu đơn
            </Button>
            {/* Narrow screens have room for one action: a signed-in user gets their account
                actions ("Đơn của tôi" for a customer) instead of the booking button (TASK 21). */}
            <Button size="sm" onClick={() => navigate('/book')} className={isAuthenticated ? 'hidden sm:inline-flex text-xs font-semibold' : 'text-xs font-semibold'}>
              Gửi yêu cầu đặt xe
            </Button>
            {isCustomer && (
              <Button variant="outline" size="sm" onClick={() => navigate('/my-bookings')} className="lg:hidden text-xs">
                Đơn của tôi
              </Button>
            )}
            {isAuthenticated ? (
              <>
                <Button variant="ghost" size="sm" onClick={() => navigate('/profile')} className="text-xs text-muted-foreground" aria-label="Tài khoản của tôi">
                  <UserRound className="w-3.5 h-3.5 sm:mr-1" aria-hidden />
                  <span className="hidden sm:inline">Tài khoản</span>
                </Button>
                <Button variant="ghost" size="sm" onClick={() => void logout()} className="text-xs text-muted-foreground">
                  Đăng xuất
                </Button>
              </>
            ) : (
              <>
                <Button variant="ghost" size="sm" onClick={() => navigate('/login')} className="text-xs text-muted-foreground">
                  Đăng nhập
                </Button>
                <Button variant="outline" size="sm" onClick={() => navigate('/register')} className="hidden sm:inline-flex text-xs">
                  Đăng ký
                </Button>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Main Content Area */}
      <main className="flex-1">
        <Outlet />
      </main>

      {/* Floating CTA for Direct Contact (Crucial for Non-Technical & Senior Users) */}
      <div className={`fixed bottom-6 right-6 z-50 flex-col gap-2 ${hideFloatingOnMobile ? 'hidden sm:flex' : 'flex'}`}>
        <a
          href="https://zalo.me"
          target="_blank"
          rel="noreferrer"
          className="flex items-center gap-2 px-3.5 py-2 rounded-full bg-blue-600 hover:bg-blue-700 text-white shadow-lg text-xs font-semibold transition-transform hover:scale-105"
        >
          <MessageCircle className="w-4 h-4" />
          <span>Chat Zalo</span>
        </a>
        <a
          href="tel:0912345678"
          className="flex items-center gap-2 px-3.5 py-2 rounded-full bg-emerald-600 hover:bg-emerald-700 text-white shadow-lg text-xs font-semibold transition-transform hover:scale-105"
        >
          <PhoneCall className="w-4 h-4 animate-bounce" />
          <span>Gọi: 0912.345.678</span>
        </a>
      </div>

      {/* Public Footer */}
      <footer className="border-t bg-muted/40 text-muted-foreground text-xs py-8 px-4">
        <div className="max-w-7xl mx-auto grid grid-cols-1 md:grid-cols-3 gap-6">
          <div>
            <div className="flex items-center gap-2 mb-2 text-foreground font-bold text-sm">
              <Bus className="w-4 h-4 text-primary" />
              <span>AI SMART BUS PLATFORM</span>
            </div>
            <p className="leading-relaxed">
              Hệ thống vận tải và điều hành xe du lịch thông minh. Cung cấp các dòng xe 29 chỗ, 35 chỗ, 45 chỗ đạt chuẩn chất lượng cao.
            </p>
          </div>

          <div>
            <h4 className="font-semibold text-foreground mb-2">Quy định đặt xe & Minh bạch giá</h4>
            <p className="leading-relaxed">
              Báo giá hiển thị trên website là báo giá dự kiến. Để đảm bảo phục vụ tốt nhất, nhà xe sẽ liên hệ chốt hợp đồng và xếp xe sau khi kiểm tra lịch chi tiết.
            </p>
          </div>

          <div>
            <h4 className="font-semibold text-foreground mb-2">Liên hệ hỗ trợ</h4>
            <p>Hotline: 0912.345.678 (24/7)</p>
            <p>Email: contact@aismartbus.vn</p>
            <p>Văn phòng: Hà Nội - Thái Nguyên</p>
          </div>
        </div>

        <div className="max-w-7xl mx-auto mt-6 pt-4 border-t border-border flex flex-col sm:flex-row items-center justify-between gap-2 text-[11px]">
          <p>© 2026 AI Smart Bus. Bản quyền thuộc về nhà xe.</p>
          <div className="flex items-center gap-2">
            <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
            <span>Cam kết an toàn và đúng giờ</span>
          </div>
        </div>
      </footer>
    </div>
  );
};
