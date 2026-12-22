import React from 'react';
import { Construction } from 'lucide-react';
import { PageHeader } from '@/components/layout/PageHeader';

/** Routes kept in the menu history but without an API yet: say so plainly, show no demo data. */
export const DeferredPage: React.FC<{ title: string }> = ({ title }) => (
  <div className="space-y-6">
    <PageHeader title={title} />
    <div className="flex flex-col items-center rounded-xl border border-dashed bg-card px-6 py-14 text-center">
      <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-slate-100 text-slate-600 dark:bg-muted">
        <Construction className="h-6 w-6" aria-hidden="true" />
      </span>
      <h2 className="mt-4 text-base font-semibold text-foreground">Chức năng chưa sẵn sàng</h2>
      <p className="mt-1 max-w-md text-sm text-muted-foreground">
        Chức năng này chưa có API ở máy chủ, nên chưa hiển thị dữ liệu. Không có dữ liệu mẫu nào được dùng thay thế.
      </p>
    </div>
  </div>
);
