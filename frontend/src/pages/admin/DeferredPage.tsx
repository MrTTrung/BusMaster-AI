import React from 'react';

export const DeferredPage: React.FC<{ title: string }> = ({ title }) => (
  <div className="rounded-xl border bg-card p-6 space-y-2">
    <h1 className="text-xl font-bold">{title}</h1>
    <p className="text-sm text-muted-foreground">
      Chức năng này chưa có API. Màn hình demo không được dùng như dữ liệu vận hành.
    </p>
  </div>
);
