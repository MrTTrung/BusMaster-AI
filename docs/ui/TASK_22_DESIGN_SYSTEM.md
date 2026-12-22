# TASK 22 – Design system additions

Style: modern mobility + clean enterprise SaaS, subtle motion, no decorative AI
imagery. These additions extend `docs/DESIGN_SYSTEM.md`; they do not replace
the global tokens.

## 1. Colour

Added to `tailwind.config.ts` as `brand.*` (used by the redesigned screens only):

| Token | Hex | Use |
|---|---|---|
| `brand-navy` | #102A43 | auth hero panel, avatar, active profile tab, completed steps |
| `brand-navy-soft` | #1B3A5C | hero accents |
| `brand-blue` | #2563EB | primary call to action on auth/apply, current step |
| `brand-sky` | #38BDF8 | coach livery, hero icons |
| `brand-teal` | #0D9488 | coach livery accent |
| `brand-ink` | #172B4D | reserved for body text on light surfaces |
| `brand-mist` | #F8FAFC | reserved for page background |

Status colours stay semantic (amber pending, emerald approved/active, rose
rejected/inactive, slate cancelled) and always come with a text label.
ADMIN role badge changed from violet to slate so the admin table has no
decorative colour.

## 2. Type

Inter (already loaded, Vietnamese subset). Hierarchy on the new screens:
page title `text-2xl font-semibold`, section title `text-base font-semibold`,
label `text-sm font-medium`, help/error `text-xs`.

## 3. Components added

| Component | File | Purpose |
|---|---|---|
| `FormField`, `FormAlert` | `components/ui/form-field.tsx` | Label + control + hint/error with `aria-invalid` / `aria-describedby` wired once; alert with `role=alert` for errors |
| `PasswordInput`, `PasswordStrength` | `components/ui/password-input.tsx` | Show/hide toggle (`aria-pressed`, `aria-controls`); advisory 3-bar meter that never blocks |
| `Stepper` | `components/ui/stepper.tsx` | Read-only progress for multi-step forms, `aria-current="step"` |
| `Sheet` | `components/ui/sheet.tsx` | Side panel on the existing Radix dialog (focus trap, Escape, focus return) |
| `AuthShell` | `components/auth/AuthShell.tsx` | Two-column auth layout: navy hero (lg+) + form card |
| `CoachIllustration` | `components/brand/coach-illustration.tsx` | Original SVG coach, `role="img"`; replaceable by licensed photos |
| `ApplicationStatusBadge`, `ApplicationTimeline`, `formatIsoDate` | `components/domain/driver-application.tsx` | Shared by applicant and ADMIN screens; timeline derived only from API fields |
| `MotionScope`, `FadeIn`, `StepTransition`, `SwapFade` | `components/motion/motion.tsx` | Motion primitives (below) |
| `useMediaQuery` | `lib/use-media-query.ts` | Table ↔ card switch, tab orientation |

## 4. Motion

| Where | Effect | Duration |
|---|---|---|
| Page/section entry | fade + 8 px rise | 0.35 s |
| Application steps | slide ±24 px + fade, `mode="wait"` | 0.22 s |
| Profile tab content | cross-fade + scale 0.98 | 0.18 s |
| Sheet / dialog | Radix + tailwindcss-animate slide/fade | 0.2–0.3 s |

Rules: nothing loops, no parallax. With `prefers-reduced-motion: reduce`
every Motion transition runs with duration 0 (verified in a browser, see the
responsive report) and the global CSS rule shortens CSS animations.
Motion is loaded through `LazyMotion` + `domAnimation` and only by lazy page
chunks; the main bundle does not contain it.

## 5. Imagery

- Allowed: coach/transport imagery in the auth hero.
- Not used anywhere: robots, mascots, floating AI avatars, 3D.
- Forms, admin tables and approval screens have no illustrations.

## 6. Accessibility rules applied

Visible focus ring on every control (`focus-visible:ring-2`); every input has a
label; errors linked via `aria-describedby`; status never by colour alone;
dialogs and sheets trap focus and return it; zoom allowed; tap targets ≥ 40 px on
the new forms (`h-10`/`h-11`).
