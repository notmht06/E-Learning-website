'use client';

import React from 'react';
import Link from 'next/link';
import { AnimatePresence, motion } from 'motion/react';
import { BookOpen, CheckCircle2, ArrowRight } from 'lucide-react';
import { useAuthForm } from '@/hooks/useAuthForm';
import { useLanguage } from '@/context/LanguageContext';
import { AuthTabs } from '@/components/auth/AuthTabs';
import { LoginForm } from '@/components/auth/LoginForm';
import { RegisterForm } from '@/components/auth/RegisterForm';
import { OtpVerificationForm } from '@/components/auth/OtpVerificationForm';

function LoginContent() {
  const { localizeHref, dict } = useLanguage();
  const {
    activeTab,
    switchTab,
    authMode,
    setAuthMode,
    step,
    setStep,
    fullName,
    setFullName,
    phone,
    setPhone,
    password,
    setPassword,
    confirmPassword,
    setConfirmPassword,
    mockCode,
    expiresIn,
    errors,
    isSubmitting,
    handleLoginSubmit,
    handleRegisterSubmit,
    handleDirectPasswordRegister,
    handleVerifyOtpCode,
    handleResendOtp,
  } = useAuthForm();

  return (
    <div className="min-h-screen flex items-center justify-center p-4 sm:p-6 bg-[#F7F4EF] dark:bg-[#1F1A17] text-zinc-900 dark:text-zinc-100 transition-colors">
      <div className="bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] rounded-[28px] max-w-4xl w-full overflow-hidden shadow-xl grid grid-cols-1 md:grid-cols-12 text-start">
        {/* Right Scholarly Welcome Panel (RTL start column) */}
        <div className="md:col-span-5 bg-[#FBF0EB] dark:bg-[#241B16] border-b md:border-b-0 md:border-e border-[#E6DFD5] dark:border-[#2A2622] p-6 sm:p-8 flex flex-col justify-between gap-6">
          <div className="space-y-4">
            <Link
              href={localizeHref('/')}
              className="inline-flex items-center gap-2 text-xs font-bold text-[#B85D36] dark:text-[#E08A63] hover:underline"
            >
              <ArrowRight className="w-3.5 h-3.5 rtl:rotate-0 ltr:rotate-180" />
              <span>بازگشت به صفحه اصلی</span>
            </Link>

            <div className="flex items-center gap-3 pt-1">
              <div className="w-11 h-11 rounded-2xl bg-[#B85D36] text-white flex items-center justify-center shadow-xs shrink-0">
                <BookOpen className="w-5 h-5" />
              </div>
              <div className="min-w-0">
                <h1 className="text-sm sm:text-base font-bold text-[#1F1A17] dark:text-[#FAF7F2] leading-snug">
                  حجت الاسلام دکتر زنجیرزن حسینی
                </h1>
                <p className="text-xs text-[#6E655F] dark:text-[#A89F96]">
                  پرتال پژوهشی و سامانه آموزشی
                </p>
              </div>
            </div>

            <p className="text-xs sm:text-[13px] text-[#4A423C] dark:text-[#D5CEC6] leading-relaxed">
              {step === 'otp_verify'
                ? dict.auth_step_otp_verify_desc
                : activeTab === 'login'
                ? dict.auth_step_login_desc
                : dict.auth_step_register_desc}
            </p>
          </div>

          <ul className="hidden md:space-y-3 md:block text-xs text-[#4A423C] dark:text-[#D5CEC6]">
            {[
              'دسترسی به آرشیو دروس خارج و جلسات صوتی/ویدیویی',
              'تقویم کلاس‌های زنده و یادآوری جلسات پیش‌رو',
              'آزمونک‌های پایان فصل و صدور گواهی‌نامه رسمی',
              'دستیار هوشمند پاسخگویی به پرسش‌های علمی هر درس',
            ].map((item) => (
              <li key={item} className="flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63] shrink-0 mt-0.5" />
                <span className="leading-relaxed">{item}</span>
              </li>
            ))}
          </ul>
        </div>

        {/* Left Form Column */}
        <div className="md:col-span-7 p-6 sm:p-8 md:p-10 flex flex-col justify-center space-y-5">

        {/* Dynamic Step View: OTP verification vs Form with Smooth Motion */}
        <AnimatePresence mode="wait">
          {step === 'otp_verify' ? (
            <motion.div
              key="otp-verify-step"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
            >
              <OtpVerificationForm
                phone={phone}
                fullName={activeTab === 'register' ? fullName : undefined}
                initialExpiresIn={expiresIn}
                mockCode={mockCode}
                onVerify={handleVerifyOtpCode}
                onResend={handleResendOtp}
                onBack={() => setStep('form')}
                isSubmitting={isSubmitting}
                externalError={errors.general}
              />
            </motion.div>
          ) : (
            <motion.div
              key="auth-form-step"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
              className="space-y-4"
            >
              {/* Tab Switcher: Login vs Register */}
              <AuthTabs
                activeTab={activeTab}
                onTabChange={switchTab}
                loginLabel={dict.auth_tab_login}
                registerLabel={dict.auth_tab_register}
              />

              {/* Dynamic Form View */}
              <AnimatePresence mode="popLayout" initial={false}>
                {activeTab === 'login' ? (
                  <motion.div
                    key="login-tab"
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -4 }}
                    transition={{ duration: 0.14, ease: [0.22, 1, 0.36, 1] }}
                  >
                    <LoginForm
                      phone={phone}
                      password={password}
                      errors={errors}
                      isSubmitting={isSubmitting}
                      authMode={authMode}
                      onToggleAuthMode={setAuthMode}
                      onPhoneChange={setPhone}
                      onPasswordChange={setPassword}
                      onSubmit={handleLoginSubmit}
                    />
                  </motion.div>
                ) : (
                  <motion.div
                    key="register-tab"
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -4 }}
                    transition={{ duration: 0.14, ease: [0.22, 1, 0.36, 1] }}
                  >
                    <RegisterForm
                      fullName={fullName}
                      phone={phone}
                      password={password}
                      confirmPassword={confirmPassword}
                      errors={errors}
                      isSubmitting={isSubmitting}
                      onFullNameChange={setFullName}
                      onPhoneChange={setPhone}
                      onPasswordChange={setPassword}
                      onConfirmPasswordChange={setConfirmPassword}
                      onSubmit={handleRegisterSubmit}
                    />
                  </motion.div>
                )}
              </AnimatePresence>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Back to Homepage Footer (mobile) */}
        <div className="text-center pt-2 md:hidden">
          <Link
            href={localizeHref('/')}
            className="text-xs sm:text-sm font-bold text-[#B85D36] dark:text-[#E08A63] px-3 py-1.5 rounded-xl hover:bg-[#FBF0EB] dark:hover:bg-[#211E1B] transition-colors inline-flex items-center gap-1"
          >
            <span>{dict.auth_back_to_home}</span>
          </Link>
        </div>
        </div>
      </div>
    </div>
  );
}

export default function LoginPage() {
  return (
    <React.Suspense fallback={null}>
      <LoginContent />
    </React.Suspense>
  );
}
