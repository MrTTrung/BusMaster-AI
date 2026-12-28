import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, expect, it } from 'vitest';
import { BookingOperationalBadge, BookingStatusBadge } from './booking-status-badge';
import { RideBookingStatusBadge, TripStatusBadge } from './ride-parts';
import { VehicleStatusBadge } from './vehicle-status-badge';

afterEach(cleanup);

// One meaning per colour (docs/frontend-redesign/03 §2.3): running never looks different between screens.
it.each([
  ['charter booking in trip', <BookingOperationalBadge status="IN_TRIP" />, 'active'],
  ['vehicle in trip', <VehicleStatusBadge status="IN_TRIP" />, 'active'],
  ['shared ride in progress', <TripStatusBadge status="IN_PROGRESS" />, 'active'],
  ['ticket boarded', <RideBookingStatusBadge status="BOARDED" />, 'active'],
  ['charter booking confirmed', <BookingStatusBadge status="CONFIRMED" />, 'active'],
  ['charter booking completed', <BookingStatusBadge status="COMPLETED" />, 'success'],
  ['shared ride completed', <TripStatusBadge status="COMPLETED" />, 'success'],
  ['charter booking cancelled', <BookingStatusBadge status="CANCELLED" />, 'danger'],
  ['ticket cancelled', <RideBookingStatusBadge status="CANCELLED" />, 'danger'],
  ['no show', <RideBookingStatusBadge status="NO_SHOW" />, 'warning'],
])('%s uses the %s tone', (_name, badge, tone) => {
  const { container } = render(badge);
  expect((container.firstElementChild as HTMLElement).className).toContain(`bg-${tone}-subtle`);
});

it('shows an unknown stored status as plain text', () => {
  render(<BookingStatusBadge status="LEGACY" />);
  expect(screen.getByText('LEGACY').className).not.toContain('subtle');
});
