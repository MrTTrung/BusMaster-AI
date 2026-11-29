import React from 'react';
import { BarChart3, Download } from 'lucide-react';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { formatVND } from '@/lib/utils';

export const ReportsPage: React.FC = () => {
  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-foreground flex items-center gap-2">
            <BarChart3 className="w-5 h-5 text-primary" />
            <span>Báo Cáo & Thống Kê Hiệu Suất</span>
          </h1>
          <p className="text-xs text-muted-foreground mt-0.5">
            Biểu đồ doanh thu, cơ cấu chi phí và tỷ lệ khai thác đội xe 1–3 xe
          </p>
        </div>

        <Button size="sm" variant="outline" className="text-xs gap-1.5">
          <Download className="w-4 h-4" />
          <span>Xuất báo cáo Excel</span>
        </Button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Card>
          <CardHeader className="p-4 pb-2 border-b">
            <CardTitle className="text-sm font-bold">Doanh Thu & Lợi Nhuận Theo Tháng (2026)</CardTitle>
          </CardHeader>
          <CardContent className="p-4 space-y-4">
            <div className="space-y-2 text-xs">
              <div className="flex justify-between items-center">
                <span>Tháng 10 (Hoàn thành):</span>
                <span className="font-mono font-bold">{formatVND(128000000)} (LN: 42.000.000 ₫)</span>
              </div>
              <div className="w-full bg-muted h-3 rounded-full overflow-hidden">
                <div className="bg-primary h-full rounded-full" style={{ width: '85%' }} />
              </div>

              <div className="flex justify-between items-center pt-2">
                <span>Tháng 11 (Kế hoạch):</span>
                <span className="font-mono font-bold text-primary">{formatVND(142500000)} (LN: 48.200.000 ₫)</span>
              </div>
              <div className="w-full bg-muted h-3 rounded-full overflow-hidden">
                <div className="bg-emerald-500 h-full rounded-full" style={{ width: '95%' }} />
              </div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="p-4 pb-2 border-b">
            <CardTitle className="text-sm font-bold">Tỷ Lệ Hoạt Động Của 3 Xe (Utilization Rate)</CardTitle>
          </CardHeader>
          <CardContent className="p-4 space-y-3 text-xs">
            <div>
              <div className="flex justify-between items-center mb-1">
                <span className="font-mono font-medium">Xe 29B-999.45 (45 chỗ):</span>
                <span className="font-bold text-foreground">88% (Rất cao)</span>
              </div>
              <div className="w-full bg-muted h-2.5 rounded-full overflow-hidden">
                <div className="bg-violet-600 h-full rounded-full" style={{ width: '88%' }} />
              </div>
            </div>

            <div>
              <div className="flex justify-between items-center mb-1">
                <span className="font-mono font-medium">Xe 29B-888.99 (35 chỗ):</span>
                <span className="font-bold text-foreground">72%</span>
              </div>
              <div className="w-full bg-muted h-2.5 rounded-full overflow-hidden">
                <div className="bg-sky-600 h-full rounded-full" style={{ width: '72%' }} />
              </div>
            </div>

            <div>
              <div className="flex justify-between items-center mb-1">
                <span className="font-mono font-medium">Xe 29B-123.45 (29 chỗ):</span>
                <span className="font-bold text-foreground">65%</span>
              </div>
              <div className="w-full bg-muted h-2.5 rounded-full overflow-hidden">
                <div className="bg-emerald-600 h-full rounded-full" style={{ width: '65%' }} />
              </div>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
};
