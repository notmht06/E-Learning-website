'use client';

import React, { useMemo } from 'react';
import {
  AnimatePresence,
  motion,
  useReducedMotion,
  type Transition,
} from 'motion/react';
import {
  AlertCircle,
  CheckCircle2,
  FileAudio,
  FileText,
  FileVideo,
  Image as ImageIcon,
  RotateCw,
  X,
} from 'lucide-react';

export type UploadStatus = 'idle' | 'uploading' | 'success' | 'error';

export interface UploadProgressItem {
  id: string;
  name: string;
  ext: string;
  bytes: number;
  status: UploadStatus;
  progress: number;
  errorMessage?: string;
  mediaKind?: 'audio' | 'video' | 'image' | 'document';
}

const FA = '۰۱۲۳۴۵۶۷۸۹';
function toFa(n: number | string) {
  return String(n).replace(/\d/g, (d) => FA[Number(d)] ?? d);
}

function formatBytes(bytes: number) {
  if (bytes < 1024) return `${toFa(bytes)} بایت`;
  if (bytes < 1024 * 1024) {
    return `${toFa((bytes / 1024).toFixed(1))} کیلوبایت`;
  }
  return `${toFa((bytes / (1024 * 1024)).toFixed(1))} مگابایت`;
}

const SUCCESS = '#16A34A';
const ERROR = '#E11D48';
const BRAND = '#B85D36';

const spring: Transition = {
  type: 'spring',
  stiffness: 420,
  damping: 34,
  mass: 0.8,
};

/** No overshoot — avoids a bounce/pulse look when progress hits 100%. */
const progressEase: Transition = {
  type: 'tween',
  duration: 0.22,
  ease: [0.22, 1, 0.36, 1],
};

function barColor(status: UploadStatus) {
  if (status === 'success') return SUCCESS;
  if (status === 'error') return ERROR;
  return BRAND;
}

export function RingProgress({
  value,
  color,
  reduce,
  size = 44,
  stroke = 2.5,
}: {
  value: number;
  color: string;
  reduce: boolean;
  size?: number;
  stroke?: number;
}) {
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const pct = Math.min(100, Math.max(0, value));
  const offset = c * (1 - pct / 100);

  return (
    <svg
      width={size}
      height={size}
      viewBox={`0 0 ${size} ${size}`}
      className="-rotate-90"
      aria-hidden="true"
    >
      <circle
        cx={size / 2}
        cy={size / 2}
        r={r}
        fill="none"
        stroke="currentColor"
        strokeWidth={stroke}
        className="text-[#E6DFD5] dark:text-[#2A2622]"
      />
      <motion.circle
        cx={size / 2}
        cy={size / 2}
        r={r}
        fill="none"
        stroke={color}
        strokeWidth={stroke}
        strokeLinecap="round"
        strokeDasharray={c}
        initial={false}
        animate={{ strokeDashoffset: offset }}
        transition={reduce ? { duration: 0.1 } : progressEase}
      />
    </svg>
  );
}

function FileKindIcon({ kind, ext }: { kind?: UploadProgressItem['mediaKind']; ext: string }) {
  const lower = ext.toLowerCase();
  if (kind === 'audio' || ['mp3', 'wav', 'ogg', 'm4a', 'aac', 'flac', 'opus'].includes(lower)) {
    return <FileAudio className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />;
  }
  if (kind === 'video' || ['mp4', 'webm', 'mkv', 'mov'].includes(lower)) {
    return <FileVideo className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />;
  }
  if (kind === 'image' || ['jpg', 'jpeg', 'png', 'webp', 'gif', 'svg'].includes(lower)) {
    return <ImageIcon className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />;
  }
  return <FileText className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />;
}

