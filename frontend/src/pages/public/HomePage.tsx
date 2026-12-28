import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, CalendarCheck2, ClipboardCheck, IdCard, LogIn, ShieldCheck, Sparkles, Users } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { CoachIllustration } from '@/components/brand/coach-illustration';
import { OperatorCard } from '@/components/social/operator-card';
import { TripFeed } from '@/components/social/trip-feed';
import { useAuth } from '@/context/AuthContext';
import { OperatorLogo } from '@/components/social/demo-parts';
import { siteService } from '@/services/site';
import { socialService, type OperatorProfile } from '@/services/social';
import { blogService, type PublicPost } from '@/services/blog';

/*
 * Landing page. Every statement describes what the platform actually does
 * (docs/ui/FULL_UI_AUDIT.md §4: the previous amenities, vehicle models and
 * service promises were unverified and have been removed until the owner
 * approves a list). Vehicle sizes 29/35/45 come from docs/BUSINESS_ANALYSIS.md.
 */

const SERVICES = [
  { title: 'Thuê nguyên xe theo đoàn', text: 'Gửi yêu cầu với lịch trình của đoàn; nhà xe kiểm tra lịch và xác nhận.', to: '/book', cta: 'Gửi yêu cầu thuê xe' },
  { title: 'Đi chung theo tuyến', text: 'Mua ghế trên chuyến có tuyến và giờ chạy cố định, lên và xuống ở điểm dừng đã duyệt.', to: '/rides', cta: 'Tìm chuyến đi chung' },
];

const STEPS = [
  { icon: LogIn, title: 'Đăng nhập hoặc đăng ký', text: 'Tài khoản khách hàng giúp bạn gửi yêu cầu và theo dõi đơn.' },
  { icon: ClipboardCheck, title: 'Gửi yêu cầu thuê xe', text: 'Điền điểm đón, điểm đến, thời gian và số khách, hoặc nhờ trợ lý AI soạn nháp từ tin nhắn của bạn.' },
  { icon: CalendarCheck2, title: 'Nhà xe xác nhận', text: 'Nhà xe kiểm tra lịch xe, tài xế và xác nhận đơn. Đơn chỉ được chốt khi nhà xe xác nhận.' },
  { icon: Users, title: 'Theo dõi đơn', text: 'Xem trạng thái và thông tin đơn bất cứ lúc nào trong mục “Đơn thuê xe”.' },
];

const SIZES = [
  { seats: 29, text: 'Cho nhóm tối đa 29 khách.' },
  { seats: 35, text: 'Cho nhóm tối đa 35 khách.' },
  { seats: 45, text: 'Cho nhóm tối đa 45 khách.' },
];

const PRINCIPLES = [
  {
    icon: ShieldCheck,
    title: 'Không trùng lịch',
    text: 'Hệ thống chặn việc xếp cùng một xe hoặc một tài xế vào hai chuyến trùng thời gian.',
  },
  {
    icon: Sparkles,
    title: 'AI chỉ hỗ trợ',
    text: 'Trợ lý AI soạn nháp yêu cầu. Bạn kiểm tra và tự gửi; AI không tự đặt, hủy đơn hay xử lý thanh toán.',
  },
  {
    icon: ClipboardCheck,
    title: 'Trạng thái rõ ràng',
    text: 'Mỗi đơn có trạng thái do nhà xe cập nhật, hiển thị ngay trong tài khoản của bạn.',
  },
];

/** Newest Journal posts; optional content, so the block is simply absent when there is nothing to show. */
const JournalLatest: React.FC = () => {
  const [posts, setPosts] = useState<PublicPost[]>([]);
  useEffect(() => { blogService.publicPosts().then((p) => setPosts(p.slice(0, 3))).catch(() => setPosts([])); }, []);
  if (posts.length === 0) return null;
  return (
    <section aria-labelledby="journal-latest" className="space-y-3 rounded-2xl border bg-card p-5">
      <h2 id="journal-latest" className="text-base font-semibold">Từ Journal</h2>
      <ul className="space-y-3">
        {posts.map((p) => (
          <li key={p.id}>
            <Link to={`/blog/${p.id}`} className="text-sm font-medium hover:underline">{p.title}</Link>
            {p.excerpt && <p className="line-clamp-2 text-sm text-muted-foreground">{p.excerpt}</p>}
          </li>
        ))}
      </ul>
      <Link to="/blog" className="inline-block text-sm text-primary hover:underline">Xem tất cả bài viết</Link>
    </section>
  );
};

