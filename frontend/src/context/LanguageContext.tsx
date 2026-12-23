'use client';

import React, { createContext, useContext, useEffect, useMemo, useCallback } from 'react';
import {
  type SupportedLang,
  type Dictionary,
  type TranslationKey,
  fa,
} from '@/locales';
import { toLocaleDigits } from '@/lib/data';

export interface LanguageContextType {
  currentLang: SupportedLang;
  setLanguage: (lang: SupportedLang) => void;
  dict: Dictionary;
  t: (key: TranslationKey | string, fallback?: string) => string;
  isRtl: boolean;
  dir: 'rtl' | 'ltr';
  toLocale: (val: number | string, lang?: SupportedLang) => string;
  localizeHref: (path: string) => string;
}

const LanguageContext = createContext<LanguageContextType | undefined>(undefined);

const ACTIVE_LANG: SupportedLang = 'fa';

export const LanguageProvider: React.FC<{
  children: React.ReactNode;
  initialLang?: SupportedLang;
}> = ({ children }) => {
  useEffect(() => {
    if (typeof document !== 'undefined') {
      document.documentElement.lang = 'fa';
      document.documentElement.dir = 'rtl';
    }
  }, []);

  const localizeHref = useCallback((path: string): string => {
    if (!path) return path;
    if (
      path.startsWith('http://') ||
      path.startsWith('https://') ||
      path.startsWith('#') ||
      path.startsWith('mailto:') ||
      path.startsWith('tel:') ||
      path.startsWith('javascript:') ||
      path.startsWith('/api') ||
      path.startsWith('/stream') ||
      path.startsWith('/_next') ||
      path.startsWith('/static') ||
      path.startsWith('/images') ||
      path.startsWith('/fonts') ||
      path.startsWith('/audio') ||
      path.startsWith('/videos') ||
      path.startsWith('/sample-books')
    ) {
      return path;
    }
    const clean = path.replace(/^\/(fa|en|ar)(\/|$)/, '/') || '/';
    return clean.startsWith('/') ? clean : `/${clean}`;
  }, []);

  const setLanguage = useCallback((_lang: SupportedLang) => {
    // Persian-only production mode
    if (typeof document !== 'undefined') {
      document.documentElement.lang = 'fa';
      document.documentElement.dir = 'rtl';
    }
  }, []);

  const toLocale = useCallback((val: number | string, _lang?: SupportedLang): string => {
    return toLocaleDigits(val, 'fa');
  }, []);

  const t = useCallback((key: TranslationKey | string, fallback?: string): string => {
    const translation = (fa as Record<string, string>)[key];
    return translation !== undefined ? translation : (fallback || String(key));
  }, []);

  const value = useMemo<LanguageContextType>(
    () => ({
      currentLang: ACTIVE_LANG,
      setLanguage,
      dict: fa,
      isRtl: true,
      dir: 'rtl',
      toLocale,
      t,
      localizeHref,
    }),
    [setLanguage, toLocale, t, localizeHref]
  );

  return (
    <LanguageContext.Provider value={value}>
      {children}
    </LanguageContext.Provider>
  );
};

export const lookupDictionary = (dict: Dictionary, key: string): string | undefined =>
  (dict as Record<string, string | undefined>)[key];

export const useLanguage = (): LanguageContextType => {
  const context = useContext(LanguageContext);
  if (!context) {
    throw new Error('useLanguage must be used within a LanguageProvider');
  }
  return context;
};

export const useLocalizedPath = () => {
  const { localizeHref, currentLang, isRtl } = useLanguage();
  return { localizeHref, currentLang, isRtl };
};
