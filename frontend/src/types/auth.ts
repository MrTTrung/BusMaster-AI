export interface AuthUser {
  id: string;
  fullName: string;
  email: string;
  phone?: string | null;
  role: string;
  isActive: boolean;
  createdAt: string;
  updatedAt: string;
}

export interface LoginResponse {
  accessToken: string;
  tokenType: string;
  expiresIn: number;
  user: AuthUser;
}

export interface AuthUserWire {
  id: string;
  full_name: string;
  email: string;
  phone?: string | null;
  role: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface LoginResponseWire {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: AuthUserWire;
}

export const mapAuthUser = (wire: AuthUserWire): AuthUser => ({
  id: wire.id,
  fullName: wire.full_name,
  email: wire.email,
  phone: wire.phone,
  role: wire.role,
  isActive: wire.is_active,
  createdAt: wire.created_at,
  updatedAt: wire.updated_at,
});

export const mapLoginResponse = (wire: LoginResponseWire): LoginResponse => ({
  accessToken: wire.access_token,
  tokenType: wire.token_type,
  expiresIn: wire.expires_in,
  user: mapAuthUser(wire.user),
});
