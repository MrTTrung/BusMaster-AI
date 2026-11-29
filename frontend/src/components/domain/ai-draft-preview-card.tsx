import React from 'react';
import { Card, CardContent, CardFooter, CardHeader } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Sparkles, Check, X, Edit2, AlertCircle, ArrowRight } from 'lucide-react';
import { formatVND } from '@/lib/utils';

export interface AIDraftPreviewCardProps {
  intakeSource?: 'TEXT' | 'MESSAGE' | 'VOICE' | 'OCR_IMAGE';
  rawInputContent: string;
  customerName?: string;
  customerPhone?: string;
  route: {
    from: string;
    to: string;
  };
  schedule: {
    departure: string;
    returnTime?: string;
  };
  requestedVehicle: string;
  suggestedVehiclePlate: string;
  isVehicleAvailable: boolean;
  proposedPrice?: number;
  calculatedPrice: number;
  missingFields?: string[];
  onApprove: () => void;
  onReject: () => void;
  onEdit?: () => void;
  isSubmitting?: boolean;
}

export const AIDraftPreviewCard: React.FC<AIDraftPreviewCardProps> = ({
  intakeSource = 'MESSAGE',
  rawInputContent,
  customerName = 'Chưa rõ họ tên',
  customerPhone = 'Chưa có SĐT',
  route,
  schedule,
  requestedVehicle,
  suggestedVehiclePlate,
  isVehicleAvailable,
  proposedPrice,
  calculatedPrice,
  missingFields = [],
  onApprove,
  onReject,
  onEdit,
  isSubmitting = false,
}) => {
  return (
    <Card className="border-violet-300 dark:border-violet-700/60 bg-gradient-to-b from-violet-50/40 to-background dark:from-violet-950/20 dark:to-background shadow-md">
      <CardHeader className="p-4 pb-2 border-b border-violet-100 dark:border-violet-900/50 flex flex-row items-center justify-between">
        <div className="flex items-center gap-2">
          <div className="p-1.5 rounded-md bg-violet-600 text-white shadow-xs">
            <Sparkles className="w-4 h-4" />
          </div>
          <div>
            <h4 className="text-sm font-semibold text-violet-950 dark:text-violet-200">
              Bản nháp đặt xe do AI đề xuất
            </h4>
            <p className="text-xs text-muted-foreground">
              Nguồn trích xuất: {intakeSource === 'MESSAGE' ? 'Tin nhắn Zalo/SMS' : intakeSource}
            </p>
          </div>
        </div>
        <Badge variant="ai" className="text-xs">
          Chờ Admin phê duyệt
        </Badge>
      </CardHeader>

      <CardContent className="p-4 space-y-3 text-sm">
        {/* Raw text snippet */}
        <div className="p-2.5 rounded-md bg-muted/70 text-xs italic text-muted-foreground border border-border/60">
          "{rawInputContent}"
        </div>

        {/* Extracted Details Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
          <div className="space-y-1">
            <span className="text-xs text-muted-foreground">Khách hàng:</span>
            <p className="font-medium text-foreground">
              {customerName} <span className="text-muted-foreground text-xs font-normal">({customerPhone})</span>
            </p>
          </div>

          <div className="space-y-1">
            <span className="text-xs text-muted-foreground">Tuyến đường:</span>
            <p className="font-medium flex items-center gap-1.5 text-foreground">
              <span>{route.from}</span>
              <ArrowRight className="w-3.5 h-3.5 text-muted-foreground shrink-0" />
              <span>{route.to}</span>
            </p>
          </div>

          <div className="space-y-1">
            <span className="text-xs text-muted-foreground">Thời gian đón & về:</span>
            <p className="font-medium text-foreground">
              {schedule.departure} {schedule.returnTime && `— Về: ${schedule.returnTime}`}
            </p>
          </div>

          <div className="space-y-1">
            <span className="text-xs text-muted-foreground">Loại xe & Gợi ý xếp xe:</span>
            <p className="font-medium flex items-center gap-2 text-foreground">
              <span>{requestedVehicle}</span>
              <span className="font-mono text-xs px-1.5 py-0.5 rounded bg-muted border font-semibold">
                {suggestedVehiclePlate}
              </span>
              {isVehicleAvailable ? (
                <span className="text-xs text-emerald-600 font-semibold">[Xe rảnh]</span>
              ) : (
                <span className="text-xs text-rose-600 font-semibold">[Cảnh báo lịch bận]</span>
              )}
            </p>
          </div>
        </div>

        {/* Pricing comparison */}
        <div className="p-3 rounded-lg bg-card border flex items-center justify-between">
          <div>
            <span className="text-xs text-muted-foreground">Báo giá theo bảng cước:</span>
            <p className="text-base font-bold text-foreground font-tabular">{formatVND(calculatedPrice)}</p>
          </div>
          {proposedPrice && (
            <div className="text-right">
              <span className="text-xs text-muted-foreground">Khách đề xuất:</span>
              <p className="text-sm font-semibold font-tabular text-muted-foreground">{formatVND(proposedPrice)}</p>
            </div>
          )}
        </div>

        {/* Missing fields alert */}
        {missingFields.length > 0 && (
          <div className="flex items-center gap-2 text-xs text-amber-700 dark:text-amber-300 bg-amber-50 dark:bg-amber-950/40 p-2 rounded border border-amber-200">
            <AlertCircle className="w-4 h-4 shrink-0 text-amber-600" />
            <span>Thông tin còn thiếu: {missingFields.join(', ')}</span>
          </div>
        )}

        {/* Human-in-the-loop safety note */}
        <p className="text-xs text-muted-foreground text-center italic">
          AI chỉ chuẩn bị bản nháp. Chuyến đi và giá cước chỉ được xác nhận khi Quản trị viên phê duyệt.
        </p>
      </CardContent>

      <CardFooter className="p-4 pt-0 flex flex-wrap items-center justify-between gap-2">
        <Button size="sm" variant="destructive" onClick={onReject} disabled={isSubmitting} className="h-8 text-xs">
          <X className="w-3.5 h-3.5 mr-1" />
          Từ chối
        </Button>

        <div className="flex items-center gap-2 ml-auto">
          {onEdit && (
            <Button size="sm" variant="outline" onClick={onEdit} disabled={isSubmitting} className="h-8 text-xs">
              <Edit2 className="w-3.5 h-3.5 mr-1" />
              Chỉnh sửa
            </Button>
          )}
          <Button
            size="sm"
            variant="ai"
            onClick={onApprove}
            isLoading={isSubmitting}
            className="h-8 text-xs font-semibold"
          >
            <Check className="w-3.5 h-3.5 mr-1" />
            Phê duyệt & Tạo đơn
          </Button>
        </div>
      </CardFooter>
    </Card>
  );
};
