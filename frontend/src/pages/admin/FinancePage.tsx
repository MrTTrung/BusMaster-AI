import React from 'react';
import { CircleDollarSign, Plus, Lock, Receipt } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
import { formatVND } from '@/lib/utils';

export const FinancePage: React.FC = () => {
  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-foreground flex items-center gap-2">
            <CircleDollarSign className="w-5 h-5 text-primary" />
            <span>Tài Chính & Doanh Thu Chuyến Đi</span>
          </h1>
          <p className="text-xs text-muted-foreground mt-0.5">
            Quản lý báo giá dự kiến, giá chốt hợp đồng, thực thu và theo dõi chi phí từng chuyến
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button size="sm" variant="outline" className="text-xs gap-1.5">
            <Receipt className="w-4 h-4" />
            <span>Ghi nhận chi phí</span>
          </Button>
          <Button size="sm" className="text-xs gap-1.5">
            <Plus className="w-4 h-4" />
            <span>Ghi nhận thanh toán</span>
          </Button>
        </div>
      </div>

      {/* Three-Tier Pricing Overview Card */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <Card className="border-sky-200 dark:border-sky-900 bg-sky-50/20">
          <CardHeader className="p-4 pb-2">
            <CardTitle className="text-xs font-semibold text-sky-800 dark:text-sky-300">
              1. BÁO GIÁ DỰ KIẾN (QUOTED)
            </CardTitle>
          </CardHeader>
          <CardContent className="p-4 pt-1">
            <p className="text-2xl font-bold font-mono font-tabular text-sky-950 dark:text-sky-100">
              {formatVND(165000000)}
            </p>
            <p className="text-[11px] text-muted-foreground mt-1">Tổng giá trị hệ thống/AI đã ước tính</p>
          </CardContent>
        </Card>

        <Card className="border-indigo-200 dark:border-indigo-900 bg-indigo-50/20">
          <CardHeader className="p-4 pb-2">
            <CardTitle className="text-xs font-semibold text-indigo-800 dark:text-indigo-300 flex items-center gap-1">
              <Lock className="w-3.5 h-3.5" />
              <span>2. GIÁ CHỐT HỢP ĐỒNG (LOCKED)</span>
            </CardTitle>
          </CardHeader>
          <CardContent className="p-4 pt-1">
            <p className="text-2xl font-bold font-mono font-tabular text-indigo-950 dark:text-indigo-100">
              {formatVND(142500000)}
            </p>
            <p className="text-[11px] text-muted-foreground mt-1">Giá trị hợp đồng thực tế Admin đã chốt</p>
          </CardContent>
        </Card>

        <Card className="border-emerald-200 dark:border-emerald-900 bg-emerald-50/20">
          <CardHeader className="p-4 pb-2">
            <CardTitle className="text-xs font-semibold text-emerald-800 dark:text-emerald-300">
              3. THỰC THU & CÔNG NỢ
            </CardTitle>
          </CardHeader>
          <CardContent className="p-4 pt-1">
            <p className="text-2xl font-bold font-mono font-tabular text-emerald-950 dark:text-emerald-100">
              {formatVND(126500000)}
            </p>
            <p className="text-[11px] font-semibold text-rose-600 mt-1">
              Còn nợ chưa thu: {formatVND(16000000)}
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Expense categories breakdown */}
      <Card>
        <CardHeader className="p-4 pb-2 border-b">
          <CardTitle className="text-sm font-bold">Cơ Cấu Chi Phí Vận Hành Đội Xe</CardTitle>
        </CardHeader>
        <CardContent className="p-4 grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs">
          <div className="p-3 rounded-lg border bg-muted/30">
            <span className="text-muted-foreground">Nhiên liệu (Dầu):</span>
            <p className="font-bold text-foreground font-tabular mt-1">{formatVND(42000000)}</p>
          </div>
          <div className="p-3 rounded-lg border bg-muted/30">
            <span className="text-muted-foreground">Phí cầu đường (BOT):</span>
            <p className="font-bold text-foreground font-tabular mt-1">{formatVND(14500000)}</p>
          </div>
          <div className="p-3 rounded-lg border bg-muted/30">
            <span className="text-muted-foreground">Lương & Công tài xế:</span>
            <p className="font-bold text-foreground font-tabular mt-1">{formatVND(25000000)}</p>
          </div>
          <div className="p-3 rounded-lg border bg-muted/30">
            <span className="text-muted-foreground">Ăn nghỉ & Bến bãi:</span>
            <p className="font-bold text-foreground font-tabular mt-1">{formatVND(6800000)}</p>
          </div>
          <div className="p-3 rounded-lg border bg-muted/30">
            <span className="text-muted-foreground">Bảo dưỡng phân bổ:</span>
            <p className="font-bold text-foreground font-tabular mt-1">{formatVND(6000000)}</p>
          </div>
          <div className="p-3 rounded-lg border bg-emerald-50 dark:bg-emerald-950/30 border-emerald-200">
            <span className="text-emerald-800 dark:text-emerald-300 font-bold">Lợi nhuận ròng:</span>
            <p className="font-bold text-emerald-600 font-tabular text-sm mt-1">{formatVND(48200000)}</p>
          </div>
        </CardContent>
      </Card>
    </div>
  );
};
