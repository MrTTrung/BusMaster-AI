import { useId } from 'react';
import { cn } from '@/lib/utils';

/**
 * Brand illustration of a modern coach (TASK 22). Pure SVG, no image request
 * and no 3D runtime; depth comes from gradients and a ground shadow. Used only
 * on the visual side of the auth shell. Replace with licensed photography when
 * the company supplies it (see docs/ui/TASK_22_DESIGN_SYSTEM.md).
 *
 * `surface` must match the colour behind the coach so the wheel arches read
 * as cut-outs.
 */
export function CoachIllustration({ className, surface = '#102A43' }: { className?: string; surface?: string }) {
  const uid = useId().replace(/:/g, '');
  const body = `body-${uid}`;
  const glass = `glass-${uid}`;
  const shine = `shine-${uid}`;
  return (
    <svg viewBox="0 0 640 300" className={cn('h-auto w-full', className)} role="img" aria-label="Xe khách AI Smart Bus">
      <defs>
        <linearGradient id={body} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#FFFFFF" />
          <stop offset="0.55" stopColor="#E9EEF5" />
          <stop offset="1" stopColor="#C3CEDC" />
        </linearGradient>
        <linearGradient id={glass} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#0B1F33" />
          <stop offset="1" stopColor="#1F4A73" />
        </linearGradient>
        <linearGradient id={shine} x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#FFFFFF" stopOpacity="0" />
          <stop offset="0.5" stopColor="#FFFFFF" stopOpacity="0.16" />
          <stop offset="1" stopColor="#FFFFFF" stopOpacity="0" />
        </linearGradient>
      </defs>

      {/* road */}
      <rect x="0" y="268" width="640" height="2" fill="#FFFFFF" opacity="0.12" />
      {[20, 120, 220, 320, 420, 520].map((x) => (
        <rect key={x} x={x} y="284" width="56" height="3" rx="1.5" fill="#38BDF8" opacity="0.35" />
      ))}

      {/* ground shadow */}
      <ellipse cx="326" cy="266" rx="282" ry="9" fill="#000000" opacity="0.35" />

      {/* body */}
      <path
        d="M60 70H540C565 70 582 82 590 104L606 168C609 180 610 190 610 200V222C610 233 601 240 590 240H60C49 240 40 231 40 220V90C40 79 49 70 60 70Z"
        fill={`url(#${body})`}
      />
      <rect x="64" y="72" width="470" height="5" rx="2.5" fill="#FFFFFF" opacity="0.9" />

      {/* window band */}
      <path d="M60 90H534C551 90 562 98 568 112L582 152H60Z" fill={`url(#${glass})`} />
      <path d="M210 90L170 152H230L270 90Z" fill={`url(#${shine})`} />
      <path d="M430 90L392 152H440L478 90Z" fill={`url(#${shine})`} />
      {[150, 240, 330, 420].map((x) => (
        <rect key={x} x={x - 2.5} y="90" width="5" height="62" fill="#E2E8F0" />
      ))}

      {/* door */}
      <rect x="470" y="156" width="46" height="80" rx="5" fill="#0B1F33" opacity="0.9" />
      <rect x="476" y="162" width="34" height="34" rx="3" fill="#1F4A73" />
      <rect x="492" y="162" width="2" height="70" fill="#E2E8F0" opacity="0.6" />

      {/* livery */}
      <path d="M40 170H468V188H40Z" fill="#2563EB" />
      <path d="M522 170H606L609 188H522Z" fill="#2563EB" />
      <path d="M40 192H468V196H40Z" fill="#38BDF8" />
      <path d="M40 150C120 150 150 170 200 170H40Z" fill="#0D9488" opacity="0.9" />
      <text x="200" y="222" fill="#102A43" fontFamily="Inter, sans-serif" fontSize="15" fontWeight="800" letterSpacing="2.5">
        AI SMART BUS
      </text>

      {/* front details */}
      <rect x="592" y="200" width="14" height="10" rx="3" fill="#E0F2FE" />
      <rect x="586" y="226" width="22" height="6" rx="3" fill="#94A3B8" />
      <path d="M596 100C606 100 612 106 612 116V126" stroke="#475569" strokeWidth="4" fill="none" strokeLinecap="round" />

      {/* wheels with arches cut from the surface colour */}
      {[140, 500].map((cx) => (
        <g key={cx}>
          <circle cx={cx} cy="240" r="38" fill={surface} />
          <circle cx={cx} cy="240" r="31" fill="#0F172A" />
          <circle cx={cx} cy="240" r="17" fill="#94A3B8" />
          <circle cx={cx} cy="240" r="7" fill="#E2E8F0" />
        </g>
      ))}
    </svg>
  );
}
