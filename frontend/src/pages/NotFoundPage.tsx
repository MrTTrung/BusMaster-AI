import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Bus, ArrowLeft } from 'lucide-react';
import { Button } from '@/components/ui/button';

export const NotFoundPage: React.FC = () => {
  const navigate = useNavigate();

  return (
    <div className="min-h-screen flex items-center justify-center p-6 bg-background text-foreground text-center">
      <div className="space-y-4 max-w-md">
        <div className="w-16 h-16 rounded-2xl bg-primary/10 text-primary flex items-center justify-center mx-auto">
          <Bus className="w-8 h-8" />
        </div>
        <h1 className="text-4xl font-extrabold tracking-tight">404</h1>
        <h2 className="text-xl font-bold">Không tìm thấy trang yêu cầu</h2>
        <p className="text-xs text-muted-foreground">
          Đường dẫn quý khách truy cập không tồn tại hoặc đã được chuyển sang phân hệ khác.
        </p>
        <Button onClick={() => navigate('/')} className="text-xs">
          <ArrowLeft className="w-4 h-4 mr-2" />
          Quay lại trang chủ
        </Button>
      </div>
    </div>
  );
};
