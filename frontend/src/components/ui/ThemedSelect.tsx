'use client';

import React, { useState, useRef, useEffect, useId, useCallback } from 'react';
import { createPortal } from 'react-dom';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import { ChevronDown, Check } from 'lucide-react';
import { cn } from '@/lib/utils';

export interface ThemedSelectOption {
  value: string;
  label: string;
  description?: string;
}

export interface ThemedSelectProps {
  value: string;
  onChange: (value: string) => void;
  options: ThemedSelectOption[];
  placeholder?: string;
  ariaLabel?: string;
  className?: string;
  buttonClassName?: string;
  disabled?: boolean;
}

export function ThemedSelect({
  value,
  onChange,
  options,
  placeholder = 'انتخاب کنید...',
  ariaLabel,
  className,
  buttonClassName,
  disabled = false,
}: ThemedSelectProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [highlightedIndex, setHighlightedIndex] = useState<number>(-1);
  const [menuPosition, setMenuPosition] = useState<{
    top?: number;
    bottom?: number;
    left: number;
    width: number;
    openUpward: boolean;
  } | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const listboxId = useId();
  const reduceMotion = useReducedMotion() ?? false;

  const selectedOption = options.find((opt) => opt.value === value);

  const updatePosition = useCallback(() => {
    const el = containerRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const spaceBelow = window.innerHeight - rect.bottom;
    const spaceAbove = rect.top;
    const openUpward = spaceBelow < 240 && spaceAbove > spaceBelow;
    const width = Math.max(rect.width, 180);
    const left = Math.max(8, Math.min(rect.right - width, window.innerWidth - width - 8));

    setMenuPosition({
      top: openUpward ? undefined : rect.bottom + 6,
      bottom: openUpward ? window.innerHeight - rect.top + 6 : undefined,
      left,
      width,
      openUpward,
    });
  }, []);

  useEffect(() => {
    if (!isOpen) return;
    updatePosition();
    const handleScrollOrResize = () => updatePosition();
    const handleClickOutside = (e: MouseEvent) => {
      const target = e.target as Node;
      if (
        containerRef.current &&
        !containerRef.current.contains(target) &&
        (!menuRef.current || !menuRef.current.contains(target))
      ) {
        setIsOpen(false);
      }
    };
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setIsOpen(false);
      } else if (e.key === 'ArrowDown') {
        e.preventDefault();
        setHighlightedIndex((prev) => (prev + 1) % Math.max(1, options.length));
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        setHighlightedIndex((prev) => (prev <= 0 ? options.length - 1 : prev - 1));
      } else if (e.key === 'Enter' && highlightedIndex >= 0 && options[highlightedIndex]) {
        e.preventDefault();
        onChange(options[highlightedIndex].value);
        setIsOpen(false);
      }
    };
    window.addEventListener('scroll', handleScrollOrResize, true);
    window.addEventListener('resize', handleScrollOrResize);
    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      window.removeEventListener('scroll', handleScrollOrResize, true);
      window.removeEventListener('resize', handleScrollOrResize);
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [isOpen, highlightedIndex, options, onChange, updatePosition]);

  const toggleOpen = () => {
    if (disabled) return;
    setIsOpen((prev) => {
      const next = !prev;
      if (next) {
        const idx = options.findIndex((o) => o.value === value);
        setHighlightedIndex(idx >= 0 ? idx : 0);
      }
      return next;
    });
  };

  return (
    <div ref={containerRef} dir="rtl" className={cn('relative', className)}>
      <button
        type="button"
        disabled={disabled}
        aria-haspopup="listbox"
        aria-expanded={isOpen}
        aria-controls={listboxId}
        aria-label={ariaLabel}
        onClick={toggleOpen}
        className={cn(
          'w-full flex items-center justify-between gap-2 px-3.5 py-2.5 rounded-xl surface-inset text-xs text-start outline-none transition-all duration-150 cursor-pointer',
          'border border-[#E6DFD5]/80 dark:border-[#2A2622] hover:border-[#B85D36]/50 dark:hover:border-[#E08A63]/50',
          'focus-visible:ring-2 focus-visible:ring-[#B85D36]/35 text-[#1F1A17] dark:text-[#FAF7F2]',
          isOpen && 'border-[#B85D36] dark:border-[#E08A63] ring-2 ring-[#B85D36]/20',
          disabled && 'opacity-50 cursor-not-allowed',
          buttonClassName
        )}
      >
        <span className="truncate font-medium">
          {selectedOption ? selectedOption.label : placeholder}
        </span>
        <ChevronDown
          className={cn(
            'w-3.5 h-3.5 text-[#8C827A] dark:text-[#A89F96] shrink-0 transition-transform duration-200',
            isOpen && 'rotate-180 text-[#B85D36] dark:text-[#E08A63]'
          )}
        />
      </button>

      {typeof document !== 'undefined' &&
        createPortal(
          <AnimatePresence>
            {isOpen && menuPosition && (
              <motion.div
                ref={menuRef}
                id={listboxId}
                role="listbox"
                dir="rtl"
                style={{
                  position: 'fixed',
                  top: menuPosition.top,
                  bottom: menuPosition.bottom,
                  left: menuPosition.left,
                  width: menuPosition.width,
                  zIndex: 100,
                }}
                initial={
                  reduceMotion
                    ? false
                    : { opacity: 0, y: menuPosition.openUpward ? 6 : -6, scale: 0.98 }
                }
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={
                  reduceMotion
                    ? undefined
                    : { opacity: 0, y: menuPosition.openUpward ? 4 : -4, scale: 0.98 }
                }
                transition={reduceMotion ? { duration: 0 } : { duration: 0.16, ease: [0.16, 1, 0.3, 1] }}
                className="rounded-xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] shadow-2xl p-1.5 max-h-64 overflow-y-auto"
              >
                {options.length === 0 ? (
                  <div className="px-3 py-2.5 text-[11px] text-[#8C827A] text-center">
                    موردی یافت نشد
                  </div>
                ) : (
                  options.map((opt, idx) => {
                    const isSelected = opt.value === value;
                    const isHighlighted = idx === highlightedIndex;
                    return (
                      <button
                        key={opt.value}
                        type="button"
                        role="option"
                        aria-selected={isSelected}
                        onMouseEnter={() => setHighlightedIndex(idx)}
                        onClick={() => {
                          onChange(opt.value);
                          setIsOpen(false);
                        }}
                        className={cn(
                          'w-full flex items-center justify-between gap-2 px-3 py-2 rounded-lg text-xs text-start transition-colors cursor-pointer',
                          isSelected
                            ? 'bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] font-bold'
                            : isHighlighted
                            ? 'bg-[#F7F4EF] dark:bg-[#211E1B] text-[#1F1A17] dark:text-[#FAF7F2]'
                            : 'text-[#4A423C] dark:text-[#D5CEC6] hover:bg-[#F7F4EF] dark:hover:bg-[#211E1B]'
                        )}
                      >
                        <div className="min-w-0">
                          <span className="block truncate">{opt.label}</span>
                          {opt.description && (
                            <span className="block text-[10px] text-[#8C827A] dark:text-[#A89F96] truncate mt-0.5">
                              {opt.description}
                            </span>
                          )}
                        </div>
                        {isSelected && (
                          <Check className="w-3.5 h-3.5 text-[#B85D36] dark:text-[#E08A63] shrink-0" />
                        )}
                      </button>
                    );
                  })
                )}
              </motion.div>
            )}
          </AnimatePresence>,
          document.body
        )}
    </div>
  );
}

export default ThemedSelect;
