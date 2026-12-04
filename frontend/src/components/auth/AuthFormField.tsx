'use client';

import React, { useState } from 'react';
import { AlertCircle, Eye, EyeOff, CheckCircle2 } from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';
import { isIranianMobile } from '@/lib/iranValidation';

interface AuthFormFieldProps {
  label: string;
  name: string;
  type?: string;
  placeholder?: string;
  value: string;
  onChange: (val: string) => void;
  error?: string;
  required?: boolean;
  icon?: React.ReactNode;
  autoComplete?: string;
  dir?: 'rtl' | 'ltr';
  inputMode?: React.HTMLAttributes<HTMLInputElement>['inputMode'];
  pattern?: string;
}

export function AuthFormField({
  label,
  name,
  type = 'text',
  placeholder,
  value,
  onChange,
  error,
  required = false,
  icon,
  autoComplete,
  dir,
  inputMode,
  pattern,
}: AuthFormFieldProps) {
  const [showPassword, setShowPassword] = useState(false);
  const { isRtl } = useLanguage();
  const isPasswordField = type === 'password';
  const isPhoneField = type === 'tel' || name.includes('phone');
  const isValidIranPhone = isPhoneField && isIranianMobile(value);
  const effectiveType = isPasswordField ? (showPassword ? 'text' : 'password') : type;
  const alignLtrPlaceholderRtl = isRtl && dir === 'ltr';

  return (
    <div className="space-y-1 text-start">
      <label
        htmlFor={name}
        className="block text-xs sm:text-sm font-bold text-zinc-700 dark:text-zinc-300"
      >
        {label}
        {required && <span className="text-red-500 ms-1">*</span>}
      </label>

      <div className="relative">
        {icon && (
          <div className="absolute start-3 top-1/2 -translate-y-1/2 text-zinc-400 pointer-events-none flex items-center">
            {icon}
          </div>
        )}

        <input
          id={name}
          name={name}
          type={effectiveType}
          placeholder={placeholder}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          required={required}
          autoComplete={autoComplete}
          dir={dir}
          inputMode={inputMode}
          pattern={pattern}
          className={`w-full py-2.5 text-base sm:text-sm rounded-xl border bg-[#FAF8F5]/70 dark:bg-[#141210] focus:bg-white dark:focus:bg-[#181614] font-medium transition-[border-color,background-color,box-shadow] outline-none focus:ring-2 ${
            isPhoneField ? 'font-num tabular-nums' : ''
          } ${
            alignLtrPlaceholderRtl ? 'placeholder:text-end' : ''
          } ${
            alignLtrPlaceholderRtl
              ? `${icon ? 'pr-9' : 'pr-3.5'} ${isPasswordField || isValidIranPhone ? 'pl-10' : 'pl-3.5'}`
              : `${icon ? 'ps-9' : 'ps-3.5'} ${isPasswordField || isValidIranPhone ? 'pe-10' : 'pe-3.5'}`
          } ${
            error
              ? 'border-red-400 dark:border-red-600 focus:border-red-500 focus:ring-red-500/15'
              : 'border-[#E6DFD5] dark:border-[#2A2622] focus:border-[#B85D36] dark:focus:border-[#E08A63] focus:ring-[#B85D36]/15'
          }`}
        />

        {isValidIranPhone && !error && (
          <div className="absolute end-3 top-1/2 -translate-y-1/2 text-emerald-600 pointer-events-none">
            <CheckCircle2 className="w-4 h-4" />
          </div>
        )}

        {isPasswordField && (
          <button
            type="button"
            onClick={() => setShowPassword(!showPassword)}
            className="absolute end-3 top-1/2 -translate-y-1/2 text-zinc-400 hover:text-zinc-600 dark:hover:text-zinc-200 transition cursor-pointer"
            aria-label={showPassword ? 'پنهان کردن کلمه عبور' : 'نمایش کلمه عبور'}
          >
            {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
          </button>
        )}
      </div>

      {error && (
        <div
          role="alert"
          className="text-red-600 dark:text-red-400 bg-red-50/80 dark:bg-red-950/40 border border-red-200 dark:border-red-900/60 rounded-lg text-xs py-1 px-2.5 flex items-center gap-1.5 mt-1.5"
        >
          <AlertCircle className="w-3.5 h-3.5 shrink-0" />
          <span>{error}</span>
        </div>
      )}
    </div>
  );
}
