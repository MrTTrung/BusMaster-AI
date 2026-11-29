import React from 'react';
import { Shield, Plus } from 'lucide-react';
import { Card, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';

export const UsersPage: React.FC = () => {
  const users = [
    {
      id: 'usr-01',
      name: 'Nguyễn Quản Trị (Admin)',
      email: 'admin@aismartbus.vn',
      phone: '0912 345 678',
      role: 'ADMIN',
      status: 'ACTIVE',
      lastLogin: 'Hôm nay 08:30',
    },
    {
      id: 'usr-02',
      name: 'Lê Điều Hành (Staff)',
      email: 'staff@aismartbus.vn',
      phone: '0988 112 233',
      role: 'STAFF',
      status: 'ACTIVE',
      lastLogin: 'Hôm nay 07:45',
    },
    {
      id: 'usr-03',
      name: 'Trần Văn Bình (Tài xế)',
      email: 'binh.tran@aismartbus.vn',
      phone: '0912 345 678',
      role: 'DRIVER',
      status: 'ACTIVE',
      lastLogin: 'Hôm nay 06:05 (App PWA)',
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-foreground flex items-center gap-2">
            <Shield className="w-5 h-5 text-primary" />
            <span>Tài Khoản & Phân Quyền (RBAC)</span>
          </h1>
          <p className="text-xs text-muted-foreground mt-0.5">
            Quản trị viên (ADMIN), Nhân viên điều hành (STAFF), Tài xế (DRIVER) và Khách hàng (CUSTOMER)
          </p>
        </div>

        <Button size="sm" className="text-xs gap-1.5">
          <Plus className="w-4 h-4" />
          <span>Thêm tài khoản</span>
        </Button>
      </div>

      <Card>
        <CardContent className="p-0 overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-muted/40 border-b text-muted-foreground uppercase text-[10px]">
              <tr>
                <th className="p-3 font-semibold">Họ tên</th>
                <th className="p-3 font-semibold">Tài khoản & Email</th>
                <th className="p-3 font-semibold">Số điện thoại</th>
                <th className="p-3 font-semibold text-center">Vai trò (Role)</th>
                <th className="p-3 font-semibold text-center">Trạng thái</th>
                <th className="p-3 font-semibold text-right">Đăng nhập gần nhất</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {users.map((u) => (
                <tr key={u.id} className="hover:bg-muted/30 transition-colors">
                  <td className="p-3 font-bold text-foreground">{u.name}</td>
                  <td className="p-3 text-muted-foreground font-mono">{u.email}</td>
                  <td className="p-3 text-muted-foreground font-mono">{u.phone}</td>
                  <td className="p-3 text-center">
                    <Badge
                      variant={u.role === 'ADMIN' ? 'default' : u.role === 'STAFF' ? 'info' : 'secondary'}
                      className="text-[10px]"
                    >
                      {u.role}
                    </Badge>
                  </td>
                  <td className="p-3 text-center">
                    <span className="inline-flex items-center gap-1 text-[11px] text-emerald-600 font-medium">
                      <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
                      Hoạt động
                    </span>
                  </td>
                  <td className="p-3 text-right text-muted-foreground font-mono text-[11px]">{u.lastLogin}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
};
