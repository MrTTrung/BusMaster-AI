import React from 'react';
import { ChevronDown, UserRound } from 'lucide-react';

/** Static trigger faces shared by the lazy account menus and their loading fallback. */
export const adminTriggerClass =
  'flex items-center gap-2 rounded-lg py-1 pl-1 pr-1 md:pr-2 hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring';
export const publicTriggerClass =
  'flex items-center gap-1.5 rounded-lg border px-2 py-1.5 text-sm hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring';
// On the driver header's navy band, which looks the same in both themes.
export const driverTriggerClass =
  'flex h-11 shrink-0 items-center gap-1.5 rounded-lg px-1.5 text-white transition-colors hover:bg-white/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white';

export const DriverTriggerFace: React.FC<{ initials: string }> = ({ initials }) => (
  <>
    <span aria-hidden="true" className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-white/15 text-sm font-semibold">
      {initials || <UserRound className="h-5 w-5" />}
    </span>
    <ChevronDown className="h-4 w-4" aria-hidden="true" />
  </>
);

export const AdminTriggerFace: React.FC<{ displayName: string; roleLabel: string; initials: string }> = ({ displayName, roleLabel, initials }) => (
  <>
    <span aria-hidden="true" className="h-8 w-8 shrink-0 rounded-full bg-primary/10 text-primary flex items-center justify-center font-semibold text-xs">
      {initials}
    </span>
    <span className="hidden md:block text-left leading-tight" aria-hidden="true">
      <span className="block max-w-[12rem] truncate text-sm font-medium">{displayName}</span>
      {roleLabel && <span className="block text-xs text-muted-foreground">{roleLabel}</span>}
    </span>
    <ChevronDown className="hidden md:block h-4 w-4 text-muted-foreground" aria-hidden="true" />
  </>
);

export const PublicTriggerFace: React.FC<{ displayName: string }> = ({ displayName }) => (
  <>
    <UserRound className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
    <span className="hidden md:inline max-w-[10rem] truncate" aria-hidden="true">{displayName}</span>
    <ChevronDown className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
  </>
);
