import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Bookmark, Bus, Heart, MessageCircle, Radio, Share2, SignalLow, UserRound, WifiOff } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { useToast } from '@/components/ui/toast';
import { useAuth } from '@/context/AuthContext';
import { TripStatusBadge } from '@/components/domain/ride-parts';
import { getErrorMessage } from '@/lib/api-client';
import { cn } from '@/lib/utils';
import { formatTime } from '@/services/mobility';
import { bookingLink, socialService, type GpsStatus, type TripPost } from '@/services/social';
import { DemoTag, OperatorLogo, VehiclePicture } from './demo-parts';
import { RouteDiagram } from './route-progress';

const GPS: Record<GpsStatus, { label: string; tone: 'success' | 'warning' | 'secondary'; icon: React.ComponentType<{ className?: string }> }> = {
  LIVE: { label: 'GPS đang cập nhật', tone: 'success', icon: Radio },
  STALE: { label: 'GPS tín hiệu cũ', tone: 'warning', icon: SignalLow },
  NO_SIGNAL: { label: 'Chưa có tín hiệu GPS', tone: 'secondary', icon: WifiOff },
};

export const GpsBadge: React.FC<{ post: TripPost }> = ({ post }) => {
  if (!post.gpsStatus) return null;
  const { label, tone, icon: Icon } = GPS[post.gpsStatus];
  return (
    <Badge variant={tone} className="gap-1">
      <Icon className="h-3 w-3" aria-hidden="true" />{label}
      {post.gpsStatus === 'STALE' && post.lastPositionAt ? ` · ${formatTime(post.lastPositionAt)}` : ''}
    </Badge>
  );
};

/** Share the public link: the device's share sheet when there is one, otherwise copy. */
const sharePost = async (post: TripPost): Promise<'shared' | 'copied'> => {
  const url = `${window.location.origin}/trips/${post.id}`;
  if (navigator.share) { await navigator.share({ title: post.route.name, url }); return 'shared'; }
  await navigator.clipboard.writeText(url);
  return 'copied';
};

export const PostActions: React.FC<{ post: TripPost; onChange: (post: TripPost) => void }> = ({ post, onChange }) => {
  const { isAuthenticated } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const locked = isAuthenticated && !post.interactive; // demo network: a trip of another company
  const viewer = post.viewer ?? { liked: false, saved: false, myBookingId: null };

  const flip = async (what: 'like' | 'save') => {
    if (locked) { toast('info', `Tài khoản demo của bạn thuộc nhà xe khác. Đăng nhập bằng tài khoản của ${post.operator.name} để tương tác.`); return; }
    if (!isAuthenticated) { navigate(`/login?redirect=${encodeURIComponent(`/trips/${post.id}`)}`); return; }
    setBusy(true);
    try {
      if (what === 'like') {
        const r = await socialService.like(post.id, !viewer.liked);
        onChange({ ...post, likeCount: r.count, viewer: { ...viewer, liked: r.active } });
      } else {
        const r = await socialService.save(post.id, !viewer.saved);
        onChange({ ...post, viewer: { ...viewer, saved: r.active } });
      }
    } catch (err: unknown) {
      toast('error', getErrorMessage(err, 'Thao tác không thành công.'));
    } finally { setBusy(false); }
  };
  const share = async () => {
    try {
      if (await sharePost(post) === 'copied') toast('success', 'Đã sao chép liên kết chuyến.');
    } catch (err: unknown) {
      if (!(err instanceof DOMException && err.name === 'AbortError')) toast('error', 'Không chia sẻ được liên kết.');
    }
  };

  return (
    <div className="flex items-center justify-between border-t px-2 py-1">
      <div className="flex">
        <Button variant="ghost" size="sm" disabled={busy} aria-pressed={viewer.liked} aria-label={`Thích, ${post.likeCount} lượt`} onClick={() => void flip('like')}>
          <Heart className={cn('mr-1.5 h-4 w-4', viewer.liked && 'fill-rose-600 text-rose-600')} aria-hidden="true" />{post.likeCount}
        </Button>
        <Button asChild variant="ghost" size="sm">
          <Link to={`/trips/${post.id}#comments`} aria-label={`Bình luận, ${post.commentCount} bình luận`}>
            <MessageCircle className="mr-1.5 h-4 w-4" aria-hidden="true" />{post.commentCount}
          </Link>
        </Button>
        <Button variant="ghost" size="sm" onClick={() => void share()}>
          <Share2 className="h-4 w-4 sm:mr-1.5" aria-hidden="true" /><span className="sr-only sm:not-sr-only">Chia sẻ</span>
        </Button>
      </div>
      <Button variant="ghost" size="sm" disabled={busy} aria-pressed={viewer.saved} onClick={() => void flip('save')}>
        <Bookmark className={cn('h-4 w-4 sm:mr-1.5', viewer.saved && 'fill-primary text-primary')} aria-hidden="true" />
        <span className="sr-only sm:not-sr-only">{viewer.saved ? 'Đã lưu' : 'Lưu'}</span>
      </Button>
    </div>
  );
};

