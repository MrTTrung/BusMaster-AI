import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, Bus } from 'lucide-react';
import { Button } from '@/components/ui/button';

export const NotFoundPage: React.FC = () => (
  <main className="flex min-h-screen items-center justify-center bg-slate-50 p-6 text-center text-foreground dark:bg-background">
    <div className="max-w-md space-y-4">
      <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-navy text-white">
        <Bus className="h-7 w-7" aria-hidden="true" />
      </span>
      <p className="text-sm font-semibold text-primary">Lỗi 404</p>
      <h1 className="text-2xl font-semibold tracking-tight">Không tìm thấy trang</h1>
      <p className="text-sm text-muted-foreground">Đường dẫn không tồn tại hoặc đã được thay đổi.</p>
      <Button asChild>
        <Link to="/"><ArrowLeft className="mr-2 h-4 w-4" aria-hidden="true" /> Về trang chủ</Link>
      </Button>
    </div>
  </main>
);
