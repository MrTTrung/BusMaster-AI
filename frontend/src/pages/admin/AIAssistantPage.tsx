import React, { useState } from 'react';
import { Sparkles, MessageSquare, Bot } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
import { AIDraftPreviewCard } from '@/components/domain/ai-draft-preview-card';

export const AIAssistantPage: React.FC = () => {
  const [inputText, setInputText] = useState(
    'Ngày 5/11 có khách thuê xe 45 chỗ đi Hà Nội, đón ở Thái Nguyên lúc 6 giờ sáng, về lúc 18 giờ, giá dự kiến 7 triệu.'
  );
  const [showDraft, setShowDraft] = useState(true);

  const quickQuestions = [
    'Hôm nay có những xe nào đang chạy?',
    'Ngày mai xe 45 chỗ có trống không?',
    'Doanh thu tháng này là bao nhiêu?',
    'Có chuyến nào khách chưa thanh toán đủ không?',
    'Xe nào sắp đến hạn đăng kiểm hoặc bảo dưỡng?',
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-foreground flex items-center gap-2">
            <Sparkles className="w-5 h-5 text-violet-600" />
            <span>Trợ Lý Thông Minh AI Assistant</span>
          </h1>
          <p className="text-xs text-muted-foreground mt-0.5">
            Trích xuất tự động đơn đặt xe từ tin nhắn Zalo, gợi ý xếp xe và giải đáp nhanh dữ liệu điều hành
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: AI Intake Input & Quick Q&A (5 cols) */}
        <div className="lg:col-span-5 space-y-4">
          <Card className="border-violet-200 dark:border-violet-900 shadow-xs">
            <CardHeader className="p-4 pb-2">
              <CardTitle className="text-sm font-bold flex items-center gap-2 text-violet-950 dark:text-violet-200">
                <MessageSquare className="w-4 h-4 text-violet-600" />
                <span>Nhập tin nhắn khách hàng (Zalo/SMS)</span>
              </CardTitle>
            </CardHeader>
            <CardContent className="p-4 pt-1 space-y-3">
              <textarea
                rows={4}
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                placeholder="Dán nội dung tin nhắn hoặc ghi chú đặt xe vào đây..."
                className="w-full text-xs p-3 rounded-lg border bg-background resize-none focus:outline-none focus:ring-2 focus:ring-violet-500"
              />
              <Button
                variant="ai"
                onClick={() => setShowDraft(true)}
                className="w-full text-xs font-semibold gap-1.5"
              >
                <Sparkles className="w-3.5 h-3.5" />
                <span>AI Phân Tích & Tạo Bản Nháp</span>
              </Button>
            </CardContent>
          </Card>

          {/* Quick Questions Chips */}
          <Card>
            <CardHeader className="p-4 pb-2">
              <CardTitle className="text-xs font-semibold text-muted-foreground">
                Câu hỏi điều hành nhanh
              </CardTitle>
            </CardHeader>
            <CardContent className="p-4 pt-1 space-y-1.5">
              {quickQuestions.map((q, i) => (
                <button
                  key={i}
                  onClick={() => alert(`AI đang tra cứu dữ liệu: "${q}"`)}
                  className="w-full text-left p-2 rounded-md hover:bg-muted text-xs text-foreground flex items-center justify-between transition-colors border border-transparent hover:border-border"
                >
                  <span>{q}</span>
                  <Bot className="w-3.5 h-3.5 text-muted-foreground" />
                </button>
              ))}
            </CardContent>
          </Card>
        </div>

        {/* Right: AI Draft Preview & Approval Gate (7 cols) */}
        <div className="lg:col-span-7 space-y-4">
          {showDraft ? (
            <AIDraftPreviewCard
              intakeSource="MESSAGE"
              rawInputContent={inputText}
              customerName="Đoàn khách gia đình"
              customerPhone="Chưa có SĐT (Cần bổ sung)"
              route={{
                from: 'Thái Nguyên (Đón 06:00)',
                to: 'Hà Nội',
              }}
              schedule={{
                departure: '05/11/2026 06:00',
                returnTime: '05/11/2026 18:00',
              }}
              requestedVehicle="Xe 45 chỗ"
              suggestedVehiclePlate="29B-999.45"
              isVehicleAvailable={true}
              proposedPrice={7000000}
              calculatedPrice={7200000}
              missingFields={['Số điện thoại khách hàng', 'Điểm đón chính xác']}
              onApprove={() => alert('Đã phê duyệt thành công! Bản nháp đã được chuyển thành Đơn đặt xe chính thức.')}
              onReject={() => setShowDraft(false)}
              onEdit={() => alert('Mở modal chỉnh sửa các trường trích xuất.')}
            />
          ) : (
            <Card className="p-12 text-center text-muted-foreground text-xs border-dashed">
              <Sparkles className="w-8 h-8 text-violet-400 mx-auto mb-2 opacity-50" />
              <p>Chưa có bản nháp nào được tạo. Hãy nhập nội dung tin nhắn bên trái để AI trích xuất.</p>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
};
