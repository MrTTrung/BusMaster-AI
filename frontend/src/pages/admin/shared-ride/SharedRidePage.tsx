import React, { useEffect, useState } from 'react';
import { PageHeader } from '@/components/layout/PageHeader';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { FormAlert } from '@/components/ui/form-field';
import { useAuth } from '@/context/AuthContext';
import { organizationService, type Branch } from '@/services/organization';
import { StopsTab } from './StopsTab';
import { RoutesTab } from './RoutesTab';
import { TripsTab } from './TripsTab';
import { BookingsTab } from './BookingsTab';

/*
 * Shared Ride operations (Smart Mobility Phase B). ADMIN works across every
 * branch of the company; STAFF only in its assigned branch (the backend
 * answers 403 for a STAFF account without a branch, shown as returned).
 */
export const SharedRidePage: React.FC = () => {
  const { user } = useAuth();
  const isAdmin = user?.role?.toUpperCase() === 'ADMIN';
  const [branches, setBranches] = useState<Branch[]>([]);
  useEffect(() => {
    if (!isAdmin) return;
    organizationService.listBranches().then((p) => setBranches(p.items)).catch(() => setBranches([]));
  }, [isAdmin]);
  const unassigned = !isAdmin && user?.branchId === null;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Đi chung theo tuyến"
        breadcrumb={[{ label: 'Vận hành' }]}
        description="Điểm dừng, tuyến, giá theo chặng và chuyến bán từng ghế. Đơn thuê nguyên xe vẫn ở mục Đơn thuê xe."
      />
      {unassigned && (
        <FormAlert tone="info">Tài khoản của bạn chưa được phân công chi nhánh. Liên hệ quản trị viên để làm việc với chuyến đi chung.</FormAlert>
      )}
      <Tabs defaultValue="trips">
        <TabsList className="w-full justify-start overflow-x-auto sm:w-auto">
          <TabsTrigger value="trips">Chuyến</TabsTrigger>
          <TabsTrigger value="bookings">Vé</TabsTrigger>
          <TabsTrigger value="routes">Tuyến & giá</TabsTrigger>
          <TabsTrigger value="stops">Điểm dừng</TabsTrigger>
        </TabsList>
        <TabsContent value="trips" className="mt-4"><TripsTab isAdmin={isAdmin} /></TabsContent>
        <TabsContent value="bookings" className="mt-4"><BookingsTab /></TabsContent>
        <TabsContent value="routes" className="mt-4"><RoutesTab isAdmin={isAdmin} /></TabsContent>
        <TabsContent value="stops" className="mt-4"><StopsTab isAdmin={isAdmin} branches={branches} /></TabsContent>
      </Tabs>
    </div>
  );
};
