import React, { useEffect, useState } from 'react';
import { FlaskConical, Pause, Play } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';
import type { Author, PostOperator } from '@/services/social';

/*
 * DEMO presentation (docs/enterprise/SOCIAL_DEMO.md). The pictures are drawings in
 * public/demo/ and are used only for companies the API marks as demo, always with a
 * DEMO tag. A real company keeps the neutral icon: real photos wait for Q-04, and an
 * illustration never stands in for one (SM-04).
 */

const BASE = '/demo';

/** Short introduction of each demo company, shown on its page. */
const INTRO: Record<string, { area: string; text: string }> = {
  'demo-busmaster': { area: 'Thái Nguyên · Hà Nội · Hải Phòng · Quảng Ninh', text: 'Đi chung mỗi ngày từ Thái Nguyên: về Hà Nội, ra sân bay, xuống biển.' },
  'demo-may-tra': { area: 'Thái Nguyên · Hà Nội · Bắc Giang', text: 'Những chuyến sớm từ vùng chè, dành cho sinh viên và người đi làm xa.' },
  'demo-sen-do': { area: 'Hà Nội · Hải Phòng · Bắc Ninh', text: 'Xe chạy đều cả ngày từ Hà Nội, điểm đón dễ tìm, lịch rõ ràng.' },
  'demo-song-ngoc': { area: 'Quảng Ninh · Hà Nội · Hải Phòng', text: 'Limousine tuyến biển: ít ghế, rộng chân, yên tĩnh.' },
  'demo-lua-vang': { area: 'Bắc Ninh · Bắc Giang · Hà Nội', text: 'Bạn đồng hành của người đi làm mỗi ngày, ưu tiên đúng giờ.' },
  'demo-canh-buom': { area: 'Hải Phòng · Hà Nội · Ninh Bình', text: 'Từ phố cảng đi khắp đồng bằng, hợp với gia đình và nhóm bạn.' },
  'demo-nui-cuc': { area: 'Ninh Bình · Hà Nội · Nam Định', text: 'Những chuyến cuối tuần thong thả về miền non nước.' },
};
export const operatorIntro = (slug: string | null | undefined) => (slug ? INTRO[slug] ?? null : null);

export const DemoTag: React.FC<{ className?: string }> = ({ className }) => (
  <span className={cn('inline-flex items-center gap-1 rounded-full bg-amber-400 px-2 py-0.5 text-[11px] font-bold text-amber-950', className)}>
    <FlaskConical className="h-3 w-3" aria-hidden="true" />DEMO
  </span>
);

const Picture: React.FC<{ src: string; className: string }> = ({ src, className }) => (
  <img src={src} alt="" loading="lazy" decoding="async" className={className} />
);

/** Logo of a demo company known to the picture set, otherwise the neutral mark passed as children. */
export const OperatorLogo: React.FC<{ operator: PostOperator; className?: string; children: React.ReactNode }> = ({ operator, className, children }) =>
  operator.isDemo && operatorIntro(operator.slug)
    ? <Picture src={`${BASE}/operators/${operator.slug}-logo.svg`} className={cn('shrink-0 rounded-full object-cover', className)} />
    : <span className={cn('flex shrink-0 items-center justify-center rounded-full bg-brand-navy text-white', className)}>{children}</span>;

export const OperatorCover: React.FC<{ slug: string | null }> = ({ slug }) =>
  operatorIntro(slug) ? <Picture src={`${BASE}/operators/${slug}-cover.svg`} className="aspect-[8/3] w-full object-cover" /> : null;

const vehicleFile = (type: string, seats: number) => (/limousine/i.test(type) ? 'limousine-9' : seats > 30 ? '45' : seats > 16 ? '29' : '16');
export const VehiclePicture: React.FC<{ type: string; seats: number; className?: string }> = ({ type, seats, className }) => (
  <Picture src={`${BASE}/vehicles/${vehicleFile(type, seats)}.svg`} className={cn('w-full object-cover', className)} />
);

export const Avatar: React.FC<{ id: string | null | undefined; label: string; className?: string }> = ({ id, label, className = 'h-9 w-9' }) =>
  id && /^\d{2}$/.test(id)
    ? <Picture src={`${BASE}/avatars/${id}.svg`} className={cn('shrink-0 rounded-full object-cover', className)} />
    : <span aria-hidden="true" className={cn('flex shrink-0 items-center justify-center rounded-full bg-muted text-xs font-semibold text-muted-foreground', className)}>{label.replace(/[^\p{L}]/gu, '').slice(0, 1).toUpperCase() || '?'}</span>;
export const AuthorAvatar: React.FC<{ author: Author }> = ({ author }) => <Avatar id={author.avatar} label={author.label} />;

/** `id` picks one of three colourings, so that a list does not repeat one picture. */
const tint = (id: string) => ['', '-2', '-3'][[...id].reduce((n, c) => n + c.charCodeAt(0), 0) % 3];
export const JournalPicture: React.FC<{ id: string; category: string | null | undefined; className?: string }> = ({ id, category, className }) => (
  <Picture src={`${BASE}/journal/${category?.startsWith('An toàn') ? 'safety' : category?.startsWith('Chuyện') ? 'story' : category?.startsWith('Tin') ? 'news' : 'tips'}${tint(id)}.svg`} className={cn('w-full object-cover', className)} />
);

export const SIMULATION_STEP_MS = 2_500;

/**
 * DEMO SIMULATION: steps a marker along the schematic route in this browser only.
 * It reads no position, sends nothing and is off until the visitor starts it.
 */
export function useSimulation(steps: number) {
  const [step, setStep] = useState<number | null>(null);
  const running = step !== null;
  useEffect(() => {
    if (!running) return undefined;
    const timer = window.setInterval(() => setStep((s) => (s === null ? null : (s + 1) % steps)), SIMULATION_STEP_MS);
    return () => window.clearInterval(timer);
  }, [running, steps]);
  return { step, running, toggle: () => setStep((s) => (s === null ? 0 : null)) };
}

export const SimulationBar: React.FC<{ running: boolean; onToggle: () => void }> = ({ running, onToggle }) => (
  <div className="flex flex-wrap items-center gap-3 rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-100">
    <div className="min-w-0 flex-1">
      <p className="font-bold">DEMO SIMULATION</p>
      <p className="text-xs">Hành trình mô phỏng, không phải GPS và không phải vị trí của xe hay tài xế thật.</p>
    </div>
    <Button size="sm" variant="outline" aria-pressed={running} onClick={onToggle}>
      {running ? <Pause className="mr-1.5 h-4 w-4" aria-hidden="true" /> : <Play className="mr-1.5 h-4 w-4" aria-hidden="true" />}
      {running ? 'Tắt mô phỏng' : 'Bật mô phỏng'}
    </Button>
  </div>
);
