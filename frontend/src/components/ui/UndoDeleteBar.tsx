'use client';

import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  AnimatePresence,
  motion,
  useReducedMotion,
  type Transition,
} from 'motion/react';
import { Undo2 } from 'lucide-react';
import { toast } from 'sonner';

export interface UndoDeletePayload {
  id: string;
  title: string;
  /** Default: 'حذف شد' */
  verb?: string;
  /** Default: '#E11D48' */
  accent?: string;
  onCommit: () => void | Promise<void>;
}

const UNDO_MS = 5000;
const DEFAULT_ACCENT = '#E11D48';

const spring: Transition = {
  type: 'spring',
  stiffness: 420,
  damping: 32,
  mass: 0.75,
};

/**
 * Adapted from Tarhak (tarhak.ir/docs/components/undo-delete):
 * Floating RTL undo-delete bar with live 5-second rAF progress indicator and reduced-motion support.
 */
export function UndoDeleteBar({
  pending,
  onUndo,
  onExpire,
}: {
  pending: UndoDeletePayload | null;
  onUndo: () => void;
  onExpire: () => void;
}) {
  const reduce = useReducedMotion() ?? false;
  const [progress, setProgress] = useState(1);
  const expired = useRef(false);
  const onExpireRef = useRef(onExpire);
  onExpireRef.current = onExpire;

  useEffect(() => {
    if (!pending) return;
    expired.current = false;
    setProgress(1);

    if (reduce) {
      const t = window.setTimeout(() => {
        if (!expired.current) {
          expired.current = true;
          onExpireRef.current();
        }
      }, UNDO_MS);
      return () => window.clearTimeout(t);
    }

    const started = performance.now();
    let frame = 0;
    const tick = (now: number) => {
      const t = Math.min(1, (now - started) / UNDO_MS);
      setProgress(1 - t);
      if (t < 1) {
        frame = requestAnimationFrame(tick);
      } else if (!expired.current) {
        expired.current = true;
        onExpireRef.current();
      }
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [pending?.id, reduce]);

  const accent = pending?.accent || DEFAULT_ACCENT;

  return (
    <div className="fixed bottom-5 inset-x-0 z-50 flex justify-center px-4 pointer-events-none">
      <AnimatePresence mode="wait" initial={false}>
        {pending ? (
          <motion.div
            key={pending.id}
            role="status"
            aria-live="polite"
            initial={reduce ? false : { opacity: 0, y: 14, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={reduce ? { opacity: 0 } : { opacity: 0, y: 10, scale: 0.97 }}
            transition={spring}
            className="pointer-events-auto w-full max-w-md overflow-hidden rounded-2xl border border-[#E6DFD5] dark:border-[#2A2622] bg-[#FAF8F5] dark:bg-[#1C1917] shadow-2xl"
            style={{ borderInlineStartWidth: 3, borderInlineStartColor: accent }}
          >
            <div className="flex items-center gap-3 px-3.5 py-3">
              <div className="min-w-0 flex-1 text-start">
                <p className="truncate text-sm font-semibold text-[#1F1A17] dark:text-[#FAF7F2]">
                  «{pending.title}» {pending.verb || 'حذف شد'}
                </p>
                <p className="mt-0.5 text-xs text-[#6E655F] dark:text-[#A89F96]">
                  تا ۵ ثانیه می‌توانید بازگردانید
                </p>
              </div>
              <button
                type="button"
                onClick={onUndo}
                className="inline-flex shrink-0 items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-bold text-white transition-opacity hover:opacity-90 active:scale-95 cursor-pointer"
                style={{ background: accent }}
              >
                <Undo2 className="w-3.5 h-3.5" />
                <span>بازگردانی</span>
              </button>
            </div>
            {!reduce ? (
              <div className="h-0.5 w-full bg-[#E6DFD5]/70 dark:bg-[#2A2622]">
                <div
                  className="h-full origin-right"
                  style={{
                    width: `${progress * 100}%`,
                    background: accent,
                  }}
                />
              </div>
            ) : null}
          </motion.div>
        ) : null}
      </AnimatePresence>
    </div>
  );
}

/**
 * Hook for Tarhak-style 5-second undoable deletes in Admin Panel tabs.
 * Automatically commits any prior pending delete if a new one is triggered or on unmount.
 */
export function useUndoDelete() {
  const [pending, setPending] = useState<UndoDeletePayload | null>(null);
  const pendingRef = useRef<UndoDeletePayload | null>(null);

  useEffect(() => {
    pendingRef.current = pending;
  }, [pending]);

  useEffect(() => {
    return () => {
      if (pendingRef.current) {
        const leftover = pendingRef.current;
        pendingRef.current = null;
        Promise.resolve(leftover.onCommit()).catch((err) => {
          console.error('Failed committing pending delete on unmount:', err);
        });
      }
    };
  }, []);

  const commitItem = useCallback(async (item: UndoDeletePayload) => {
    try {
      await item.onCommit();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || err?.message || 'خطا در اجرای عملیات حذف');
    }
  }, []);

  const triggerDelete = useCallback(
    (item: UndoDeletePayload) => {
      if (pendingRef.current) {
        const previous = pendingRef.current;
        pendingRef.current = null;
        void commitItem(previous);
      }
      pendingRef.current = item;
      setPending(item);
    },
    [commitItem]
  );

  const undo = useCallback(() => {
    pendingRef.current = null;
    setPending(null);
  }, []);

  const expire = useCallback(() => {
    const current = pendingRef.current;
    pendingRef.current = null;
    setPending(null);
    if (current) {
      void commitItem(current);
    }
  }, [commitItem]);

  const isPending = useCallback(
    (id: string) => pending?.id === id,
    [pending]
  );

  return {
    pending,
    triggerDelete,
    undo,
    expire,
    isPending,
  };
}

export default UndoDeleteBar;
