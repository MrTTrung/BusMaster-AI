import React, { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ClipboardList, Search } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { FormAlert, FormField } from '@/components/ui/form-field';
import { ContactOperator, GuestTicket, cleanPhone } from '@/components/domain/guest-booking';
import { useAuth } from '@/context/AuthContext';
import { getErrorMessage } from '@/lib/api-client';
import { PHONE_PATTERN } from '@/services/account';
import { mobilityService, type GuestBooking } from '@/services/mobility';

/**
 * Guest lookup (D-04): booking code AND phone number of a Shared Ride seat
 * booked without an account. A link may carry the code, never the phone.
 */
export const BookingLookupPage: React.FC = () => {
  const { user } = useAuth();
  const isCustomer = user?.role?.toUpperCase() === 'CUSTOMER';
  const [params] = useSearchParams();
  const [code, setCode] = useState((params.get('code') ?? '').slice(0, 20));
  const [phone, setPhone] = useState('');
  const [errors, setErrors] = useState<{ code?: string; phone?: string }>({});
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [found, setFound] = useState<GuestBooking | null>(null);

  const search = async () => {
    const problems = {
      ...(!/^[a-z0-9]{10}$/i.test(code.replace(/[\s-]/g, '')) && { code: 'Mã đặt chỗ gồm 10 chữ và số.' }),
      ...(!PHONE_PATTERN.test(cleanPhone(phone)) && { phone: 'Nhập số điện thoại đã dùng khi đặt.' }),
    };
    setErrors(problems); setError(null); setFound(null);
    if (Object.keys(problems).length) return;
    setLoading(true);
    try {
      setFound(await mobilityService.guestLookup(code.replace(/[\s-]/g, ''), cleanPhone(phone)));
    } catch (err: unknown) {
      setError(getErrorMessage(err, 'Không tra cứu được vé.'));
    } finally { setLoading(false); }
  };

  return (
    <div className="mx-auto max-w-2xl space-y-6 px-4 py-8 sm:py-14">
      <header className="space-y-2">
        <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">Tra cứu vé</h1>
        <p className="text-sm text-muted-foreground">Dành cho vé đi chung đặt không cần tài khoản. Nhập mã đặt chỗ và số điện thoại đã dùng khi đặt.</p>
      </header>

      <form className="space-y-4 rounded-2xl border bg-card p-4 shadow-xs sm:p-6" noValidate onSubmit={(e) => { e.preventDefault(); void search(); }}>
        <FormField id="lookup-code" label="Mã đặt chỗ" required error={errors.code}>
          {({ error: _e, ...c }) => <Input {...c} className="h-11 font-mono text-base uppercase tracking-wider" autoComplete="off" autoCapitalize="characters" spellCheck={false} maxLength={20} value={code} onChange={(e) => setCode(e.target.value)} />}
        </FormField>
        <FormField id="lookup-phone" label="Số điện thoại" required error={errors.phone}>
          {({ error: _e, ...c }) => <Input {...c} type="tel" inputMode="tel" className="h-11 text-base" autoComplete="tel" maxLength={20} value={phone} onChange={(e) => setPhone(e.target.value)} />}
        </FormField>
        <Button type="submit" className="h-11 w-full sm:w-auto" isLoading={loading}><Search className="mr-2 h-4 w-4" aria-hidden="true" /> Tra cứu</Button>
      </form>

      <div aria-live="polite" className="space-y-3">
        {error && <FormAlert tone="error">{error}</FormAlert>}
        {found && <GuestTicket booking={found} />}
      </div>

      <div className="space-y-3 border-t pt-5 text-sm text-muted-foreground">
        <p>Cần đổi, huỷ vé hoặc quên mã đặt chỗ? <ContactOperator /></p>
        <p>
          Đặt bằng tài khoản?{' '}
          <Link className="inline-flex items-center gap-1 font-medium text-primary hover:underline" to={isCustomer ? '/my-rides' : '/login?redirect=/my-rides'}>
            <ClipboardList className="h-3.5 w-3.5" aria-hidden="true" /> {isCustomer ? 'Xem vé của tôi' : 'Đăng nhập để xem vé và đơn'}
          </Link>
        </p>
      </div>
    </div>
  );
};
