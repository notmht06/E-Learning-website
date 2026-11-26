'use client';

import React from 'react';
import { User, Smartphone, AlertCircle, Loader2, KeyRound } from 'lucide-react';
import { AuthFormField } from './AuthFormField';
import { AuthFieldErrors } from '@/hooks/useAuthForm';
import { useLanguage } from '@/context/LanguageContext';

interface RegisterFormProps {
  fullName: string;
  phone: string;
  password?: string;
  confirmPassword?: string;
  errors: AuthFieldErrors;
  isSubmitting: boolean;
  onFullNameChange: (val: string) => void;
  onPhoneChange: (val: string) => void;
  onPasswordChange?: (val: string) => void;
  onConfirmPasswordChange?: (val: string) => void;
  onSubmit: (e: React.FormEvent) => void;
}

export function RegisterForm({
  fullName,
  phone,
  errors,
  isSubmitting,
  onFullNameChange,
  onPhoneChange,
  onSubmit,
}: RegisterFormProps) {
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

      <AuthFormField
        label={dict.auth_name_label}
        name="register_name"
        type="text"
        placeholder={dict.auth_name_placeholder}
        value={fullName}
        onChange={onFullNameChange}
        error={errors.fullName}
        required
        autoComplete="name"
        icon={<User className="w-4 h-4" />}
      />

      <AuthFormField
        label={dict.auth_phone_label}
        name="register_phone"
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

      <p className="text-[11px] text-zinc-500 dark:text-zinc-400 text-center leading-relaxed px-2">
        کد تأیید یکبارمصرف به شماره همراه شما پیامک می‌شود تا صحت شماره احراز شود.
      </p>

      <div className="pt-1 space-y-2">
        <button
          type="submit"
          disabled={isSubmitting}
          className="w-full py-3 px-4 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs sm:text-sm font-bold shadow-xs active:scale-95 transition cursor-pointer flex items-center justify-center gap-2 disabled:opacity-60 disabled:cursor-not-allowed"
        >
          {isSubmitting ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              <span>{dict.auth_otp_sending}</span>
            </>
          ) : (
            <>
              <KeyRound className="w-4 h-4" />
              <span>{dict.auth_register_otp_submit}</span>
            </>
          )}
        </button>
      </div>
    </form>
  );
}

export default RegisterForm;
