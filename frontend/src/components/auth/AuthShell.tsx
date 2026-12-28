import * as React from 'react';
import { Link } from 'react-router-dom';
import { Bus, CalendarCheck2, ClipboardList, IdCard } from 'lucide-react';
import { CoachIllustration } from '@/components/brand/coach-illustration';
import { FadeIn, MotionScope } from '@/components/motion/motion';
import { ThemeSwitch } from '@/components/layout/theme-switch';
import { DemoBanner } from '@/components/layout/DemoBanner';

/**
 * Two-column layout shared by /login and /register (TASK 22).
 * Left: brand panel (navy, coach illustration, what an account is for —
 * only features that exist). Right: the form. Below `lg` the brand panel
 * collapses into a compact header so the form is reached at once.
 */

const POINTS = [
  { icon: CalendarCheck2, title: 'Gửi yêu cầu thuê xe', text: 'Xe 29 – 35 – 45 chỗ; nhà xe kiểm tra lịch và liên hệ xác nhận.' },
  { icon: ClipboardList, title: 'Theo dõi đơn của bạn', text: 'Xem trạng thái các yêu cầu đã gửi bằng tài khoản.' },
  { icon: IdCard, title: 'Đăng ký làm tài xế', text: 'Gửi hồ sơ gia nhập nhà xe; quản trị viên xét duyệt.' },
];

const BrandMark: React.FC<{ inverted?: boolean }> = ({ inverted }) => (
  <Link to="/" className="inline-flex items-center gap-2.5 rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-sky focus-visible:ring-offset-2">
    <span className={inverted
      ? 'flex h-9 w-9 items-center justify-center rounded-xl bg-white/10 ring-1 ring-white/20'
      : 'flex h-9 w-9 items-center justify-center rounded-xl bg-brand-navy text-white'}>
      <Bus className="h-5 w-5" aria-hidden="true" />
    </span>
    <span className={inverted ? 'font-bold tracking-tight text-white' : 'font-bold tracking-tight text-foreground'}>AI SMART BUS</span>
  </Link>
);

export interface AuthShellProps {
  title: string;
  description?: React.ReactNode;
  children: React.ReactNode;
  footer?: React.ReactNode;
}

export const AuthShell: React.FC<AuthShellProps> = ({ title, description, children, footer }) => (
  <MotionScope>
    <DemoBanner checkPublicSite />
    <div className="min-h-screen bg-background lg:grid lg:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)]">
      {/* Brand panel (desktop) */}
      <aside className="relative hidden overflow-hidden bg-brand-navy text-white lg:flex lg:flex-col lg:justify-between lg:p-12 xl:p-16">
        <div aria-hidden="true" className="pointer-events-none absolute -right-40 -top-40 h-[28rem] w-[28rem] rounded-full bg-brand-blue/20 blur-3xl" />
        <div className="relative"><BrandMark inverted /></div>
        <div className="relative space-y-8">
          <FadeIn>
            <h2 className="max-w-md text-3xl font-semibold leading-tight tracking-tight xl:text-4xl">
              Thuê xe du lịch đời mới, đặt dễ và theo dõi rõ ràng.
            </h2>
          </FadeIn>
          <FadeIn delay={0.08}>
            <CoachIllustration className="max-w-xl" surface="#102A43" />
          </FadeIn>
          <ul className="grid max-w-xl gap-4 xl:grid-cols-3">
            {POINTS.map(({ icon: Icon, title: t, text }) => (
              <li key={t} className="space-y-1.5">
                <Icon className="h-5 w-5 text-brand-sky" aria-hidden="true" />
                <p className="text-sm font-semibold">{t}</p>
                <p className="text-xs leading-relaxed text-slate-300">{text}</p>
              </li>
            ))}
          </ul>
        </div>
        <p className="relative text-xs text-slate-300">© {new Date().getFullYear()} AI Smart Bus</p>
      </aside>

      {/* Form panel */}
      <main className="flex min-h-screen flex-col px-5 py-8 sm:px-8 lg:min-h-0 lg:justify-center lg:px-12">
        <div className="mx-auto w-full max-w-md lg:hidden"><BrandMark /></div>
        <FadeIn className="mx-auto mt-8 w-full max-w-md lg:mt-0">
          <div className="rounded-2xl border bg-card p-6 shadow-sm sm:p-8">
            <div className="mb-6 space-y-1.5">
              <h1 className="text-2xl font-semibold tracking-tight text-foreground">{title}</h1>
              {description && <p className="text-sm text-muted-foreground">{description}</p>}
            </div>
            {children}
          </div>
          {footer && <div className="mt-6 text-center text-sm text-muted-foreground">{footer}</div>}
          <div className="mt-6 flex justify-center"><ThemeSwitch /></div>
        </FadeIn>
      </main>
    </div>
  </MotionScope>
);
