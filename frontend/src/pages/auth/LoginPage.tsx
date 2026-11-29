import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bus, ArrowRight, ShieldCheck } from 'lucide-react';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';

export const LoginPage: React.FC = () => {
  const [email, setEmail] = useState('admin@aismartbus.vn');
  const [password, setPassword] = useState('password123');
  const navigate = useNavigate();

  const handleLogin = (e: React.FormEvent) => {
    e.preventDefault();
    // Scaffold redirect to Admin Dashboard
    navigate('/admin/dashboard');
  };

  return (
    <div className="min-h-screen grid grid-cols-1 md:grid-cols-2 antialiased">
      {/* Brand Hero Side (Desktop) */}
      <div className="hidden md:flex flex-col justify-between p-12 bg-gradient-to-br from-primary to-slate-900 text-white">
        <div className="flex items-center gap-3">
          <div className="h-10 w-10 rounded-xl bg-white/10 backdrop-blur-md flex items-center justify-center border border-white/20">
            <Bus className="h-6 w-6 text-white" />
          </div>
          <span className="font-bold text-lg tracking-tight">AI SMART BUS</span>
        </div>

        <div className="space-y-4 max-w-md">
          <h2 className="text-3xl font-extrabold leading-tight">
            Nền Tảng Điều Hành & Đặt Xe Du Lịch Thông Minh
          </h2>
          <p className="text-sm text-blue-100/80 leading-relaxed">
            Tối ưu hóa quản lý 1–3 xe. Chống trùng lịch bằng giao dịch bảo đảm. Hỗ trợ nhập đơn thông minh qua AI Assistant.
          </p>
        </div>

        <div className="flex items-center gap-2 text-xs text-blue-200/80">
          <ShieldCheck className="w-4 h-4 text-emerald-400" />
          <span>Bảo mật phân quyền RBAC & Mã hóa an toàn</span>
        </div>
      </div>

      {/* Login Form Side */}
      <div className="flex items-center justify-center p-6 bg-background">
        <div className="w-full max-w-sm space-y-6">
          <div className="space-y-1 text-center md:text-left">
            <h1 className="text-2xl font-bold tracking-tight text-foreground">Đăng Nhập Hệ Thống</h1>
            <p className="text-xs text-muted-foreground">
              Dành cho Quản trị viên, Nhân viên điều hành và Tài xế
            </p>
          </div>

          <form onSubmit={handleLogin} className="space-y-4">
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-foreground">Email hoặc Số điện thoại</label>
              <Input
                type="text"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="admin@aismartbus.vn"
              />
            </div>

            <div className="space-y-1.5">
              <div className="flex justify-between items-center text-xs">
                <label className="font-medium text-foreground">Mật khẩu</label>
                <a href="#forgot" className="text-primary hover:underline text-[11px]">
                  Quên mật khẩu?
                </a>
              </div>
              <Input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
              />
            </div>

            <Button type="submit" className="w-full font-semibold">
              <span>Đăng nhập vào bảng điều hành</span>
              <ArrowRight className="w-4 h-4 ml-2" />
            </Button>
          </form>

          <div className="pt-4 border-t text-center space-y-2">
            <p className="text-xs text-muted-foreground">
              Khách hàng muốn đặt xe hoặc tra cứu đơn hàng?
            </p>
            <div className="flex items-center justify-center gap-4 text-xs font-semibold text-primary">
              <a href="/" className="hover:underline">Về trang chủ</a>
              <span>•</span>
              <a href="/lookup" className="hover:underline">Tra cứu đơn</a>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
