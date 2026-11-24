import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

/**
 * Standard shadcn class name merger utility with tailwind-merge and clsx.
 */
export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}

export function parseNumericPrice(priceStr: string | number): number {
  if (typeof priceStr === 'number') return isNaN(priceStr) ? 0 : priceStr;
  if (!priceStr) return 0;

  const persianDigits = ['۰', '۱', '۲', '۳', '۴', '۵', '۶', '۷', '۸', '۹'];
  const arabicDigits = ['٠', '١', '٢', '٣', '٤', '٥', '٦', '٧', '٨', '٩'];

  let normalized = String(priceStr);
  for (let i = 0; i < 10; i++) {
    normalized = normalized.replaceAll(persianDigits[i], String(i));
    normalized = normalized.replaceAll(arabicDigits[i], String(i));
  }

  const cleaned = normalized.replace(/[^\d]/g, '');
  const parsed = parseInt(cleaned, 10);
  return isNaN(parsed) ? 0 : parsed;
}

/**
 * Matches a course's subject string against a selected discipline name, slug, or localized category.
 */
export function matchesDiscipline(
  courseSubject: string = '',
  targetSubject: string = '',
  categories: Array<{ name: string; name_en?: string; name_ar?: string; slug?: string }> = []
): boolean {
  if (!targetSubject || targetSubject === 'all') return true;
  const cs = courseSubject.trim().toLowerCase();
  const ts = targetSubject.trim().toLowerCase();
  if (!cs) return false;
  if (cs === ts || cs.includes(ts) || ts.includes(cs)) return true;

  const matchedCat = categories.find(
    (cat) =>
      cat.name?.toLowerCase() === ts ||
      cat.name_en?.toLowerCase() === ts ||
      cat.name_ar?.toLowerCase() === ts ||
      cat.slug?.toLowerCase() === ts
  );
  if (matchedCat) {
    const catName = matchedCat.name.toLowerCase();
    return (
      cs === catName ||
      cs.includes(catName) ||
      catName.includes(cs) ||
      (matchedCat.slug ? cs.includes(matchedCat.slug.toLowerCase()) : false)
    );
  }
  return false;
}