/** Demo site only: its companies and fictional members. */
const DemoDirectory: React.FC = () => {
  const [operators, setOperators] = useState<OperatorProfile[]>([]);
  useEffect(() => {
    void siteService.isDemo().then((demo) => { if (demo) socialService.operators(false).then(setOperators).catch(() => setOperators([])); });
  }, []);
  if (operators.length < 2) return null;
  return (
    <section aria-labelledby="demo-operators" className="space-y-3 rounded-2xl border bg-card p-5">
      <h2 id="demo-operators" className="text-base font-semibold">Khám phá nhà xe</h2>
      <ul className="space-y-1">
        {operators.map((o) => (
          <li key={o.slug}><Link to={`/operators/${o.slug}`} className="-mx-2 flex items-center gap-3 rounded-lg p-2 hover:bg-muted">
            <OperatorLogo operator={o} className="h-9 w-9">{null}</OperatorLogo>
            <span className="min-w-0"><span className="block truncate text-sm font-medium">{o.name}</span><span className="text-xs text-muted-foreground">{o.followerCount} người theo dõi · {o.trips.running + o.trips.upcoming} chuyến sắp và đang chạy</span></span>
          </Link></li>
        ))}
      </ul>
      <p className="flex gap-4 text-sm"><Link to="/operators" className="text-primary hover:underline">Tất cả nhà xe</Link><Link to="/members" className="text-primary hover:underline">Thành viên</Link></p>
    </section>
  );
};

