'use client';

import React from 'react';
import { motion } from 'motion/react';
import { Smartphone, Lock, AlertCircle, Loader2, KeyRound } from 'lucide-react';
import { AuthFormField } from './AuthFormField';
import { AuthFieldErrors, AuthMode } from '@/hooks/useAuthForm';
import { useLanguage } from '@/context/LanguageContext';

interface LoginFormProps {
  phone: string;
  password: string;
  errors: AuthFieldErrors;
  isSubmitting: boolean;
  onPhoneChange: (val: string) => void;
  onPasswordChange: (val: string) => void;
  onSubmit: (e: React.FormEvent) => void;
  authMode?: AuthMode;
  onToggleAuthMode?: (mode: AuthMode) => void;
}

export function LoginForm({
  phone,
  password,
  errors,
  isSubmitting,
  onPhoneChange,
  onPasswordChange,
  onSubmit,
  authMode = 'password',
  onToggleAuthMode,
}: LoginFormProps) {
  const { dict } = useLanguage();

  return (
    <form onSubmit={onSubmit} className="space-y-4 text-start">
      {errors.general && (
        <div
          role="alert"
          className="text-red-600 dark:text-red-400 bg-red-50/80 dark:bg-red-950/40 border border-red-200 dark:border-red-900/60 rounded-xl text-xs py-2 px-3 flex items-center gap-2"
        >
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{errors.general}</span>
        </div>
      )}

      {/* Mode Switcher pill */}
      {onToggleAuthMode && (
        <div className="flex items-center justify-between p-1 bg-[#EFECE5] dark:bg-[#211E1B] rounded-xl text-xs">
          <button
            type="button"
            onClick={() => onToggleAuthMode('password')}
            className={`relative flex-1 py-2 px-3 rounded-lg font-bold transition-colors cursor-pointer flex items-center justify-center gap-1.5 ${
              authMode === 'password'
                ? 'text-[#B85D36] dark:text-[#E08A63]'
                : 'text-[#6E655F] dark:text-[#A89F96] hover:text-[#1F1A17] dark:hover:text-zinc-200'
            }`}
          >
            {authMode === 'password' && (
              <motion.span
                layoutId="loginModePill"
                transition={{ type: 'spring', stiffness: 420, damping: 34 }}
                className="pointer-events-none absolute inset-0 rounded-lg bg-white dark:bg-[#181614] shadow-2xs"
              />
            )}
            <span className="relative z-10 inline-flex items-center gap-1.5">
              <Lock className="w-3.5 h-3.5" />
              <span>{dict.auth_password_login_mode}</span>
            </span>
          </button>
          <button
            type="button"
            onClick={() => onToggleAuthMode('otp')}
            className={`relative flex-1 py-2 px-3 rounded-lg font-bold transition-colors cursor-pointer flex items-center justify-center gap-1.5 ${
              authMode === 'otp'
                ? 'text-[#B85D36] dark:text-[#E08A63]'
                : 'text-[#6E655F] dark:text-[#A89F96] hover:text-[#1F1A17] dark:hover:text-zinc-200'
            }`}
          >
            {authMode === 'otp' && (
              <motion.span
                layoutId="loginModePill"
                transition={{ type: 'spring', stiffness: 420, damping: 34 }}
                className="pointer-events-none absolute inset-0 rounded-lg bg-white dark:bg-[#181614] shadow-2xs"
              />
            )}
            <span className="relative z-10 inline-flex items-center gap-1.5">
              <KeyRound className="w-3.5 h-3.5" />
              <span>{dict.auth_otp_login_mode}</span>
            </span>
          </button>
        </div>
      )}

      <AuthFormField
        label={dict.auth_phone_label}
        name="login_phone"
        type="tel"
        placeholder={dict.auth_phone_placeholder}
        value={phone}
        onChange={onPhoneChange}
        error={errors.phone}
        required
        autoComplete="tel"
        inputMode="tel"
        dir="ltr"
        icon={<Smartphone className="w-4 h-4" />}
      />

      {authMode === 'password' ? (
        <AuthFormField
          label={dict.auth_password_label}
          name="login_password"
          type="password"
          placeholder="••••••••"
          value={password}
          onChange={onPasswordChange}
          error={errors.password}
          required
          autoComplete="current-password"
          dir="ltr"
          icon={<Lock className="w-4 h-4" />}
        />
      ) : (
        <div className="p-3 rounded-xl bg-[#B85D36]/5 dark:bg-[#E08A63]/10 border border-[#B85D36]/20 dark:border-[#E08A63]/25 text-xs text-zinc-600 dark:text-zinc-400 flex items-center gap-2">
          <KeyRound className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63] shrink-0" />
          <span>{dict.auth_otp_login_notice}</span>
        </div>
      )}

      <button
        type="submit"
        disabled={isSubmitting}
        className="w-full py-3 px-4 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs sm:text-sm font-bold shadow-xs active:scale-95 transition cursor-pointer flex items-center justify-center gap-2 disabled:opacity-60 disabled:cursor-not-allowed"
      >
        {isSubmitting ? (
          <>
            <Loader2 className="w-4 h-4 animate-spin" />
            <span>
              {authMode === 'otp'
                ? dict.auth_otp_sending
                : dict.auth_login_submitting}
            </span>
          </>
        ) : (
          <span>
            {authMode === 'otp'
              ? dict.auth_otp_login_btn
              : dict.auth_login_submit_btn}
          </span>
        )}
      </button>
    </form>
  );
}

export default LoginForm;
