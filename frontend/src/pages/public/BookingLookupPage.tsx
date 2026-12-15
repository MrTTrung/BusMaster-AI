import React, { useState } from 'react';
import { Card, CardContent } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Search } from 'lucide-react';

export const BookingLookupPage: React.FC = () => {
  const [phone, setPhone] = useState('');
  const [code, setCode] = useState('');
  const [hasSearched, setHasSearched] = useState(false);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setHasSearched(true);
  };

  return (
    <div className="max-w-2xl mx-auto py-12 px-4 space-y-8">
      <div className="text-center space-y-2">
        <h1 className="text-2xl sm:text-3xl font-extrabold text-foreground">Tra cứu đơn</h1>
        <p className="text-sm text-muted-foreground">
          Tra cứu cho khách chưa có API và hệ thống chưa cấp mã đơn.
        </p>
      </div>

      <Card>
        <CardContent className="pt-6">
          <form onSubmit={handleSearch} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="space-y-1">
                <label htmlFor="f-bookinglookup-1" className="text-xs font-medium text-foreground">Số điện thoại</label>
                <Input id="f-bookinglookup-1"
                  required
                  placeholder="Số điện thoại"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <label htmlFor="f-bookinglookup-2" className="text-xs font-medium text-foreground">Mã đơn, nếu đã có</label>
                <Input id="f-bookinglookup-2"
                  placeholder="Chưa được cấp"
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                />
              </div>
            </div>
            <Button type="submit" className="w-full">
              <Search className="w-4 h-4 mr-2" />
              Tra cứu đơn
            </Button>
          </form>
        </CardContent>
      </Card>

      {hasSearched && (
        <Card>
          <CardContent className="p-6 text-sm text-muted-foreground">
            Không có kết quả vì backend chưa có tra cứu khách. Số {phone || 'đã nhập'} không được đối chiếu với dữ liệu giả.
          </CardContent>
        </Card>
      )}
    </div>
  );
};