function UploadRow({
  row,
  onRetry,
  onRemove,
  reduce,
}: {
  row: UploadProgressItem;
  onRetry?: (id: string) => void;
  onRemove?: (id: string) => void;
  reduce: boolean;
}) {
  const accent = barColor(row.status);
  const sent = Math.round((row.progress / 100) * row.bytes);
  const width =
    row.status === 'idle' ? 0 : Math.min(100, Math.max(0, row.progress));

  return (
    <motion.li
      layout="position"
      initial={reduce ? false : { opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      exit={reduce ? { opacity: 0 } : { opacity: 0, y: -4 }}
      transition={spring}
      className="rounded-2xl border border-[#E6DFD5] dark:border-[#2A2622] bg-[#FAF8F5] dark:bg-[#1C1917] px-3 py-3 text-start"
    >
      <div className="flex items-start gap-3">
        <div className="relative size-11 shrink-0">
          <RingProgress
            value={row.status === 'idle' ? 0 : row.progress}
            color={accent}
            reduce={reduce}
            size={44}
            stroke={2.5}
          />
          <span className="absolute inset-0 flex items-center justify-center">
            <AnimatePresence mode="wait" initial={false}>
              {row.status === 'success' ? (
                <motion.span
                  key="ok"
                  initial={reduce ? false : { opacity: 0, scale: 0.85 }}
                  animate={{ opacity: 1, scale: 1 }}
                  exit={{ opacity: 0 }}
                  transition={spring}
                  style={{ color: SUCCESS }}
                >
                  <CheckCircle2 className="w-5 h-5" />
                </motion.span>
              ) : row.status === 'error' ? (
                <motion.span
                  key="err"
                  initial={reduce ? false : { opacity: 0, scale: 0.85 }}
                  animate={{ opacity: 1, scale: 1 }}
                  exit={{ opacity: 0 }}
                  transition={spring}
                  style={{ color: ERROR }}
                >
                  <AlertCircle className="w-5 h-5" />
                </motion.span>
              ) : (
                <motion.span
                  key="file"
                  initial={reduce ? false : { opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                >
                  <FileKindIcon kind={row.mediaKind} ext={row.ext} />
                </motion.span>
              )}
            </AnimatePresence>
          </span>
        </div>

        <div className="min-w-0 flex-1 space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <p className="truncate text-xs font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
              {row.name}
              {row.ext ? (
                <span className="ms-1 text-[11px] font-mono font-normal text-[#8C827A]">
                  .{row.ext}
                </span>
              ) : null}
            </p>
            <div className="flex items-center gap-1.5 shrink-0">
              <span className="font-num tabular-nums text-[11px] font-bold text-[#6E655F] dark:text-[#A89F96]">
                {toFa(Math.round(width))}٪
              </span>
              {row.status === 'error' && onRetry ? (
                <button
                  type="button"
                  onClick={() => onRetry(row.id)}
                  className="inline-flex items-center gap-1 rounded-lg bg-rose-50 dark:bg-rose-950/40 px-2 py-1 text-[11px] font-bold text-rose-600 dark:text-rose-300 hover:bg-rose-100 transition cursor-pointer"
                >
                  <RotateCw className="w-3 h-3" />
                  <span>تلاش مجدد</span>
                </button>
              ) : null}
              {row.status !== 'uploading' && onRemove ? (
                <button
                  type="button"
                  onClick={() => onRemove(row.id)}
                  aria-label="حذف از فهرست"
                  className="p-1 rounded-lg text-[#8C827A] hover:text-[#1F1A17] dark:hover:text-[#FAF7F2] hover:bg-[#EFECE5] dark:hover:bg-[#2A2622] transition cursor-pointer"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              ) : null}
            </div>
          </div>

          <div className="flex items-center justify-between gap-2 text-[11px] text-[#6E655F] dark:text-[#A89F96] font-num">
            <span>
              {row.status === 'uploading'
                ? `${formatBytes(sent)} از ${formatBytes(row.bytes)}`
                : row.status === 'success'
                  ? `آپلود کامل · ${formatBytes(row.bytes)}`
                  : row.status === 'error'
                    ? row.errorMessage || 'خطا در بارگذاری فایل'
                    : `آماده بارگذاری · ${formatBytes(row.bytes)}`}
            </span>
          </div>

          <div className="h-1 w-full overflow-hidden rounded-full bg-[#E6DFD5]/70 dark:bg-[#2A2622]">
            <motion.div
              className="h-full rounded-full"
              style={{ background: accent }}
              initial={false}
              animate={{ width: `${width}%` }}
              transition={reduce ? { duration: 0.1 } : progressEase}
            />
          </div>
        </div>
      </div>
    </motion.li>
  );
}

export interface FileUploadProgressProps {
  items: UploadProgressItem[];
  title?: string;
  onRetry?: (id: string) => void;
  onRemove?: (id: string) => void;
  className?: string;
  /** Hide the outer card header when embedded inside another form/modal */
  compact?: boolean;
}

/**
 * Adapted from Tarhak (tarhak.ir/docs/components/file-upload-progress):
 * Circular SVG ring progress + linear bar with Persian byte/percent formatting.
 */
export function FileUploadProgress({
  items,
  title = 'وضعیت بارگذاری فایل‌ها',
  onRetry,
  onRemove,
  className = '',
  compact = false,
}: FileUploadProgressProps) {
  const reduce = useReducedMotion() ?? false;

  const busy = items.some((r) => r.status === 'uploading');
  const allDone =
    items.length > 0 &&
    items.every((r) => r.status === 'success' || r.status === 'error');
  const successCount = items.filter((r) => r.status === 'success').length;
  const errorCount = items.filter((r) => r.status === 'error').length;

  const overall = useMemo(() => {
    if (!items.length) return 0;
    return Math.round(
      items.reduce((sum, r) => sum + r.progress, 0) / items.length,
    );
  }, [items]);

  const overallAccent =
    errorCount > 0 && !busy
      ? ERROR
      : successCount === items.length && allDone
        ? SUCCESS
        : BRAND;

  if (items.length === 0) return null;

  return (
    <div className={`w-full text-start ${className}`}>
      {!compact && (
        <div className="mb-2.5 space-y-2">
          <div className="flex items-center justify-between gap-2 text-xs">
            <span className="font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
              {title}
            </span>
            <span className="text-[11px] text-[#6E655F] dark:text-[#A89F96] font-num">
              {busy
                ? `${toFa(overall)}٪ تکمیل شده`
                : allDone && errorCount === 0
                  ? `${toFa(successCount)} فایل بارگذاری شد`
                  : allDone
                    ? `${toFa(successCount)} موفق · ${toFa(errorCount)} ناموفق`
                    : `${toFa(items.length)} فایل در صف`}
            </span>
          </div>
          <div className="h-1 overflow-hidden rounded-full bg-[#E6DFD5]/70 dark:bg-[#2A2622]">
            <motion.div
              className="h-full rounded-full"
              style={{ background: overallAccent }}
              initial={false}
              animate={{ width: `${overall}%` }}
              transition={reduce ? { duration: 0.1 } : progressEase}
            />
          </div>
        </div>
      )}

      <ul className="flex flex-col gap-2">
        <AnimatePresence initial={false}>
          {items.map((row) => (
            <UploadRow
              key={row.id}
              row={row}
              onRetry={onRetry}
              onRemove={onRemove}
              reduce={reduce}
            />
          ))}
        </AnimatePresence>
      </ul>
    </div>
  );
}

export default FileUploadProgress;
