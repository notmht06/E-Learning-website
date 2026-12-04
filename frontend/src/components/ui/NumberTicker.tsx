'use client';

import {
  useEffect,
  useRef,
  type ComponentPropsWithoutRef,
} from 'react';
import { useInView, useMotionValue, useSpring } from 'motion/react';
import { cn } from '@/lib/utils';

export interface NumberTickerProps extends ComponentPropsWithoutRef<'span'> {
  value: number;
  startValue?: number;
  direction?: 'up' | 'down';
  /** Delay before counting, in seconds. */
  delay?: number;
  decimalPlaces?: number;
  /** `fa-IR` Persian digits by default. */
  locale?: string;
}

function formatNumber(
  value: number,
  decimalPlaces: number,
  locale: string,
) {
  return new Intl.NumberFormat(locale, {
    minimumFractionDigits: decimalPlaces,
    maximumFractionDigits: decimalPlaces,
  }).format(Number(value.toFixed(decimalPlaces)));
}

function prefersReducedMotion() {
  return (
    typeof window !== 'undefined' &&
    !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
  );
}

/**
 * Adapted from Tarhak (tarhak.ir/docs/components/number-ticker):
 * Spring-animated numeric counter with Persian (`fa-IR`) digit formatting and reduced-motion support.
 */
export function NumberTicker({
  value,
  startValue = 0,
  direction = 'up',
  delay = 0,
  className,
  decimalPlaces = 0,
  locale = 'fa-IR',
  style,
  ...props
}: NumberTickerProps) {
  const ref = useRef<HTMLSpanElement>(null);
  const initial = direction === 'down' ? value : startValue;
  const target = direction === 'down' ? startValue : value;
  const motionValue = useMotionValue(initial);
  const springValue = useSpring(motionValue, {
    damping: 60,
    stiffness: 100,
  });
  const isInView = useInView(ref, { once: true, margin: '0px' });

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | null = null;
    let fallbackTimer: ReturnType<typeof setTimeout> | null = null;

    const triggerAnimation = () => {
      if (prefersReducedMotion()) {
        motionValue.set(target);
        if (ref.current) {
          ref.current.textContent = formatNumber(target, decimalPlaces, locale);
        }
        return;
      }
      timer = setTimeout(() => {
        motionValue.set(target);
      }, delay * 1000);
    };

    if (isInView) {
      triggerAnimation();
    } else {
      // Ensure KPIs below the fold never stay stuck at 0 if IntersectionObserver hasn't fired
      fallbackTimer = setTimeout(triggerAnimation, 350);
    }

    return () => {
      if (timer !== null) clearTimeout(timer);
      if (fallbackTimer !== null) clearTimeout(fallbackTimer);
    };
  }, [motionValue, isInView, delay, target, decimalPlaces, locale]);

  useEffect(() => {
    const unsubscribe = springValue.on('change', (latest) => {
      if (!ref.current) return;
      ref.current.textContent = formatNumber(latest, decimalPlaces, locale);
    });
    return unsubscribe;
  }, [springValue, decimalPlaces, locale]);

  const isEnglish = locale.startsWith('en');

  return (
    <span
      ref={ref}
      dir={isEnglish ? 'ltr' : undefined}
      style={{ direction: 'ltr', unicodeBidi: 'isolate', ...style }}
      className={cn(
        'inline-block font-num tabular-nums tracking-normal',
        className,
      )}
      {...props}
    >
      {formatNumber(initial, decimalPlaces, locale)}
    </span>
  );
}

export default NumberTicker;
