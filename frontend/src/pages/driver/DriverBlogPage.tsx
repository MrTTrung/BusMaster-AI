import React from 'react';
import { MyPostsSection } from '@/components/domain/blog-parts';

/* A driver writes posts and submits them; ADMIN/STAFF publish (BR-25). */
export const DriverBlogPage: React.FC = () => (
  <div className="space-y-4">
    <div>
      <h1 className="text-xl font-semibold tracking-tight">BusMaster Journal</h1>
      <p className="text-sm text-muted-foreground">Bài của bạn được công ty duyệt trước khi công khai.</p>
    </div>
    <MyPostsSection />
  </div>
);