/** Everything about the trip itself, shared by the feed card and the detail page. */
export const PostHeader: React.FC<{ post: TripPost; title: React.ReactNode }> = ({ post, title }) => (
  <>
    {post.status === 'IN_PROGRESS' && (
      <div className="flex flex-wrap items-center justify-between gap-2 bg-emerald-700 px-4 py-2 text-white">
        <span className="flex items-center gap-2 text-xs font-bold tracking-wide">
          <span className="h-2 w-2 rounded-full bg-white motion-safe:animate-pulse" aria-hidden="true" /> ĐANG HOẠT ĐỘNG
        </span>
        {post.operator.isDemo && <span className="rounded-full bg-amber-400 px-2 py-0.5 text-[11px] font-bold text-amber-950">HÀNH TRÌNH MÔ PHỎNG</span>}
        {post.actualStart && <span className="text-xs tabular-nums">Khởi hành {formatTime(post.actualStart)}</span>}
      </div>
    )}
    <div className="space-y-3 px-4 pt-4">
      <div className="flex items-start gap-3">
        <OperatorLogo operator={post.operator} className="h-10 w-10"><Bus className="h-5 w-5" aria-hidden="true" /></OperatorLogo>
        <div className="min-w-0 flex-1">
          <Link to={post.operator.slug ? `/operators/${post.operator.slug}` : '/operator'} className="block truncate text-sm font-semibold hover:underline">{post.operator.name}</Link>
          <p className="text-xs tabular-nums text-muted-foreground">{post.actualStart ? 'Lịch khởi hành' : 'Khởi hành'} {formatTime(post.departureTime)}</p>
        </div>
        <TripStatusBadge status={post.status} />
      </div>
      {title}
      <div className="flex flex-wrap items-center gap-2">
        {post.operator.isDemo && <DemoTag />}
        <GpsBadge post={post} />
        {post.delayMinutes ? (
          <Badge variant="outline">{post.delayMinutes > 0 ? `Trễ khoảng ${post.delayMinutes} phút` : `Sớm khoảng ${-post.delayMinutes} phút`}</Badge>
        ) : null}
        {post.seatsAvailable != null && (
          <Badge variant={post.seatsAvailable > 0 ? 'info' : 'secondary'}>{post.seatsAvailable > 0 ? `Còn ${post.seatsAvailable} ghế suốt tuyến` : 'Hết ghế suốt tuyến'}</Badge>
        )}
      </div>
      <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-muted-foreground">
        <span>
          {post.vehicle.profileId
            ? <Link to={`/fleet/vehicles/${post.vehicle.profileId}`} className="text-foreground hover:underline">{post.vehicle.headline || post.vehicle.vehicleType}</Link>
            : post.vehicle.vehicleType} · {post.vehicle.seatCapacity} chỗ
        </span>
        {post.driver && (
          <Link to={`/fleet/drivers/${post.driver.profileId}`} className="inline-flex items-center gap-1 text-foreground hover:underline">
            <UserRound className="h-3.5 w-3.5" aria-hidden="true" /> Tài xế {post.driver.displayName}
          </Link>
        )}
      </p>
    </div>
  </>
);

export const BookButton: React.FC<{ post: TripPost }> = ({ post }) => {
  const { toast } = useToast();
  if (post.viewer?.myBookingId) return <Button asChild size="sm"><Link to="/my-rides">Xem vé của tôi</Link></Button>;
  if (!post.bookingHint) return null;
  // The API answers 409 to any booking in a demo company; say so before the visitor fills a form.
  if (post.operator.isDemo) return <Button size="sm" onClick={() => toast('info', 'Đây là dữ liệu demo: không thể đặt vé hay giao dịch.')}>Đặt chỗ</Button>;
  return <Button asChild size="sm"><Link to={bookingLink(post.bookingHint)}>Đặt chỗ</Link></Button>;
};

export const TripPostCard: React.FC<{ post: TripPost; onChange: (post: TripPost) => void }> = ({ post, onChange }) => (
  <article aria-labelledby={`post-${post.id}`} className="overflow-hidden rounded-2xl border bg-card shadow-xs">
    <PostHeader post={post} title={
      <h3 id={`post-${post.id}`} className="text-lg font-semibold leading-snug tracking-tight">
        <Link to={`/trips/${post.id}`} className="hover:underline">{post.route.name}</Link>
      </h3>} />
    <div className={cn('grid gap-4 px-4 py-4', post.operator.isDemo && 'sm:grid-cols-2')}>
      <RouteDiagram post={post} />
      {post.operator.isDemo && <VehiclePicture type={post.vehicle.vehicleType} seats={post.vehicle.seatCapacity} className="order-first aspect-[16/7] self-start rounded-xl sm:order-none" />}
    </div>
    <div className="flex flex-wrap gap-2 px-4 pb-4">
      <BookButton post={post} />
      <Button asChild size="sm" variant="outline"><Link to={`/trips/${post.id}`}>Xem chi tiết</Link></Button>
    </div>
    <PostActions post={post} onChange={onChange} />
  </article>
);
