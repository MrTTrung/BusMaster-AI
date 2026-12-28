import * as React from 'react';
import { AnimatePresence, LazyMotion, MotionConfig, domAnimation, m, useReducedMotion } from 'motion/react';

/**
 * Motion primitives (TASK 22). `LazyMotion` + `domAnimation` keeps the motion
 * runtime small and out of the initial bundle (only lazy page chunks import
 * this file). When the OS asks for reduced motion every transition below runs
 * with duration 0, so content appears at once (`reducedMotion="user"` alone
 * would still fade opacity).
 */

// Same values as --ease-enter and --duration-* in src/index.css (seconds here).
const EASE = [0.22, 1, 0.36, 1] as const;
const FAST = 0.16;
const BASE = 0.24;
const INSTANT = { duration: 0 } as const;

export const MotionScope: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <LazyMotion features={domAnimation} strict>
    <MotionConfig reducedMotion="user">{children}</MotionConfig>
  </LazyMotion>
);

/** One short fade + rise when a page or section appears. */
export const FadeIn: React.FC<{ children: React.ReactNode; delay?: number; className?: string; as?: 'div' | 'section' }> = ({
  children, delay = 0, className, as = 'div',
}) => {
  const Tag = as === 'section' ? m.section : m.div;
  const reduce = useReducedMotion();
  return (
    <Tag className={className} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}
      transition={reduce ? INSTANT : { duration: BASE, ease: EASE, delay }}>
      {children}
    </Tag>
  );
};

/** Horizontal slide between the steps of a form; `direction` 1 = forward. */
export const StepTransition: React.FC<{ stepKey: string | number; direction: 1 | -1; children: React.ReactNode }> = ({
  stepKey, direction, children,
}) => {
  const reduce = useReducedMotion();
  return (
  <AnimatePresence mode="wait" initial={false} custom={direction}>
    <m.div
      key={stepKey}
      custom={direction}
      variants={{
        enter: (d: number) => ({ opacity: 0, x: 24 * d }),
        center: { opacity: 1, x: 0 },
        exit: (d: number) => ({ opacity: 0, x: -24 * d }),
      }}
      initial="enter"
      animate="center"
      exit="exit"
      transition={reduce ? INSTANT : { duration: BASE, ease: EASE }}
    >
      {children}
    </m.div>
  </AnimatePresence>
  );
};

/** Swaps content (e.g. a status) with a quick cross-fade. */
export const SwapFade: React.FC<{ swapKey: string; children: React.ReactNode; className?: string }> = ({ swapKey, children, className }) => {
  const reduce = useReducedMotion();
  return (
    <AnimatePresence mode="wait" initial={false}>
      <m.div key={swapKey} className={className} initial={{ opacity: 0, scale: 0.98 }} animate={{ opacity: 1, scale: 1 }}
        exit={{ opacity: 0, scale: 0.98 }} transition={reduce ? INSTANT : { duration: FAST, ease: EASE }}>
        {children}
      </m.div>
    </AnimatePresence>
  );
};