export const HomePage: React.FC = () => {
  const { user, isAuthenticated } = useAuth();
  const role = user?.role?.toUpperCase();
  const isCustomer = isAuthenticated && role === 'CUSTOMER';
  const trackHref = isCustomer ? '/my-bookings' : '/login?redirect=/my-bookings';

  return (
    <div className="pb-20">
      {/* Social feed of real trips (Social Mobility), then the landing sections */}
      <div className="mx-auto grid max-w-6xl grid-cols-1 gap-6 px-4 py-8 sm:px-6 lg:grid-cols-[minmax(0,1fr)_20rem] lg:px-8">
        <section aria-labelledby="feed-title" className="min-w-0 space-y-4">
          <h2 id="feed-title" className="text-2xl font-semibold tracking-tight text-foreground">Bảng tin chuyến đi</h2>
          <TripFeed />
        </section>
        <aside aria-label="Nhà xe và bài viết" className="space-y-6">
          <OperatorCard><Button asChild size="sm" variant="outline"><Link to="/operator">Trang nhà xe</Link></Button></OperatorCard>
          <DemoDirectory />
          <JournalLatest />
        </aside>
      </div>

      {/* Hero */}
      <section className="relative overflow-hidden bg-brand-navy text-white">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top_right,rgba(56,189,248,0.18),transparent_55%)]"
        />
        <div className="relative mx-auto grid max-w-7xl items-center gap-10 px-4 py-14 sm:px-6 md:py-20 lg:grid-cols-2 lg:px-8">
          <div className="space-y-6 motion-safe:animate-in motion-safe:fade-in motion-safe:slide-in-from-bottom-2 motion-safe:duration-500">
            <p className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs font-medium text-slate-200">
              Thuê xe khách theo đoàn · 29 – 35 – 45 chỗ
            </p>
            <h1 className="text-4xl font-semibold leading-tight tracking-tight sm:text-5xl">
              Đặt xe khách cho đoàn của bạn, <span className="text-brand-sky">rõ ràng từng bước</span>
            </h1>
            <p className="max-w-xl text-base leading-relaxed text-slate-300">
              Gửi yêu cầu trực tuyến, nhà xe kiểm tra lịch và xác nhận. Theo dõi trạng thái đơn ngay trong tài khoản của bạn.
            </p>
            <div className="flex flex-col gap-3 sm:flex-row">
              <Button asChild size="lg" className="bg-white text-brand-navy hover:bg-slate-100">
                <Link to="/book">
                  Gửi yêu cầu đặt xe <ArrowRight className="ml-2 h-4 w-4" aria-hidden="true" />
                </Link>
              </Button>
              <Button asChild size="lg" variant="outline" className="border-white/30 bg-transparent text-white hover:bg-white/10 hover:text-white">
                <Link to={trackHref}>Theo dõi đơn của tôi</Link>
              </Button>
            </div>
          </div>
          <div className="relative mx-auto w-full max-w-xl motion-safe:animate-in motion-safe:fade-in motion-safe:duration-700">
            <div aria-hidden="true" className="absolute inset-x-8 bottom-2 h-10 rounded-full bg-black/30 blur-2xl" />
            <CoachIllustration className="relative" />
          </div>
        </div>
      </section>

      {/* Two services: Charter (whole vehicle) and Shared Ride (a seat on a route) */}
      <section aria-labelledby="services-title" className="mx-auto max-w-7xl px-4 pt-16 sm:px-6 lg:px-8">
        <h2 id="services-title" className="text-2xl font-semibold tracking-tight text-foreground">Hai cách đi cùng chúng tôi</h2>
        <div className="mt-6 grid gap-4 md:grid-cols-2">
          {SERVICES.map(({ title, text, to, cta }) => (
            <div key={title} className="flex flex-col justify-between gap-4 rounded-xl border bg-card p-6 shadow-xs transition-colors hover:border-primary/40">
              <div className="space-y-1.5">
                <h3 className="text-base font-semibold text-foreground">{title}</h3>
                <p className="text-sm leading-relaxed text-muted-foreground">{text}</p>
              </div>
              <Button asChild variant="outline" size="sm" className="self-start">
                <Link to={to}>{cta} <ArrowRight className="ml-1.5 h-4 w-4" aria-hidden="true" /></Link>
              </Button>
            </div>
          ))}
        </div>
      </section>

      {/* How it works */}
      <section aria-labelledby="how-title" className="mx-auto max-w-7xl px-4 pt-16 sm:px-6 lg:px-8">
        <div className="max-w-2xl space-y-2">
          <h2 id="how-title" className="text-2xl font-semibold tracking-tight text-foreground">Cách đặt xe</h2>
          <p className="text-sm text-muted-foreground">Bốn bước, đúng như quy trình nhà xe đang vận hành.</p>
        </div>
        <ol className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map(({ icon: Icon, title, text }, i) => (
            <li key={title} className="relative rounded-xl border bg-card p-5 shadow-xs">
              <div className="flex items-center gap-3">
                <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary/10 text-primary">
                  <Icon className="h-5 w-5" aria-hidden="true" />
                </span>
                <span className="text-xs font-semibold text-muted-foreground">Bước {i + 1}</span>
              </div>
              <h3 className="mt-4 text-sm font-semibold text-foreground">{title}</h3>
              <p className="mt-1.5 text-sm leading-relaxed text-muted-foreground">{text}</p>
            </li>
          ))}
        </ol>
      </section>

      {/* Vehicle sizes */}
      <section aria-labelledby="fleet-title" className="mx-auto max-w-7xl px-4 pt-16 sm:px-6 lg:px-8">
        <div className="max-w-2xl space-y-2">
          <h2 id="fleet-title" className="text-2xl font-semibold tracking-tight text-foreground">Chọn cỡ xe theo số khách</h2>
          <p className="text-sm text-muted-foreground">
            Bạn chọn cỡ xe khi gửi yêu cầu; nhà xe xếp xe cụ thể sau khi kiểm tra lịch.{' '}
            <Link to="/fleet" className="text-primary underline-offset-4 hover:underline">Xem đội xe và đánh giá</Link>.
          </p>
        </div>
        <div className="mt-8 grid gap-4 md:grid-cols-3">
          {SIZES.map(({ seats, text }) => (
            <div key={seats} className="group flex items-center justify-between gap-4 rounded-xl border bg-card p-5 shadow-xs transition-colors hover:border-primary/40">
              <div>
                <p className="text-3xl font-semibold tracking-tight text-foreground">
                  {seats}<span className="ml-1 text-base font-medium text-muted-foreground">chỗ</span>
                </p>
                <p className="mt-1 text-sm text-muted-foreground">{text}</p>
              </div>
              <Button asChild variant="outline" size="sm">
                <Link to={`/book?seats=${seats}`} aria-label={`Đặt xe ${seats} chỗ`}>Đặt xe</Link>
              </Button>
            </div>
          ))}
        </div>
      </section>

      {/* Principles */}
      <section aria-labelledby="principles-title" className="mx-auto max-w-7xl px-4 pt-16 sm:px-6 lg:px-8">
        <h2 id="principles-title" className="sr-only">Nguyên tắc vận hành</h2>
        <div className="grid gap-6 rounded-2xl border bg-slate-50 p-6 dark:bg-muted/30 sm:p-8 md:grid-cols-3">
          {PRINCIPLES.map(({ icon: Icon, title, text }) => (
            <div key={title} className="flex gap-4">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-white text-brand-teal shadow-xs ring-1 ring-border dark:bg-card">
                <Icon className="h-5 w-5" aria-hidden="true" />
              </span>
              <div>
                <h3 className="text-sm font-semibold text-foreground">{title}</h3>
                <p className="mt-1 text-sm leading-relaxed text-muted-foreground">{text}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Driver membership */}
      {(!isAuthenticated || role === 'CUSTOMER') && (
        <section className="mx-auto max-w-7xl px-4 pt-16 sm:px-6 lg:px-8">
          <div className="flex flex-col items-start justify-between gap-4 rounded-2xl border p-6 sm:flex-row sm:items-center sm:p-8">
            <div className="flex gap-4">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
                <IdCard className="h-5 w-5" aria-hidden="true" />
              </span>
              <div>
                <h2 className="text-base font-semibold text-foreground">Bạn là tài xế?</h2>
                <p className="mt-1 text-sm text-muted-foreground">
                  Gửi đơn gia nhập nhà xe từ tài khoản khách hàng. Quản trị viên xem xét và phản hồi trong tài khoản của bạn.
                </p>
              </div>
            </div>
            <Button asChild variant="outline">
              <Link to={isAuthenticated ? '/driver-application' : '/login?redirect=/driver-application'}>Đăng ký làm tài xế</Link>
            </Button>
          </div>
        </section>
      )}
    </div>
  );
};
