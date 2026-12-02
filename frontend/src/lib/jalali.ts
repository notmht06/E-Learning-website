/**
 * Persian / Jalali Calendar & Scheduling Utilities.
 * Zero-dependency, native Intl-backed, compliant with Persian typography & anti-slop rules.
 */

export const PERSIAN_MONTH_NAMES = [
  'فروردین',
  'اردیبهشت',
  'خرداد',
  'تیر',
  'مرداد',
  'شهریور',
  'مهر',
  'آبان',
  'آذر',
  'دی',
  'بهمن',
  'اسفند',
] as const;

export const PERSIAN_WEEKDAY_NAMES = [
  'شنبه',
  'یکشنبه',
  'دوشنبه',
  'سه‌شنبه',
  'چهارشنبه',
  'پنجشنبه',
  'جمعه',
] as const;

export const PERSIAN_WEEKDAY_SHORT = ['ش', 'ی', 'د', 'س', 'چ', 'پ', 'ج'] as const;

export function toPersianDigits(num: number | string): string {
  const farsiDigits = ['۰', '۱', '۲', '۳', '۴', '۵', '۶', '۷', '۸', '۹'];
  return String(num).replace(/\d/g, (d) => farsiDigits[parseInt(d, 10)]);
}

export interface JalaliDateInfo {
  year: number;
  month: number; // 1 to 12
  day: number; // 1 to 31
  monthName: string;
  dayOfWeekIndex: number; // 0 = شنبه, 6 = جمعه
  dayOfWeekName: string;
  dateObj: Date;
}

export const IRAN_TIMEZONE = 'Asia/Tehran' as const;

const TEHRAN_WEEKDAY_MAP: Record<string, number> = {
  Sat: 0,
  Sun: 1,
  Mon: 2,
  Tue: 3,
  Wed: 4,
  Thu: 5,
  Fri: 6,
};

export function formatJalaliDate(
  date: Date | string | number,
  options: Intl.DateTimeFormatOptions = { year: 'numeric', month: 'long', day: 'numeric' }
): string {
  const d = date instanceof Date ? date : new Date(date);
  if (Number.isNaN(d.getTime())) return '';
  return new Intl.DateTimeFormat('fa-IR-u-ca-persian', {
    timeZone: IRAN_TIMEZONE,
    ...options,
  }).format(d);
}

export function gregorianToJalali(date: Date = new Date()): JalaliDateInfo {
  const parts = new Intl.DateTimeFormat('en-u-ca-persian', {
    timeZone: IRAN_TIMEZONE,
    year: 'numeric',
    month: 'numeric',
    day: 'numeric',
    weekday: 'short',
  }).formatToParts(date);

  let year = 1405;
  let month = 1;
  let day = 1;
  let weekdayShort = '';

  for (const part of parts) {
    if (part.type === 'year') year = parseInt(part.value, 10);
    if (part.type === 'month') month = parseInt(part.value, 10);
    if (part.type === 'day') day = parseInt(part.value, 10);
    if (part.type === 'weekday') weekdayShort = part.value;
  }

  // Saturday in Iran is index 0. Sunday is index 1 ... Friday is index 6.
  const dayOfWeekIndex = TEHRAN_WEEKDAY_MAP[weekdayShort] ?? (date.getDay() + 1) % 7;
  const dayOfWeekName = PERSIAN_WEEKDAY_NAMES[dayOfWeekIndex];
  const monthName = PERSIAN_MONTH_NAMES[month - 1] || 'فروردین';

  return {
    year,
    month,
    day,
    monthName,
    dayOfWeekIndex,
    dayOfWeekName,
    dateObj: date,
  };
}

export function isJalaliLeapYear(year: number): boolean {
  const leapYearsRemainders = [1, 5, 9, 13, 17, 22, 26, 30];
  return leapYearsRemainders.includes(year % 33);
}

export function getDaysInJalaliMonth(year: number, month: number): number {
  if (month >= 1 && month <= 6) return 31;
  if (month >= 7 && month <= 11) return 30;
  return isJalaliLeapYear(year) ? 30 : 29;
}

/**
 * Builds the calendar matrix for a given Jalali month.
 * Returns an array of days including empty padding slots for preceding weekdays.
 */
export interface JalaliCalendarDay {
  dayNumber: number;
  isCurrentMonth: boolean;
  isToday: boolean;
  dayOfWeekIndex: number; // 0 (Sat) to 6 (Fri)
  jalaliStr: string; // e.g. "1405/08/15"
  gregorianDate?: Date;
}

function jalaliToGregorianApprox(jy: number, jm: number, jd: number): Date {
  // Find exact Gregorian Date matching Jalali (jy, jm, jd) via binary/step refinement from epoch
  const approxDaysFrom1405 = (jy - 1405) * 365 + (jm - 1) * 30 + (jd - 1);
  // 1405/01/01 is 2026-03-21 (use noon UTC = 15:30 Asia/Tehran to avoid midnight edge cases)
  let d = new Date(Date.UTC(2026, 2, 21 + approxDaysFrom1405, 12, 0, 0));
  for (let i = 0; i < 45; i++) {
    const cur = gregorianToJalali(d);
    const diffY = jy - cur.year;
    const diffM = jm - cur.month;
    const diffD = jd - cur.day;
    if (diffY === 0 && diffM === 0 && diffD === 0) return d;
    const stepDays = diffY * 365 + diffM * 30 + diffD;
    d = new Date(d.getTime() + (stepDays === 0 ? 1 : stepDays) * 86400000);
  }
  return d;
}

export function generateJalaliMonthGrid(year: number, month: number, referenceToday: Date = new Date()): {
  year: number;
  month: number;
  monthName: string;
  days: (JalaliCalendarDay | null)[];
} {
  const totalDays = getDaysInJalaliMonth(year, month);
  const todayInfo = gregorianToJalali(referenceToday);
  const firstDayInfo = gregorianToJalali(jalaliToGregorianApprox(year, month, 1));

  // Padding cells before day 1 (so Saturday aligns with index 0)
  const paddingBefore = firstDayInfo.dayOfWeekIndex;
  const days: (JalaliCalendarDay | null)[] = [];

  for (let i = 0; i < paddingBefore; i++) {
    days.push(null);
  }

  for (let d = 1; d <= totalDays; d++) {
    const isToday = todayInfo.year === year && todayInfo.month === month && todayInfo.day === d;
    const dayOfWeekIndex = (paddingBefore + (d - 1)) % 7;
    const mStr = month < 10 ? `0${month}` : `${month}`;
    const dStr = d < 10 ? `0${d}` : `${d}`;

    days.push({
      dayNumber: d,
      isCurrentMonth: true,
      isToday,
      dayOfWeekIndex,
      jalaliStr: `${year}/${mStr}/${dStr}`,
    });
  }

  return {
    year,
    month,
    monthName: PERSIAN_MONTH_NAMES[month - 1] || '',
    days,
  };
}
