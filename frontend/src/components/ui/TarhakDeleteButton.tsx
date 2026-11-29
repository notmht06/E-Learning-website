'use client';

import React, { useEffect, useId, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'motion/react';
import { Undo2, Trash2 } from 'lucide-react';

const FA_DIGITS = '۰۱۲۳۴۵۶۷۸۹';

function toFaDigits(value: string | number) {
  return String(value).replace(/\d/g, (digit) => FA_DIGITS[Number(digit)] ?? digit);
}

function splitLabel(text: string) {
  return text.split(/(\s+)/).filter((part) => part.length > 0);
}

export interface TarhakDeleteButtonProps {
  onConfirmDelete: () => void | Promise<void>;
  deleteText?: string;
  cancelText?: string;
  countdownSeconds?: number;
  className?: string;
  iconOnly?: boolean;
}

/**
 * Adapted from Tarhak (tarhak.ir) Delete Button:
 * Morphs into a live Persian countdown with an inline Undo option before executing deletion.
 */
export function TarhakDeleteButton({
  onConfirmDelete,
  deleteText = 'حذف',
  cancelText = 'لغو حذف',
  countdownSeconds = 4,
  className = '',
  iconOnly = false,
}: TarhakDeleteButtonProps) {
  const instanceId = useId();
  const layoutId = `tarhakDeleteBtn-${instanceId}`;
  const [isConfirming, setIsConfirming] = useState(false);
  const [count, setCount] = useState(countdownSeconds);
  const timerRef = useRef<NodeJS.Timeout | null>(null);
  const onConfirmRef = useRef(onConfirmDelete);
  onConfirmRef.current = onConfirmDelete;

  useEffect(() => {
    if (!isConfirming) {
      if (timerRef.current) clearInterval(timerRef.current);
      return;
    }

    setCount(countdownSeconds);
    timerRef.current = setInterval(() => {
      setCount((prev) => {
        if (prev <= 1) {
          if (timerRef.current) clearInterval(timerRef.current);
          return 0;
        }
        return prev - 1;
      });
    }, 1000);

    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, [isConfirming, countdownSeconds]);

  useEffect(() => {
    if (isConfirming && count === 0) {
      setIsConfirming(false);
      onConfirmRef.current();
    }
  }, [isConfirming, count]);

  return (
    <div className={`inline-flex items-center justify-center ${className}`}>
      <AnimatePresence mode="popLayout" initial={false}>
        {!isConfirming ? (
          <motion.button
            key="delete"
            type="button"
            layoutId={layoutId}
            onClick={() => setIsConfirming(true)}
            whileTap={{ scale: 0.95 }}
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.95 }}
            transition={{ duration: 0.25, ease: [0.22, 1, 0.36, 1] }}
            aria-label={deleteText}
            title={deleteText}
            className={
              iconOnly
                ? 'p-1.5 rounded-lg text-[#8C827A] hover:text-red-600 hover:bg-red-50 dark:hover:bg-red-950/30 transition-colors cursor-pointer'
                : 'rounded-xl bg-red-600 hover:bg-red-700 px-3.5 py-2 text-xs font-bold text-white cursor-pointer shadow-xs'
            }
          >
            {iconOnly ? (
              <Trash2 className="w-4 h-4" />
            ) : (
              <span className="inline-flex">
                {splitLabel(deleteText).map((part, i) => (
                  <span key={`del-${i}`} className="inline-block whitespace-pre">
                    {part}
                  </span>
                ))}
              </span>
            )}
          </motion.button>
        ) : (
          <motion.button
            key="cancel"
            type="button"
            layoutId={layoutId}
            onClick={() => setIsConfirming(false)}
            whileTap={{ scale: 0.95 }}
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.95 }}
            transition={{ duration: 0.25, ease: [0.22, 1, 0.36, 1] }}
            className="inline-flex items-center gap-2 rounded-full bg-[#FFEDF1] dark:bg-[#3a1822] px-3 py-1.5 text-xs font-bold text-red-600 dark:text-red-300 ring-1 ring-red-500/20 cursor-pointer"
          >
            <span className="flex h-5 w-5 items-center justify-center rounded-full bg-red-600 text-white">
              <Undo2 className="h-3 w-3" />
            </span>
            <span>{cancelText}</span>
            <span className="flex h-5 min-w-[20px] items-center justify-center rounded-full bg-red-600 px-1.5 text-[11px] font-bold text-white font-num tabular-nums">
              {toFaDigits(count)}
            </span>
          </motion.button>
        )}
      </AnimatePresence>
    </div>
  );
}

export default TarhakDeleteButton;
