import { fa } from './fa';
import type { SupportedLang, Dictionary, TranslationKey } from './types';

export * from './types';
export { fa };
export const ar: Dictionary = fa;
export const en: Dictionary = fa;

export const dictionaries: Record<SupportedLang, Dictionary> = {
  fa,
  ar: fa,
  en: fa,
};

/** پل سازگاری معکوس برای ایمپورت‌های i18nDict */
export const i18nDict: Record<SupportedLang, Dictionary> = dictionaries;

/** دریافت مستقیم دیکشنری فارسی */
export function getDictionary(_lang?: SupportedLang): Dictionary {
  return fa;
}

/** ساخت متد ترجمه مستقل برای استفاده خارج از کامپوننت‌های ری‌اکت */
export function createTranslator(_lang?: SupportedLang) {
  return function t(key: TranslationKey | string, fallback?: string): string {
    return (fa as Record<string, string>)[key] || fallback || key;
  };
}
