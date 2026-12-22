import { apiClient } from '@/lib/api-client';

// Account self-service (TASK 21). The backend always assigns the CUSTOMER role
// on registration; no role is ever sent from here.

export const PASSWORD_MIN_LENGTH = 8;
export const PASSWORD_MAX_BYTES = 72;
// Same formats the backend accepts: 0xxxxxxxxx(x) or +84xxxxxxxxx(x).
export const PHONE_PATTERN = /^(0\d{9,10}|\+84\d{9,10})$/;

export const normalizePhoneInput = (value: string): string => value.replace(/[\s.\-()]/g, '');

export const passwordProblem = (value: string): string | null => {
  if (!value.trim()) return 'Vui lòng nhập mật khẩu';
  if (value.length < PASSWORD_MIN_LENGTH) return `Mật khẩu tối thiểu ${PASSWORD_MIN_LENGTH} ký tự`;
  if (new TextEncoder().encode(value).length > PASSWORD_MAX_BYTES) return 'Mật khẩu quá dài';
  return null;
};

export interface RegisterInput {
  fullName: string;
  email: string;
  phone: string;
  password: string;
}

export interface MyProfile {
  id: string;
  fullName: string;
  email: string;
  phone: string | null;
  role: string;
  isActive: boolean;
  createdAt: string;
  customerId: string | null;
}

interface MyProfileWire {
  id: string;
  full_name: string;
  email: string;
  phone: string | null;
  role: string;
  is_active: boolean;
  created_at: string;
  customer_id: string | null;
}

const mapProfile = (w: MyProfileWire): MyProfile => ({
  id: w.id,
  fullName: w.full_name,
  email: w.email,
  phone: w.phone ?? null,
  role: w.role,
  isActive: w.is_active,
  createdAt: w.created_at,
  customerId: w.customer_id ?? null,
});

export const accountService = {
  async register(input: RegisterInput): Promise<void> {
    await apiClient.post(
      '/api/v1/auth/register',
      {
        full_name: input.fullName.trim(),
        email: input.email.trim(),
        phone: normalizePhoneInput(input.phone),
        password: input.password,
      },
      { auth: false },
    );
  },

  async getMyProfile(): Promise<MyProfile> {
    return mapProfile(await apiClient.get<MyProfileWire>('/api/v1/customers/me'));
  },

  async updateMyProfile(input: { fullName?: string; phone?: string }): Promise<MyProfile> {
    const body: Record<string, string> = {};
    if (input.fullName !== undefined) body.full_name = input.fullName.trim();
    if (input.phone !== undefined) body.phone = normalizePhoneInput(input.phone);
    return mapProfile(await apiClient.patch<MyProfileWire>('/api/v1/customers/me', body));
  },

  async changePassword(currentPassword: string, newPassword: string): Promise<void> {
    await apiClient.post('/api/v1/auth/change-password', {
      current_password: currentPassword,
      new_password: newPassword,
    });
  },
};
