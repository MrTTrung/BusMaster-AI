import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { BookingRequestPage } from './BookingRequestPage';

vi.mock('@/context/AuthContext', () => ({ useAuth: () => ({ user: { role: 'CUSTOMER', fullName: 'Khách' }, isAuthenticated: true }) }));
vi.mock('@/services/bookings', () => ({ bookingService: {} }));
vi.mock('@/services/ai', async (importOriginal) => ({ ...(await importOriginal<typeof import('@/services/ai')>()), aiService: {} }));

afterEach(cleanup);
const seats = (url: string) => {
  render(<MemoryRouter initialEntries={[url]}><BookingRequestPage /></MemoryRouter>);
  return (screen.getByLabelText(/Số chỗ xe yêu cầu/) as HTMLInputElement).value;
};

describe('BookingRequestPage seat prefill (SM-G1)', () => {
  it('takes a valid ?seats from the home page or the fleet showcase', () => { expect(seats('/book?seats=29')).toBe('29'); });
  it('ignores an invalid value', () => { expect(seats('/book?seats=abc')).toBe(''); });
  it('ignores an out-of-range value', () => { expect(seats('/book?seats=0')).toBe(''); });
});
