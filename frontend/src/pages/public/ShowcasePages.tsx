import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Bus, Search, UserRound, Users } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Skeleton } from '@/components/ui/skeleton';
import { ErrorState } from '@/components/ui/error-state';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Avatar, DemoTag, VehiclePicture } from '@/components/social/demo-parts';
import { TripFeed } from '@/components/social/trip-feed';
import { getErrorMessage } from '@/lib/api-client';
import { LoadState, nativeSelect, useList } from '@/components/domain/ride-parts';
import { Stars } from '@/components/domain/review-parts';
import type { PublicReview } from '@/services/reviews';
import { showcaseService, type ShowcaseDriver, type ShowcaseVehicle, type WithReviews } from '@/services/showcase';

/* Public showcase (SM-E1): approved vehicle and driver profiles only, with
 * ratings from visible reviews. No plate, no contact data. Photos wait for
 * the storage decision (SM-D3), so cards show an icon tile, never a stock image.
 * A demo company shows drawings tagged DEMO instead. */

const card = 'group block rounded-2xl border bg-card p-5 shadow-xs transition hover:-translate-y-0.5 hover:shadow-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring motion-reduce:transform-none';
const Tile = ({ icon: Icon }: { icon: React.ComponentType<{ className?: string }> }) => (
  <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary" aria-hidden><Icon className="h-6 w-6" /></div>
);
const vehicleFacts = (v: ShowcaseVehicle) => [v.vehicleType, `${v.seatCapacity} chỗ`, [v.brand, v.model].filter(Boolean).join(' '), v.manufactureYear ? `Đời ${v.manufactureYear}` : ''].filter(Boolean).join(' · ');

