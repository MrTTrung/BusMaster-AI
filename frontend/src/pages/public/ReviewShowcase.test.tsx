import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { MyReviewsPage } from './MyReviewsPage';
import { ShowcasePage } from './ShowcasePages';
import { reviewService, type EligibleTrip } from '@/services/reviews';
import { showcaseService } from '@/services/showcase';

const toast = vi.fn();
vi.mock('@/components/ui/toast', () => ({ useToast: () => ({ toast }) }));
vi.mock('@/services/reviews', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/services/reviews')>()),
  reviewService: { eligible: vi.fn(), mine: vi.fn(), create: vi.fn() },
}));
vi.mock('@/services/showcase', () => ({ showcaseService: { vehicles: vi.fn(), drivers: vi.fn() } }));

const reviews = vi.mocked(reviewService);
const showcase = vi.mocked(showcaseService);
const trip: EligibleTrip = { source: 'ride', sourceId: 'b1', title: 'Đà Nẵng → Hội An', completedAt: '2026-12-20T10:00:00Z', vehicleReviewed: false, driverReviewed: true };

beforeEach(() => { vi.clearAllMocks(); });
afterEach(cleanup);

describe('MyReviewsPage', () => {
  it('reviews only what is not yet reviewed and blocks contact data', async () => {
    reviews.eligible.mockResolvedValue([trip]);
    reviews.mine.mockResolvedValue([]);
    reviews.create.mockResolvedValue({} as never);
    render(<MemoryRouter><MyReviewsPage /></MemoryRouter>);
    expect(await screen.findByText('Đà Nẵng → Hội An')).toBeTruthy();
    expect(screen.getByText('Đã đánh giá tài xế')).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Đánh giá tài xế' })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Đánh giá xe' }));
    const send = screen.getByRole('button', { name: 'Gửi đánh giá' }) as HTMLButtonElement;
    expect(send.disabled).toBe(true); // no star yet
    fireEvent.click(screen.getByRole('radio', { name: '4 sao' }));
    fireEvent.change(screen.getByLabelText('Nhận xét (không bắt buộc)'), { target: { value: 'Gọi 0905 123 456' } });
    expect(send.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText('Nhận xét (không bắt buộc)'), { target: { value: 'Xe sạch' } });
    fireEvent.click(send);
    await vi.waitFor(() => expect(reviews.create).toHaveBeenCalledWith(trip, 'VEHICLE', 4, 'Xe sạch'));
  });

  it('shows an error state when loading fails', async () => {
    reviews.eligible.mockRejectedValue(new Error('down'));
    reviews.mine.mockResolvedValue([]);
    render(<MemoryRouter><MyReviewsPage /></MemoryRouter>);
    expect(await screen.findByRole('button', { name: /thử lại/i })).toBeTruthy();
  });
});

describe('ShowcasePage', () => {
  it('lists approved vehicles with ratings and applies filters', async () => {
    showcase.vehicles.mockResolvedValue([{ id: 'p1', headline: 'Limousine 9 chỗ', description: null, amenities: ['Wi-Fi'], vehicleType: 'Limousine',
      seatCapacity: 9, brand: 'Ford', model: 'Transit', manufactureYear: 2022, ratingAvg: 4.5, ratingCount: 2, isDemo: false }]);
    showcase.drivers.mockResolvedValue([]);
    render(<MemoryRouter><ShowcasePage /></MemoryRouter>);
    expect(await screen.findByText('Limousine 9 chỗ')).toBeTruthy();
    expect(screen.getByLabelText('4.5 trên 5 sao, 2 đánh giá')).toBeTruthy();
    expect(screen.getByRole('link', { name: /Limousine 9 chỗ/ }).getAttribute('href')).toBe('/fleet/vehicles/p1');
    fireEvent.change(screen.getByLabelText('Số chỗ tối thiểu'), { target: { value: '16' } });
    fireEvent.click(screen.getByRole('button', { name: /Lọc/ }));
    await vi.waitFor(() => expect(showcase.vehicles).toHaveBeenLastCalledWith({ q: '', seatsMin: 16 }));
  });
});
