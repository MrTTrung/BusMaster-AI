import { describe, expect, it } from 'vitest';
import { loginPath, safeDestination } from './redirect';

describe('return path after signing in', () => {
  it('keeps the query string', () => {
    expect(loginPath({ pathname: '/admin/bookings', search: '?status=PENDING&page=2' })).toBe('/login?redirect=%2Fadmin%2Fbookings%3Fstatus%3DPENDING%26page%3D2');
    expect(safeDestination('ADMIN', '/admin/bookings?status=PENDING&page=2')).toBe('/admin/bookings?status=PENDING&page=2');
    expect(safeDestination('CUSTOMER', '/rides?from=a&to=b')).toBe('/rides?from=a&to=b');
    expect(safeDestination('CUSTOMER', '/notifications?unread=1')).toBe('/notifications?unread=1');
  });

  it.each(['//evil.example', 'https://evil.example', '/\\evil.example', 'javascript:alert(1)', '/administrator', '/admin/../driver', null])(
    'sends %s to the home of the role', (redirect) => {
      expect(safeDestination('ADMIN', redirect)).toBe('/admin/dashboard');
    });

  it('never sends a role into the area of another one', () => {
    expect(safeDestination('CUSTOMER', '/admin/users')).toBe('/');
    expect(safeDestination('DRIVER', '/admin/trips')).toBe('/driver/trips');
    expect(safeDestination('STAFF', '/driver/trips')).toBe('/admin/dashboard');
    expect(safeDestination('ADMIN', '/my-bookings')).toBe('/admin/dashboard');
    expect(safeDestination('CUSTOMER', '/my-bookings/42')).toBe('/my-bookings/42');
  });
});