export const ShowcasePage: React.FC = () => {
  const [q, setQ] = useState('');
  const [seats, setSeats] = useState(0);
  const [applied, setApplied] = useState({ q: '', seats: 0 });
  const vehicles = useList(() => showcaseService.vehicles({ q: applied.q, seatsMin: applied.seats }), 'Không tải được danh sách xe.');
  const drivers = useList(() => showcaseService.drivers(), 'Không tải được danh sách tài xế.');
  const reloadVehicles = vehicles.reload, reloadDrivers = drivers.reload;
  useEffect(() => { void reloadVehicles(); }, [reloadVehicles, applied]);
  useEffect(() => { void reloadDrivers(); }, [reloadDrivers]);

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8">
      <div className="space-y-1">
        <h1 className="text-2xl font-semibold tracking-tight">Đội xe và tài xế</h1>
        <p className="text-sm text-muted-foreground">Hồ sơ đã được công ty duyệt. Điểm đánh giá đến từ khách đã hoàn thành chuyến.</p>
      </div>
      <Tabs defaultValue="vehicles">
        <TabsList><TabsTrigger value="vehicles">Xe</TabsTrigger><TabsTrigger value="drivers">Tài xế</TabsTrigger></TabsList>
        <TabsContent value="vehicles" className="space-y-4">
          <form className="flex flex-col gap-2 sm:flex-row" onSubmit={(e) => { e.preventDefault(); setApplied({ q, seats }); }}>
            <Input aria-label="Tìm xe" placeholder="Tìm theo loại xe, hãng, tiện nghi" value={q} onChange={(e) => setQ(e.target.value)} className="sm:max-w-sm" />
            <select aria-label="Số chỗ tối thiểu" className={nativeSelect} value={seats} onChange={(e) => setSeats(Number(e.target.value))}>
              <option value={0}>Mọi số chỗ</option>
              {[4, 7, 9, 16, 29, 45].map((n) => <option key={n} value={n}>Từ {n} chỗ</option>)}
            </select>
            <Button type="submit" variant="outline"><Search className="mr-1 h-4 w-4" aria-hidden />Lọc</Button>
          </form>
          <LoadState {...vehicles} onRetry={() => void reloadVehicles()}
            empty={{ icon: Bus, title: 'Chưa có xe phù hợp', description: 'Thử bỏ bớt bộ lọc.' }}>
            {(items) => (
              <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {items.map((v) => (
                  <li key={v.id}>
                    <Link to={`/fleet/vehicles/${v.id}`} className={card}>
                      {v.isDemo && <VehiclePicture type={v.vehicleType} seats={v.seatCapacity} className="mb-3 aspect-[16/7] rounded-xl" />}
                      <div className="flex items-start gap-3">
                        <Tile icon={Bus} />
                        <div className="min-w-0 space-y-1">
                          <p className="font-medium group-hover:underline">{v.headline}</p>
                          <p className="text-xs text-muted-foreground">{vehicleFacts(v)}</p>
                          <Stars value={v.ratingAvg} count={v.ratingCount} />
                        </div>
                      </div>
                      {v.amenities.length > 0 && <p className="mt-3 line-clamp-1 text-xs text-muted-foreground">{v.amenities.join(' · ')}</p>}
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </LoadState>
        </TabsContent>
        <TabsContent value="drivers">
          <LoadState {...drivers} onRetry={() => void reloadDrivers()} empty={{ icon: Users, title: 'Chưa có hồ sơ tài xế công khai' }}>
            {(items) => (
              <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {items.map((d) => (
                  <li key={d.id}>
                    <Link to={`/fleet/drivers/${d.id}`} className={card}>
                      <div className="flex items-start gap-3">
                        {d.avatar ? <Avatar id={d.avatar} label={d.displayName} className="h-12 w-12" /> : <Tile icon={UserRound} />}
                        <div className="min-w-0 space-y-1">
                          <p className="font-medium group-hover:underline">{d.displayName}</p>
                          {d.yearsExperience !== null && <p className="text-xs text-muted-foreground">{d.yearsExperience} năm kinh nghiệm</p>}
                          <Stars value={d.ratingAvg} count={d.ratingCount} />
                        </div>
                      </div>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </LoadState>
        </TabsContent>
      </Tabs>
    </div>
  );
};

function useDetail<T>(load: (id: string) => Promise<T>) {
  const { id = '' } = useParams();
  const [state, setState] = useState<{ data: T | null; error: string | null; loading: boolean }>({ data: null, error: null, loading: true });
  const loadRef = React.useRef(load);
  const fetchIt = React.useCallback(async () => {
    setState({ data: null, error: null, loading: true });
    try { setState({ data: await loadRef.current(id), error: null, loading: false }); } catch (err: unknown) {
      setState({ data: null, error: getErrorMessage(err, 'Không tìm thấy hồ sơ.'), loading: false });
    }
  }, [id]);
  useEffect(() => { void fetchIt(); }, [fetchIt]);
  return { ...state, retry: fetchIt };
}

const ReviewList = ({ reviews }: { reviews: PublicReview[] }) => (
  <section aria-labelledby="public-reviews" className="rounded-2xl border bg-card shadow-xs">
    <h2 id="public-reviews" className="border-b px-5 py-4 text-sm font-semibold">Nhận xét của khách</h2>
    {reviews.length === 0 ? <p className="px-5 py-6 text-sm text-muted-foreground">Chưa có nhận xét.</p> : (
      <ul className="divide-y">
        {reviews.map((r, i) => (
          <li key={i} className="space-y-1 px-5 py-4">
            <div className="flex items-center gap-2"><Stars value={r.rating} /><span className="text-xs text-muted-foreground">{new Date(r.createdAt).toLocaleDateString('vi-VN')}</span></div>
            {r.comment && <p className="text-sm">{r.comment}</p>}
          </li>
        ))}
      </ul>
    )}
  </section>
);

function Detail<T>({ state, children }: { state: { data: T | null; error: string | null; loading: boolean; retry: () => void }; children: (d: T) => React.ReactNode }) {
  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-8">
      <Button asChild variant="ghost" size="sm"><Link to="/fleet"><ArrowLeft className="mr-1 h-4 w-4" aria-hidden />Đội xe và tài xế</Link></Button>
      {state.error ? <ErrorState message={state.error} onRetry={() => void state.retry()} />
        : state.loading || !state.data ? <div role="status" aria-label="Đang tải" className="space-y-3"><Skeleton className="h-24 w-full" /><Skeleton className="h-40 w-full" /></div>
          : children(state.data)}
    </div>
  );
}

export const ShowcaseVehiclePage: React.FC = () => {
  const state = useDetail<WithReviews<ShowcaseVehicle>>(showcaseService.vehicle);
  return (
    <Detail state={state}>
      {(v) => (
        <>
          {v.isDemo && <VehiclePicture type={v.vehicleType} seats={v.seatCapacity} className="aspect-[16/7] rounded-2xl" />}
          <div className="flex items-start gap-4 rounded-2xl border bg-card p-6 shadow-xs">
            <Tile icon={Bus} />
            <div className="space-y-2">
              <h1 className="text-xl font-semibold tracking-tight">{v.headline}</h1>
              <p className="text-sm text-muted-foreground">{vehicleFacts(v)}</p>
              <Stars value={v.ratingAvg} count={v.ratingCount} />
              {v.description && <p className="whitespace-pre-line text-sm">{v.description}</p>}
              {v.amenities.length > 0 && (
                <ul className="flex flex-wrap gap-2" aria-label="Tiện nghi">
                  {v.amenities.map((a) => <li key={a} className="rounded-full border px-3 py-1 text-xs">{a}</li>)}
                </ul>
              )}
              <Button asChild size="sm" className="mt-2"><Link to={`/book?seats=${v.seatCapacity}`}>Thuê xe cỡ này</Link></Button>
            </div>
          </div>
          <ReviewList reviews={v.reviews} />
        </>
      )}
    </Detail>
  );
};

export const ShowcaseDriverPage: React.FC = () => {
  const state = useDetail<WithReviews<ShowcaseDriver>>(showcaseService.driver);
  return (
    <Detail state={state}>
      {(d) => (
        <>
          <div className="flex items-start gap-4 rounded-2xl border bg-card p-6 shadow-xs">
            {d.avatar ? <Avatar id={d.avatar} label={d.displayName} className="h-20 w-20" /> : <Tile icon={UserRound} />}
            <div className="space-y-2">
              <h1 className="flex flex-wrap items-center gap-2 text-xl font-semibold tracking-tight">{d.displayName}{d.isDemo && <DemoTag />}</h1>
              {d.yearsExperience !== null && <p className="text-sm text-muted-foreground">{d.yearsExperience} năm kinh nghiệm</p>}
              <Stars value={d.ratingAvg} count={d.ratingCount} />
              {d.bio && <p className="whitespace-pre-line text-sm">{d.bio}</p>}
              {d.languages.length > 0 && <p className="text-sm">Ngôn ngữ: {d.languages.join(', ')}</p>}
            </div>
          </div>
          <ReviewList reviews={d.reviews} />
          <section aria-labelledby="driver-trips" className="space-y-4">
            <h2 id="driver-trips" className="text-lg font-semibold">Chuyến của tài xế</h2>
            <TripFeed driver={d.id} />
          </section>
        </>
      )}
    </Detail>
  );
};
