import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Activity, Bus, ClipboardList, ExternalLink, IdCard, LayoutDashboard, LogOut, MessagesSquare, UserRound } from 'lucide-react';
import { AdminTriggerFace, DriverTriggerFace, PublicTriggerFace, adminTriggerClass, driverTriggerClass, publicTriggerClass } from './account-trigger';
import { THEME_OPTIONS } from './theme-switch';
import { THEME_LABELS, useTheme, type ThemePreference } from '@/lib/theme';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';

/**
 * Account menus. This module (and Radix menu) is loaded lazily by the layouts
 * so it stays out of the main bundle; the layouts render an identical
 * trigger while it loads (account-trigger.tsx).
 */

export interface AccountMenuProps {
  displayName: string;
  email?: string;
  role: string;
  roleLabel: string;
  initials: string;
  onLogout: () => void;
}

const Identity: React.FC<Pick<AccountMenuProps, 'displayName' | 'email' | 'roleLabel'>> = ({ displayName, email, roleLabel }) => (
  <DropdownMenuLabel>
    <p className="truncate font-medium">{displayName}</p>
    {email && email !== displayName && <p className="truncate text-xs text-muted-foreground">{email}</p>}
    {roleLabel && <p className="text-xs text-muted-foreground">{roleLabel}</p>}
  </DropdownMenuLabel>
);

/** Same three choices in every account menu; picking one keeps the menu open. */
const ThemeChoices: React.FC = () => {
  const { preference, setPreference } = useTheme();
  return (
    <>
      <p className="px-2.5 pb-1 pt-1.5 text-xs font-medium text-muted-foreground" aria-hidden="true">Giao diện</p>
      <DropdownMenuRadioGroup aria-label="Giao diện" value={preference} onValueChange={(v) => setPreference(v as ThemePreference)}>
        {THEME_OPTIONS.map(({ value, icon: Icon }) => (
          <DropdownMenuRadioItem key={value} value={value} onSelect={(event) => event.preventDefault()}>
            <Icon aria-hidden="true" /> {THEME_LABELS[value]}
          </DropdownMenuRadioItem>
        ))}
      </DropdownMenuRadioGroup>
    </>
  );
};

export const AdminAccountMenu: React.FC<AccountMenuProps> = (props) => {
  const navigate = useNavigate();
  return (
    <DropdownMenu>
      <DropdownMenuTrigger aria-label={`Tài khoản: ${props.displayName}${props.roleLabel ? ` (${props.roleLabel})` : ''}`} className={adminTriggerClass}>
        <AdminTriggerFace {...props} />
      </DropdownMenuTrigger>
      <DropdownMenuContent>
        <Identity {...props} />
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={() => navigate('/profile')}>
          <UserRound aria-hidden="true" /> Hồ sơ cá nhân
        </DropdownMenuItem>
        <DropdownMenuItem onSelect={() => window.open('/', '_blank', 'noopener,noreferrer')}>
          <ExternalLink aria-hidden="true" /> Xem web khách hàng
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <ThemeChoices />
        <DropdownMenuSeparator />
        <DropdownMenuItem tone="danger" onSelect={props.onLogout}>
          <LogOut aria-hidden="true" /> Đăng xuất
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
};

export const PublicAccountMenu: React.FC<AccountMenuProps> = (props) => {
  const navigate = useNavigate();
  const { role } = props;
  return (
    <DropdownMenu>
      <DropdownMenuTrigger aria-label="Tài khoản của tôi" className={publicTriggerClass}>
        <PublicTriggerFace displayName={props.displayName} />
      </DropdownMenuTrigger>
      <DropdownMenuContent>
        <Identity {...props} />
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={() => navigate('/profile')}>
          <UserRound aria-hidden="true" /> Hồ sơ cá nhân
        </DropdownMenuItem>
        <DropdownMenuItem onSelect={() => navigate('/me/activity')}>
          <Activity aria-hidden="true" /> Hoạt động của tôi
        </DropdownMenuItem>
        {role === 'CUSTOMER' && (
          <DropdownMenuItem onSelect={() => navigate('/my-bookings')}>
            <ClipboardList aria-hidden="true" /> Đơn thuê xe
          </DropdownMenuItem>
        )}
        {role === 'CUSTOMER' && (
          <DropdownMenuItem onSelect={() => navigate('/copilot')}>
            <MessagesSquare aria-hidden="true" /> Trợ lý AI
          </DropdownMenuItem>
        )}
        {(role === 'CUSTOMER' || role === 'DRIVER') && (
          <DropdownMenuItem onSelect={() => navigate('/my-driver-application')}>
            <IdCard aria-hidden="true" /> Đơn đăng ký tài xế
          </DropdownMenuItem>
        )}
        {(role === 'ADMIN' || role === 'STAFF') && (
          <DropdownMenuItem onSelect={() => navigate('/admin/dashboard')}>
            <LayoutDashboard aria-hidden="true" /> Trang điều hành
          </DropdownMenuItem>
        )}
        {role === 'DRIVER' && (
          <DropdownMenuItem onSelect={() => navigate('/driver/trips')}>
            <Bus aria-hidden="true" /> Chuyến được phân công
          </DropdownMenuItem>
        )}
        <DropdownMenuSeparator />
        <ThemeChoices />
        <DropdownMenuSeparator />
        <DropdownMenuItem tone="danger" onSelect={props.onLogout}>
          <LogOut aria-hidden="true" /> Đăng xuất
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
};

export const DriverAccountMenu: React.FC<AccountMenuProps> = (props) => {
  const navigate = useNavigate();
  return (
    <DropdownMenu>
      <DropdownMenuTrigger aria-label={`Tài khoản: ${props.displayName}`} className={driverTriggerClass}>
        <DriverTriggerFace initials={props.initials} />
      </DropdownMenuTrigger>
      {/* Items are at least 44px high: this menu is used by touch. */}
      <DropdownMenuContent className="w-64 max-w-[calc(100vw-2rem)] [&_[role^=menuitem]]:min-h-11">
        <Identity {...props} />
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={() => navigate('/profile')}>
          <UserRound aria-hidden="true" /> Hồ sơ của tôi
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <ThemeChoices />
        <DropdownMenuSeparator />
        <DropdownMenuItem tone="danger" onSelect={props.onLogout}>
          <LogOut aria-hidden="true" /> Đăng xuất
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
};
