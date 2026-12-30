'use client';

import React, { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import {
  UserCheck,
  Mail,
  Phone,
  KeyRound,
  Award,
  CheckCircle2,
  AlertCircle,
  Loader2,
  FileBadge,
  Camera,
  GraduationCap,
  BookOpen,
  MapPin,
  Plus,
  Trash2,
  Check,
  Building,
  Upload,
} from 'lucide-react';
import { toast } from 'sonner';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { useAuth } from '@/context/AuthContext';
import { useLanguage } from '@/context/LanguageContext';
import { triggerTactileHaptic } from '@/lib/haptics';
import {
  isIranianMobile,
  isNationalId,
  isPostalCode,
  normalizeIranianDigits,
  normalizeIranianMobile,
  normalizePostalCode,
} from '@/lib/iranValidation';

export interface UserAddress {
  id: string;
  recipientName: string;
  phone: string;
  province: string;
  city: string;
  postalCode: string;
  address: string;
  isDefault: boolean;
}

export function DashboardSettingsTab() {
  const { user, updateProfile, uploadAvatar } = useAuth();
  const { dict, toLocale } = useLanguage();

  // Active section tabs: 'identity' | 'education' | 'addresses' | 'security'
  const [activeSection, setActiveSection] = useState<'identity' | 'education' | 'addresses' | 'security'>('identity');

  // Education sub-tab: 'academic' | 'hawzah'
  const [eduSubTab, setEduSubTab] = useState<'academic' | 'hawzah'>('academic');

  // Profile fields state
  const [fullName, setFullName] = useState(user?.full_name || user?.name || '');
  const [email, setEmail] = useState(user?.email || '');
  const [nationalCode, setNationalCode] = useState('');
  const [gender, setGender] = useState<'male' | 'female'>('male');
  const [fatherName, setFatherName] = useState('');
  const [birthDay, setBirthDay] = useState('۱');
  const [birthMonth, setBirthMonth] = useState('فروردین');
  const [birthYear, setBirthYear] = useState('۱۳۷۰');
  const [isSavingProfile, setIsSavingProfile] = useState(false);
  const [profileSuccessMsg, setProfileSuccessMsg] = useState<string | null>(null);

  // Avatar upload state
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [isUploadingAvatar, setIsUploadingAvatar] = useState(false);

  // Education state
  const [academicDegree, setAcademicDegree] = useState('کارشناسی');
  const [academicMajor, setAcademicMajor] = useState('');
  const [academicUniversity, setAcademicUniversity] = useState('');
  const [academicDocName, setAcademicDocName] = useState<string | null>(null);

  const [hawzahLevel, setHawzahLevel] = useState('سطح ۲');
  const [hawzahSchool, setHawzahSchool] = useState('');
  const [hawzahDocName, setHawzahDocName] = useState<string | null>(null);

  // Addresses state
  const [addresses, setAddresses] = useState<UserAddress[]>([]);
  const [isAddressModalOpen, setIsAddressModalOpen] = useState(false);
  const [newAddrRecipient, setNewAddrRecipient] = useState('');
  const [newAddrPhone, setNewAddrPhone] = useState('');
  const [newAddrProvince, setNewAddrProvince] = useState('تهران');
  const [newAddrCity, setNewAddrCity] = useState('تهران');
  const [newAddrPostalCode, setNewAddrPostalCode] = useState('');
  const [newAddrDetail, setNewAddrDetail] = useState('');
  const [newAddrIsDefault, setNewAddrIsDefault] = useState(false);

  // Password fields state
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [isSavingPassword, setIsSavingPassword] = useState(false);
  const [passwordError, setPasswordError] = useState<string | null>(null);

  // Hydrate local state from user and localStorage
  useEffect(() => {
    if (user) {
      setFullName(user.full_name || user.name || '');
      setEmail(user.email || '');
    }
    if (typeof window !== 'undefined') {
      try {
        const savedMeta = localStorage.getItem('zan_profile_meta');
        if (savedMeta) {
          const m = JSON.parse(savedMeta);
          if (m.nationalCode) setNationalCode(m.nationalCode);
          if (m.gender) setGender(m.gender);
          if (m.fatherName) setFatherName(m.fatherName);
          if (m.birthDay) setBirthDay(m.birthDay);
          if (m.birthMonth) setBirthMonth(m.birthMonth);
          if (m.birthYear) setBirthYear(m.birthYear);
          if (m.academicDegree) setAcademicDegree(m.academicDegree);
          if (m.academicMajor) setAcademicMajor(m.academicMajor);
          if (m.academicUniversity) setAcademicUniversity(m.academicUniversity);
          if (m.academicDocName) setAcademicDocName(m.academicDocName);
          if (m.hawzahLevel) setHawzahLevel(m.hawzahLevel);
          if (m.hawzahSchool) setHawzahSchool(m.hawzahSchool);
          if (m.hawzahDocName) setHawzahDocName(m.hawzahDocName);
        }

        const savedAddrs = localStorage.getItem('zan_user_addresses');
        if (savedAddrs) {
          const parsed = JSON.parse(savedAddrs);
          if (Array.isArray(parsed) && parsed.length > 0) {
            setAddresses(parsed);
          }
        }
      } catch (err) {
        console.debug('Failed to read profile meta:', err);
      }
    }
  }, [user]);

  // Handle Avatar Upload
  const handleAvatarSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (!file.type.startsWith('image/')) {
      toast.error('لطفاً یک فایل تصویری (JPG, PNG یا WEBP) انتخاب کنید.');
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      toast.error('حجم تصویر نباید بیشتر از ۵ مگابایت باشد.');
      return;
    }

    setIsUploadingAvatar(true);
    triggerTactileHaptic('tick');

    try {
      await uploadAvatar(file);
      toast.success('تصویر نمایه با موفقیت بارگذاری و ذخیره شد.');
    } catch (err: any) {
      toast.error(err?.message || 'خطا در بارگذاری تصویر نمایه');
    } finally {
      setIsUploadingAvatar(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  // Save Identity Details
  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!fullName.trim()) {
      toast.error('وارد کردن نام و نام خانوادگی الزامی است.');
      return;
    }

    const trimmedNationalCode = nationalCode.trim();
    if (trimmedNationalCode && !isNationalId(trimmedNationalCode)) {
      toast.error('کد ملی ۱۰ رقمی واردشده معتبر نیست.');
      return;
    }

    setIsSavingProfile(true);
    setProfileSuccessMsg(null);
    triggerTactileHaptic('tick');

    try {
      await updateProfile({
        full_name: fullName.trim(),
        email: email.trim() || undefined,
      });

      if (typeof window !== 'undefined') {
        const meta = {
          nationalCode: trimmedNationalCode ? normalizeIranianDigits(trimmedNationalCode).replace(/[\s-]+/g, '') : '',
          gender,
          fatherName: fatherName.trim(),
          birthDay,
          birthMonth,
          birthYear,
          academicDegree,
          academicMajor: academicMajor.trim(),
          academicUniversity: academicUniversity.trim(),
          academicDocName,
          hawzahLevel,
          hawzahSchool: hawzahSchool.trim(),
          hawzahDocName,
        };
        localStorage.setItem('zan_profile_meta', JSON.stringify(meta));
      }

      setProfileSuccessMsg('مشخصات هویتی و سجلی در سامانه ذخیره شد و در صدور دانشنامه درج خواهد شد.');
      toast.success('مشخصات هویتی به‌روزرسانی شد');
    } catch (err: any) {
      const msg = err?.message || 'خطا در ذخیره مشخصات کاربری';
      toast.error(msg);
    } finally {
      setIsSavingProfile(false);
    }
  };

  // Save Education Details
  const handleSaveEducation = (e: React.FormEvent) => {
    e.preventDefault();
    triggerTactileHaptic('tick');

    if (typeof window !== 'undefined') {
      const existing = localStorage.getItem('zan_profile_meta');
      const prev = existing ? JSON.parse(existing) : {};
      const updated = {
        ...prev,
        academicDegree,
        academicMajor: academicMajor.trim(),
        academicUniversity: academicUniversity.trim(),
        academicDocName,
        hawzahLevel,
        hawzahSchool: hawzahSchool.trim(),
        hawzahDocName,
      };
      localStorage.setItem('zan_profile_meta', JSON.stringify(updated));
    }
    toast.success('سوابق و مدارک تحصیلی ذخیره شد.');
  };

  // Add Address
  const handleAddAddress = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newAddrRecipient.trim() || !newAddrPostalCode.trim() || !newAddrDetail.trim()) {
      toast.error('تکمیل گیرنده، کد پستی ۱۰ رقمی و نشانی الزامی است.');
      return;
    }

    if (!isPostalCode(newAddrPostalCode)) {
      toast.error(dict.ui_10_digit_postal_code_required);
      return;
    }

    if (newAddrPhone.trim() && !isIranianMobile(newAddrPhone)) {
      toast.error(dict.ui_valid_mobile_number_required);
      return;
    }

    const newAddr: UserAddress = {
      id: `addr-${Date.now()}`,
      recipientName: newAddrRecipient.trim(),
      phone: newAddrPhone.trim() ? normalizeIranianMobile(newAddrPhone) : (user?.phone || ''),
      province: newAddrProvince,
      city: newAddrCity,
      postalCode: normalizePostalCode(newAddrPostalCode),
      address: newAddrDetail.trim(),
      isDefault: addresses.length === 0 ? true : newAddrIsDefault,
    };

    let updated = addresses;
    if (newAddr.isDefault) {
      updated = updated.map((a) => ({ ...a, isDefault: false }));
    }
    updated = [...updated, newAddr];

    setAddresses(updated);
    if (typeof window !== 'undefined') {
      localStorage.setItem('zan_user_addresses', JSON.stringify(updated));
    }

    toast.success('نشانی پستی جدید ثبت شد.');
    setIsAddressModalOpen(false);
    setNewAddrRecipient('');
    setNewAddrPhone('');
    setNewAddrPostalCode('');
    setNewAddrDetail('');
    setNewAddrIsDefault(false);
  };

  // Set Address as Default
  const handleSetDefaultAddress = (id: string) => {
    const updated = addresses.map((a) => ({
      ...a,
      isDefault: a.id === id,
    }));
    setAddresses(updated);
    if (typeof window !== 'undefined') {
      localStorage.setItem('zan_user_addresses', JSON.stringify(updated));
    }
    toast.success('آدرس پیش‌فرض ارسال تنظیم شد.');
  };

  // Delete Address
  const handleDeleteAddress = (id: string) => {
    const updated = addresses.filter((a) => a.id !== id);
    if (updated.length > 0 && !updated.some((a) => a.isDefault)) {
      updated[0].isDefault = true;
    }
    setAddresses(updated);
    if (typeof window !== 'undefined') {
      localStorage.setItem('zan_user_addresses', JSON.stringify(updated));
    }
    toast.success('نشانی پستی حذف شد.');
  };

  // Save Password
  const handleSavePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setPasswordError(null);

    if (!newPassword || newPassword.length < 6) {
      setPasswordError('کلمه عبور جدید باید حداقل ۶ کاراکتر باشد.');
      return;
    }

    if (newPassword !== confirmPassword) {
      setPasswordError('کلمه عبور جدید با تکرار آن همخوانی ندارد.');
      return;
    }

    setIsSavingPassword(true);
    triggerTactileHaptic('tick');

    try {
      await updateProfile({
        password: newPassword,
        current_password: currentPassword || undefined,
      });
      toast.success('کلمه عبور جدید ثبت شد');
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
    } catch (err: any) {
      const msg = err?.message || 'خطا در تغییر کلمه عبور';
      setPasswordError(msg);
      toast.error(msg);
    } finally {
      setIsSavingPassword(false);
    }
  };

  return (
    <div className="space-y-8 text-start max-w-5xl mx-auto">
      {/* 1. Header Banner with Avatar & Basic Identity */}
      <div className="surface-card rounded-[20px] p-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          {/* Avatar Upload Bubble */}
          <div className="relative group shrink-0">
            <div className="w-16 h-16 rounded-2xl bg-[#B85D36]/10 dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] flex items-center justify-center border border-[#B85D36]/20 overflow-hidden shadow-xs">
              {user?.avatar || user?.avatar_url ? (
                <img
                  src={user.avatar || user.avatar_url}
                  alt={fullName}
                  className="w-full h-full object-cover"
                  onError={(e) => {
                    (e.currentTarget as HTMLElement).style.display = 'none';
                  }}
                />
              ) : (
                <UserCheck className="w-8 h-8" />
              )}
            </div>

            <motion.button
              type="button"
              whileHover={{ scale: 1.08 }}
              whileTap={{ scale: 0.92 }}
              disabled={isUploadingAvatar}
              onClick={() => fileInputRef.current?.click()}
              className="absolute -bottom-1 -end-1 w-7 h-7 rounded-xl bg-[#B85D36] dark:bg-[#E08A63] text-white flex items-center justify-center hover:opacity-90 transition shadow-md cursor-pointer disabled:opacity-50"
              title="بارگذاری تصویر نمایه"
            >
              {isUploadingAvatar ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <Camera className="w-3.5 h-3.5" />
              )}
            </motion.button>
            <input
              ref={fileInputRef}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={handleAvatarSelect}
              className="hidden"
            />
          </div>

          <div>
            <h2 className="text-base font-bold text-[#1F1A17] dark:text-[#F7F4EF]">
              {fullName.trim() || 'دانشجوی حکمت و معارف عقلی'}
            </h2>
            <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-0.5 leading-relaxed">
              شماره شناسه حساب: <span className="font-mono">{user?.phone || '—'}</span>
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-[#E6DFD5] dark:border-[#22242A] text-xs font-mono text-[#B85D36] dark:text-[#E08A63]">
          <FileBadge className="w-4 h-4" />
          <span>احراز هویت دانشنامه</span>
        </div>
      </div>

      {/* 2. Primary Sub-Navigation Tabs */}
      <div className="flex items-center gap-2 border-b border-[#E6DFD5] dark:border-[#22242A] pb-1.5 overflow-x-auto">
        {(
          [
            { id: 'identity', label: 'مشخصات فردی و سجلی', icon: Award },
            { id: 'education', label: 'مدارک و سوابق تحصیلی', icon: GraduationCap },
            { id: 'addresses', label: 'دفترچه نشانی‌های پستی', icon: MapPin },
            { id: 'security', label: 'کلمه عبور و امنیت', icon: KeyRound },
          ] as const
        ).map((tab) => {
          const Icon = tab.icon;
          const isActive = activeSection === tab.id;
          return (
            <motion.button
              key={tab.id}
              type="button"
              whileTap={{ scale: 0.97 }}
              onClick={() => setActiveSection(tab.id)}
              className={`relative flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold transition-colors cursor-pointer shrink-0 ${
                isActive
                  ? 'text-white'
                  : 'text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800/60'
              }`}
            >
              {isActive && (
                <motion.span
                  layoutId="settings-subnav-pill"
                  transition={{ type: 'spring', stiffness: 420, damping: 34 }}
                  className="absolute inset-0 rounded-xl bg-[#B85D36] dark:bg-[#E08A63] shadow-xs"
                  aria-hidden="true"
                />
              )}
              <Icon className="w-4 h-4 relative z-10" />
              <span className="relative z-10">{tab.label}</span>
            </motion.button>
          );
        })}
      </div>

      {/* 3. Tab Contents */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
        {/* Main Column (7 cols) */}
        <div className="lg:col-span-7 space-y-6">
          <AnimatePresence mode="wait">
            {/* TAB 1: IDENTITY & CIVIL REGISTRATION */}
            {activeSection === 'identity' && (
              <motion.div
                key="identity"
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
                className="surface-card rounded-[20px] p-6 space-y-5"
              >
              <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
                <Award className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
                <span>مشخصات هویتی جهت درج بر روی مدارک رسمی کرسی</span>
              </h3>

              {profileSuccessMsg && (
                <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-800/40 text-emerald-800 dark:text-emerald-300 text-xs flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
                  <span>{profileSuccessMsg}</span>
                </div>
              )}

              <form onSubmit={handleSaveProfile} className="space-y-4">
                {/* Full Name */}
                <div>
                  <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                    نام و نام خانوادگی رسمی (دقیق مطابق با شناسنامه) *
                  </label>
                  <input
                    type="text"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="مثال: سید محمد موسوی"
                    required
                    className="w-full px-3.5 py-2.5 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-[#E6DFD5] dark:border-[#22242A] text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-[#B85D36] dark:focus:border-[#E08A63] transition-colors"
                  />
                  <p className="text-[11px] text-zinc-500 mt-1">
                    از درج پیشوندها و پسوندهای غیررسمی خودداری نمایید تا مدرک استعلام‌پذیر باشد.
                  </p>
                </div>

                {/* National Code & Father Name */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                      کد ملی (۱۰ رقم)
                    </label>
                    <input
                      type="text"
                      inputMode="numeric"
                      maxLength={12}
                      value={nationalCode}
                      onChange={(e) => setNationalCode(e.target.value)}
                      placeholder="۰۰۱۲۳۴۵۶۷۸"
                      dir="ltr"
                      className="w-full px-3.5 py-2.5 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-[#E6DFD5] dark:border-[#22242A] text-base sm:text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-[#B85D36] dark:focus:border-[#E08A63] transition-colors font-mono tabular-nums"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                      نام پدر
                    </label>
                    <input
                      type="text"
                      value={fatherName}
                      onChange={(e) => setFatherName(e.target.value)}
                      placeholder="مثال: علی"
                      className="w-full px-3.5 py-2.5 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-[#E6DFD5] dark:border-[#22242A] text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-[#B85D36] dark:focus:border-[#E08A63] transition-colors"
                    />
                  </div>
                </div>

                {/* Gender Radio */}
                <div>
                  <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-2">
                    جنسیت
                  </label>
                  <div className="flex items-center gap-6">
                    <label className="flex items-center gap-2 cursor-pointer text-xs text-zinc-700 dark:text-zinc-300">
                      <input
                        type="radio"
                        name="gender"
                        checked={gender === 'male'}
                        onChange={() => setGender('male')}
                        className="accent-[#B85D36] dark:accent-[#E08A63]"
                      />
                      <span>برادر (مرد)</span>
                    </label>

                    <label className="flex items-center gap-2 cursor-pointer text-xs text-zinc-700 dark:text-zinc-300">
                      <input
                        type="radio"
                        name="gender"
                        checked={gender === 'female'}
                        onChange={() => setGender('female')}
                        className="accent-[#B85D36] dark:accent-[#E08A63]"
                      />
                      <span>خواهر (زن)</span>
                    </label>
                  </div>
                </div>

                {/* Birth Date (Day / Month / Year Dropdowns) */}
                <div>
                  <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                    تاریخ تولد (شمسی)
                  </label>
                  <div className="grid grid-cols-3 gap-3">
                    <select
                      value={birthDay}
                      onChange={(e) => setBirthDay(e.target.value)}
                      className="px-3 py-2.5 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-[#E6DFD5] dark:border-[#22242A] text-xs text-zinc-900 dark:text-zinc-100 focus:outline-none"
                    >
                      {Array.from({ length: 31 }, (_, i) => String(i + 1)).map((d) => (
                        <option key={d} value={d}>
                          {toLocale(d)}
                        </option>
                      ))}
                    </select>

                    <select
                      value={birthMonth}
                      onChange={(e) => setBirthMonth(e.target.value)}
                      className="px-3 py-2.5 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-[#E6DFD5] dark:border-[#22242A] text-xs text-zinc-900 dark:text-zinc-100 focus:outline-none"
                    >
                      {['فروردین', 'اردیبهشت', 'خرداد', 'تیر', 'مرداد', 'شهریور', 'مهر', 'آبان', 'آذر', 'دی', 'بهمن', 'اسفند'].map((m) => (
                        <option key={m} value={m}>
                          {m}
                        </option>
                      ))}
                    </select>

                    <select
                      value={birthYear}
                      onChange={(e) => setBirthYear(e.target.value)}
                      className="px-3 py-2.5 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-[#E6DFD5] dark:border-[#22242A] text-xs text-zinc-900 dark:text-zinc-100 focus:outline-none font-mono"
                    >
                      {Array.from({ length: 70 }, (_, i) => String(1335 + i)).map((y) => (
                        <option key={y} value={y}>
                          {toLocale(y)}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                {/* Email */}
                <div>
                  <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                    رایانامه (ایمیل)
                  </label>
                  <input
                    type="email"
                    inputMode="email"
                    autoComplete="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="student@example.com"
                    dir="ltr"
                    className="w-full px-3.5 py-2.5 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-[#E6DFD5] dark:border-[#22242A] text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-[#B85D36] dark:focus:border-[#E08A63] transition-colors font-mono"
                  />
                  <p className="text-[11px] text-zinc-500 mt-1">
                    نسخه الکترونیک گواهی‌نامه پایان دوره به این نشانی نیز ارسال می‌شود.
                  </p>
                </div>

                {/* Phone Read-Only */}
                <div>
                  <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                    شماره تلفن همراه (شناسه یکتای حساب)
                  </label>
                  <div className="flex items-center gap-2 px-3.5 py-2.5 rounded-xl bg-zinc-100/70 dark:bg-zinc-900/60 border border-zinc-200 dark:border-zinc-800 text-sm text-zinc-500 font-mono" dir="ltr">
                    <Phone className="w-4 h-4 text-zinc-400" />
                    <span className="tabular-nums">{user?.phone || '—'}</span>
                    <span className="ms-auto text-[11px] text-emerald-600 dark:text-emerald-400 font-sans font-medium">
                      تاییدشده
                    </span>
                  </div>
                </div>

                <div className="pt-2">
                  <button
                    type="submit"
                    disabled={isSavingProfile}
                    className="w-full py-2.5 px-4 rounded-xl bg-[#B85D36] hover:bg-[#724423] dark:bg-[#E08A63] dark:hover:bg-[#b07835] text-white text-xs font-bold transition-all active:scale-[0.985] shadow-xs flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
                  >
                    {isSavingProfile && <Loader2 className="w-4 h-4 animate-spin" />}
                    <span>ذخیره تغییرات مشخصات هویتی</span>
                  </button>
                </div>
              </form>
            </motion.div>
          )}

          {/* TAB 2: EDUCATION (ACADEMIC & HAWZAH) */}
          {activeSection === 'education' && (
            <motion.div
              key="education"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
              className="surface-card rounded-[20px] p-6 space-y-5"
            >
              <div className="flex items-center justify-between border-b border-[#E6DFD5] dark:border-[#22242A] pb-3">
                <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
                  <GraduationCap className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
                  <span>تنظیمات و مدارک تحصیلی</span>
                </h3>

                {/* Sub Tab Switcher: دانشگاهی / حوزوی */}
                <div className="flex items-center bg-[#F7F4EF] dark:bg-[#18191D] p-1 rounded-xl border border-[#E6DFD5] dark:border-[#22242A]">
                  {(
                    [
                      { id: 'academic', label: 'تحصیلات دانشگاهی' },
                      { id: 'hawzah', label: 'تحصیلات حوزوی' },
                    ] as const
                  ).map((sub) => {
                    const isSubActive = eduSubTab === sub.id;
                    return (
                      <motion.button
                        key={sub.id}
                        type="button"
                        whileTap={{ scale: 0.96 }}
                        onClick={() => setEduSubTab(sub.id)}
                        className={`relative px-3 py-1 rounded-lg text-xs font-bold transition-colors cursor-pointer ${
                          isSubActive ? 'text-white' : 'text-zinc-600 dark:text-zinc-400'
                        }`}
                      >
                        {isSubActive && (
                          <motion.span
                            layoutId="edu-subtab-pill"
                            transition={{ type: 'spring', stiffness: 420, damping: 34 }}
                            className="absolute inset-0 rounded-lg bg-[#B85D36] dark:bg-[#E08A63]"
                            aria-hidden="true"
                          />
                        )}
                        <span className="relative z-10">{sub.label}</span>
                      </motion.button>
                    );
                  })}
                </div>
              </div>

              <form onSubmit={handleSaveEducation} className="space-y-4">
                <AnimatePresence mode="wait">
                  {eduSubTab === 'academic' ? (
                    <motion.div
                      key="edu-academic"
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -4 }}
                      transition={{ duration: 0.16, ease: [0.22, 1, 0.36, 1] }}
                      className="space-y-4"
                    >
                    <div>
                      <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                        مقطع تحصیلی دانشگاهی
                      </label>
                      <select
                        value={academicDegree}
                        onChange={(e) => setAcademicDegree(e.target.value)}
                        className="w-full px-3.5 py-2.5 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-[#E6DFD5] dark:border-[#22242A] text-xs text-zinc-900 dark:text-zinc-100 focus:outline-none"
                      >
                        <option value="دیپلم">دیپلم متوسطه</option>
                        <option value="کاردانی">کاردانی (فوق دیپلم)</option>
                        <option value="کارشناسی">کارشناسی (لیسانس)</option>
                        <option value="کارشناسی ارشد">کارشناسی ارشد (فوق لیسانس)</option>
                        <option value="دکتری">دکتری تخصصی (PhD)</option>
                      </select>
                    </div>

                    <div>
                      <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                        رشته تحصیلی
                      </label>
                      <input
                        type="text"
                        value={academicMajor}
                        onChange={(e) => setAcademicMajor(e.target.value)}
                        placeholder="مثال: فلسفه و کلام اسلامی / الهیات / فیزیک"
                        className="w-full px-3.5 py-2.5 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-[#E6DFD5] dark:border-[#22242A] text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-[#B85D36] dark:focus:border-[#E08A63]"
                      />
                    </div>

                    <div>
                      <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                        نام دانشگاه یا پژوهشگاه
                      </label>
                      <input
                        type="text"
                        value={academicUniversity}
                        onChange={(e) => setAcademicUniversity(e.target.value)}
                        placeholder="مثال: دانشگاه تهران / دانشگاه باقرالعلوم"
                        className="w-full px-3.5 py-2.5 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-[#E6DFD5] dark:border-[#22242A] text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-[#B85D36] dark:focus:border-[#E08A63]"
                      />
                    </div>

                    <div>
                      <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                        تصویر آخرین مدرک یا کارت دانشجویی
                      </label>
                      <div className="flex items-center gap-3">
                        <label className="flex items-center gap-2 px-3.5 py-2 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-dashed border-[#B85D36]/40 dark:border-[#E08A63]/40 text-xs font-bold text-[#B85D36] dark:text-[#E08A63] hover:bg-[#B85D36]/5 transition cursor-pointer">
                          <Upload className="w-4 h-4" />
                          <span>انتخاب فایل مدرک</span>
                          <input
                            type="file"
                            accept="image/*,.pdf"
                            onChange={(e) => {
                              const f = e.target.files?.[0];
                              if (f) setAcademicDocName(f.name);
                            }}
                            className="hidden"
                          />
                        </label>
                        {academicDocName && (
                          <span className="text-xs text-zinc-500 font-mono truncate max-w-[200px]">
                            {academicDocName}
                          </span>
                        )}
                      </div>
                    </div>
                    </motion.div>
                  ) : (
                    <motion.div
                      key="edu-hawzah"
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -4 }}
                      transition={{ duration: 0.16, ease: [0.22, 1, 0.36, 1] }}
                      className="space-y-4"
                    >
                    <div>
                      <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                        مقطع و رتبه حوزوی
                      </label>
                      <select
                        value={hawzahLevel}
                        onChange={(e) => setHawzahLevel(e.target.value)}
                        className="w-full px-3.5 py-2.5 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-[#E6DFD5] dark:border-[#22242A] text-xs text-zinc-900 dark:text-zinc-100 focus:outline-none"
                      >
                        <option value="مقدمات">مقدمات (پایه‌های ۱ تا ۳)</option>
                        <option value="سطح ۱">سطح ۱ (پایه‌های ۴ تا ۶ - اتمام لمعه و اصول فقه)</option>
                        <option value="سطح ۲">سطح ۲ (پایه‌های ۷ و ۸ - رسائل و مکاسب)</option>
                        <option value="سطح ۳">سطح ۳ (پایه‌های ۹ و ۱۰ - کفایة الاصول)</option>
                        <option value="سطح ۴">سطح ۴ (رساله علمی و پایان‌نامه سطح ۴)</option>
                        <option value="خارج">حاضر در درس خارج فقه، اصول یا حکمت</option>
                      </select>
                    </div>

                    <div>
                      <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                        نام حوزه علمیه یا مدرسه فقهی
                      </label>
                      <input
                        type="text"
                        value={hawzahSchool}
                        onChange={(e) => setHawzahSchool(e.target.value)}
                        placeholder="مثال: حوزه علمیه قم / مدرسه فیضیه / حوزه علمیه مشهد"
                        className="w-full px-3.5 py-2.5 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-[#E6DFD5] dark:border-[#22242A] text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-[#B85D36] dark:focus:border-[#E08A63]"
                      />
                    </div>

                    <div>
                      <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                        تصویر ارزیابی تحصیلی یا کارت تحصیلی حوزه
                      </label>
                      <div className="flex items-center gap-3">
                        <label className="flex items-center gap-2 px-3.5 py-2 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-dashed border-[#B85D36]/40 dark:border-[#E08A63]/40 text-xs font-bold text-[#B85D36] dark:text-[#E08A63] hover:bg-[#B85D36]/5 transition cursor-pointer">
                          <Upload className="w-4 h-4" />
                          <span>انتخاب فایل مدرک حوزوی</span>
                          <input
                            type="file"
                            accept="image/*,.pdf"
                            onChange={(e) => {
                              const f = e.target.files?.[0];
                              if (f) setHawzahDocName(f.name);
                            }}
                            className="hidden"
                          />
                        </label>
                        {hawzahDocName && (
                          <span className="text-xs text-zinc-500 font-mono truncate max-w-[200px]">
                            {hawzahDocName}
                          </span>
                        )}
                      </div>
                    </div>
                    </motion.div>
                  )}
                </AnimatePresence>

                <div className="pt-2">
                  <button
                    type="submit"
                    className="w-full py-2.5 px-4 rounded-xl bg-[#B85D36] hover:bg-[#724423] dark:bg-[#E08A63] dark:hover:bg-[#b07835] text-white text-xs font-bold transition-all active:scale-[0.985] shadow-xs flex items-center justify-center gap-2 cursor-pointer"
                  >
                    <span>ثبت و تأیید سوابق تحصیلی</span>
                  </button>
                </div>
              </form>
            </motion.div>
          )}

          {/* TAB 3: POSTAL ADDRESSES (دفترچه نشانی‌ها) */}
          {activeSection === 'addresses' && (
            <motion.div
              key="addresses"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
              className="surface-card rounded-[20px] p-6 space-y-5"
            >
              <div className="flex items-center justify-between border-b border-[#E6DFD5] dark:border-[#22242A] pb-3">
                <div>
                  <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
                    <MapPin className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
                    <span>آدرس‌های ارسال پستی کتب و اسناد</span>
                  </h3>
                  <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-0.5">
                    جهت ارسال کتب چاپی استاد، جزوات و دانشنامه‌های رسمی با پست پیشتاز
                  </p>
                </div>

                <motion.button
                  type="button"
                  whileTap={{ scale: 0.96 }}
                  onClick={() => setIsAddressModalOpen(true)}
                  className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white dark:bg-[#E08A63] text-xs font-bold transition shadow-xs cursor-pointer"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>افزودن نشانی جدید</span>
                </motion.button>
              </div>

              {/* Addresses List */}
              {addresses.length === 0 ? (
                <div className="text-center py-8 px-4 rounded-xl border border-dashed border-zinc-200 dark:border-zinc-800 space-y-2">
                  <MapPin className="w-8 h-8 text-zinc-400 mx-auto opacity-40" />
                  <p className="text-xs text-zinc-500">
                    تاکنون هیچ نشانی پستی ثبت نکرده‌اید.
                  </p>
                  <button
                    type="button"
                    onClick={() => setIsAddressModalOpen(true)}
                    className="inline-flex items-center text-xs text-[#B85D36] dark:text-[#E08A63] font-bold rounded-xl border border-[#E6DFD5] dark:border-[#2A2622] bg-white/80 dark:bg-[#181614] px-3 py-1.5 transition-[color,background-color,border-color,transform] duration-200 hover:border-[#B85D36]/55 hover:bg-[#FBF0EB] dark:hover:border-[#E08A63]/55 dark:hover:bg-[#241B16] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/35 cursor-pointer active:scale-95"
                  >
                    ثبت نخستین آدرس پستی
                  </button>
                </div>
              ) : (
                <div className="space-y-3">
                  <AnimatePresence initial={false}>
                    {addresses.map((addr, idx) => (
                      <motion.div
                        key={addr.id}
                        layout
                        initial={{ opacity: 0, y: 8 }}
                        animate={{ opacity: 1, y: 0 }}
                        exit={{ opacity: 0, scale: 0.96 }}
                        transition={{ duration: 0.18, delay: idx * 0.03 }}
                        className={`p-4 rounded-xl border transition-colors ${
                          addr.isDefault
                            ? 'border-[#B85D36] dark:border-[#E08A63] bg-[#B85D36]/5 dark:bg-[#E08A63]/5'
                            : 'border-zinc-200 dark:border-zinc-800 bg-[#F7F4EF] dark:bg-[#18191D]'
                        }`}
                      >
                      <div className="flex items-start justify-between gap-3 mb-2">
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-bold text-zinc-900 dark:text-zinc-100">
                            {addr.recipientName}
                          </span>
                          <span className="text-xs font-mono text-zinc-500">
                            ({addr.phone})
                          </span>
                          {addr.isDefault && (
                            <span className="text-[10px] px-2 py-0.5 rounded-md bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 font-bold border border-emerald-500/20">
                              آدرس پیش‌فرض ارسال
                            </span>
                          )}
                        </div>

                        <div className="flex items-center gap-1">
                          {!addr.isDefault && (
                            <button
                              type="button"
                              onClick={() => handleSetDefaultAddress(addr.id)}
                              className="text-[11px] text-[#B85D36] dark:text-[#E08A63] font-bold px-2 py-1 rounded-lg hover:bg-zinc-200 dark:hover:bg-zinc-800 transition cursor-pointer"
                            >
                              انتخاب به عنوان پیش‌فرض
                            </button>
                          )}
                          <button
                            type="button"
                            onClick={() => handleDeleteAddress(addr.id)}
                            className="p-1 text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/30 rounded-lg transition cursor-pointer"
                            title="حذف نشانی"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </div>

                      <p className="text-xs text-zinc-700 dark:text-zinc-300 leading-relaxed">
                        استان {addr.province}، شهر {addr.city}، {addr.address}
                      </p>
                      <p className="text-[11px] text-zinc-500 mt-1.5 font-mono">
                        کد پستی ۱۰ رقمی: <bdi dir="ltr" className="tabular-nums">{toLocale(addr.postalCode)}</bdi>
                      </p>
                    </motion.div>
                  ))}
                  </AnimatePresence>
                </div>
              )}

              {/* Add Address Modal (Animated Radix Dialog) */}
              <Dialog open={isAddressModalOpen} onOpenChange={setIsAddressModalOpen}>
                <DialogContent className="surface-card rounded-[24px] p-6 max-w-lg w-full shadow-2xl space-y-4">
                  <DialogHeader>
                    <DialogTitle className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2] flex items-center gap-2">
                      <Plus className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
                      <span>ثبت نشانی پستی جدید</span>
                    </DialogTitle>
                  </DialogHeader>

                  <form onSubmit={handleAddAddress} className="space-y-3">
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div>
                        <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1">
                          نام و نام خانوادگی گیرنده *
                        </label>
                        <input
                          type="text"
                          value={newAddrRecipient}
                          onChange={(e) => setNewAddrRecipient(e.target.value)}
                          placeholder="مثال: سید محمد موسوی"
                          required
                          className="w-full px-3 py-2 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-zinc-200 dark:border-zinc-800 text-xs text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-[#B85D36]"
                        />
                      </div>

                      <div>
                        <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1">
                          شماره تماس گیرنده
                        </label>
                        <input
                          type="tel"
                          inputMode="tel"
                          autoComplete="tel"
                          value={newAddrPhone}
                          onChange={(e) => setNewAddrPhone(e.target.value)}
                          placeholder={user?.phone || 'شماره همراه خود را وارد کنید'}
                          dir="ltr"
                          className="w-full px-3 py-2 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-zinc-200 dark:border-zinc-800 text-base sm:text-xs text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-[#B85D36] font-mono tabular-nums placeholder:text-end"
                        />
                      </div>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                      <div>
                        <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1">
                          استان
                        </label>
                        <input
                          type="text"
                          value={newAddrProvince}
                          onChange={(e) => setNewAddrProvince(e.target.value)}
                          className="w-full px-3 py-2 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-zinc-200 dark:border-zinc-800 text-xs text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-[#B85D36]"
                        />
                      </div>

                      <div>
                        <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1">
                          شهر
                        </label>
                        <input
                          type="text"
                          value={newAddrCity}
                          onChange={(e) => setNewAddrCity(e.target.value)}
                          className="w-full px-3 py-2 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-zinc-200 dark:border-zinc-800 text-xs text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-[#B85D36]"
                        />
                      </div>

                      <div>
                        <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1">
                          کد پستی (۱۰ رقم) *
                        </label>
                        <input
                          type="text"
                          inputMode="numeric"
                          autoComplete="postal-code"
                          maxLength={11}
                          value={newAddrPostalCode}
                          onChange={(e) => setNewAddrPostalCode(e.target.value)}
                          placeholder="۱۲۳۴۵۶۷۸۹۰"
                          dir="ltr"
                          required
                          className="w-full px-3 py-2 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-zinc-200 dark:border-zinc-800 text-base sm:text-xs text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-[#B85D36] font-mono tabular-nums placeholder:text-end"
                        />
                      </div>
                    </div>

                    <div>
                      <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1">
                        نشانی دقیق، خیابان، کوچه، پلاک و واحد *
                      </label>
                      <textarea
                        rows={2}
                        value={newAddrDetail}
                        onChange={(e) => setNewAddrDetail(e.target.value)}
                        placeholder="خیابان اصلی، کوچه فرعی، پلاک، زنگ یا واحد"
                        required
                        className="w-full px-3 py-2 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-zinc-200 dark:border-zinc-800 text-xs text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-[#B85D36]"
                      />
                    </div>

                    <label className="flex items-center gap-2 cursor-pointer text-xs text-zinc-700 dark:text-zinc-300">
                      <input
                        type="checkbox"
                        checked={newAddrIsDefault}
                        onChange={(e) => setNewAddrIsDefault(e.target.checked)}
                        className="accent-[#B85D36] dark:accent-[#E08A63]"
                      />
                      <span>تنظیم به عنوان آدرس پیش‌فرض جهت ارسال مرسولات</span>
                    </label>

                    <div className="flex items-center justify-end gap-2 pt-3">
                      <button
                        type="button"
                        onClick={() => setIsAddressModalOpen(false)}
                        className="px-4 py-2 rounded-xl text-xs font-bold text-zinc-500 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition cursor-pointer"
                      >
                        انصراف
                      </button>
                      <button
                        type="submit"
                        className="px-4 py-2 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] dark:bg-[#E08A63] text-white text-xs font-bold transition shadow-xs cursor-pointer"
                      >
                        ثبت آدرس
                      </button>
                    </div>
                  </form>
                </DialogContent>
              </Dialog>
            </motion.div>
          )}

          {/* TAB 4: PASSWORD & SECURITY */}
          {activeSection === 'security' && (
            <motion.div
              key="security"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
              className="surface-card rounded-[20px] p-6 space-y-4"
            >
              <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2 mb-2">
                <KeyRound className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
                <span>تغییر کلمه عبور حساب کاربری</span>
              </h3>

              {passwordError && (
                <div className="mb-4 p-3 rounded-xl bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-800/40 text-rose-800 dark:text-rose-300 text-xs flex items-center gap-2">
                  <AlertCircle className="w-4 h-4 shrink-0 text-rose-600 dark:text-rose-400" />
                  <span>{passwordError}</span>
                </div>
              )}

              <form onSubmit={handleSavePassword} className="space-y-4">
                <div>
                  <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                    کلمه عبور فعلی
                  </label>
                  <input
                    type="password"
                    value={currentPassword}
                    onChange={(e) => setCurrentPassword(e.target.value)}
                    placeholder="••••••••"
                    className="w-full px-3.5 py-2.5 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-[#E6DFD5] dark:border-[#22242A] text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-[#B85D36] dark:focus:border-[#E08A63] transition-colors"
                  />
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                      کلمه عبور جدید (حداقل ۶ نویسه) *
                    </label>
                    <input
                      type="password"
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      placeholder="••••••••"
                      required
                      className="w-full px-3.5 py-2.5 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-[#E6DFD5] dark:border-[#22242A] text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-[#B85D36] dark:focus:border-[#E08A63] transition-colors"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-zinc-700 dark:text-zinc-300 mb-1.5">
                      تکرار کلمه عبور جدید *
                    </label>
                    <input
                      type="password"
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      placeholder="••••••••"
                      required
                      className="w-full px-3.5 py-2.5 rounded-xl bg-[#F7F4EF] dark:bg-[#18191D] border border-[#E6DFD5] dark:border-[#22242A] text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-[#B85D36] dark:focus:border-[#E08A63] transition-colors"
                    />
                  </div>
                </div>

                <div className="pt-2">
                  <button
                    type="submit"
                    disabled={isSavingPassword}
                    className="btn-fill-hover w-full py-2.5 px-4 rounded-xl text-xs font-bold shadow-xs flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
                  >
                    {isSavingPassword && <Loader2 className="w-4 h-4 animate-spin" />}
                    <span>به‌روزرسانی کلمه عبور</span>
                  </button>
                </div>
              </form>
            </motion.div>
          )}
          </AnimatePresence>
        </div>

        {/* Right Column: Live Certificate Card Preview (5 cols) */}
        <div className="lg:col-span-5 space-y-4">
          <div className="bg-[#F7F4EF] dark:bg-[#101114] border border-[#E6DFD5] dark:border-[#22242A] rounded-2xl p-5 shadow-xs">
            <div className="flex items-center justify-between mb-3">
              <span className="text-xs font-bold text-zinc-800 dark:text-zinc-200 flex items-center gap-1.5">
                <FileBadge className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
                پیش‌نمایش نام در دانشنامه رسمی
              </span>
              <span className="text-[10px] px-2 py-0.5 rounded-md bg-amber-500/10 text-amber-700 dark:text-amber-400 border border-amber-500/20 font-bold">
                برخط
              </span>
            </div>

            {/* Bespoke Antique Certificate Simulation */}
            <div className="relative rounded-xl p-5 border-2 border-dashed border-[#B85D36]/30 dark:border-[#E08A63]/30 bg-white/80 dark:bg-[#18191D]/80 backdrop-blur-xs space-y-4 text-center">
              <div className="space-y-1">
                <p className="text-[10px] text-zinc-400 uppercase tracking-widest font-mono">
                  ACADEMIC COMPLETION CERTIFICATE
                </p>
                <h4 className="text-sm font-bold text-[#B85D36] dark:text-[#E08A63]">
                  گواهی‌نامه رسمی پایان درس‌گفتار
                </h4>
                <p className="text-[11px] text-zinc-500">
                  کرسی تدریس خارج حکمت اسلامی و معارف برهانی
                </p>
              </div>

              <div className="py-2 px-3 rounded-lg bg-[#F7F4EF] dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#22242A]">
                <p className="text-[11px] text-zinc-500 mb-1">
                  اعطاشده به پژوهشگر ارجمند:
                </p>
                <p className="text-base font-extrabold text-[#1F1A17] dark:text-[#F7F4EF]">
                  {fullName.trim() || 'دانشجوی گرامی'}
                </p>
                {fatherName.trim() && (
                  <p className="text-[11px] text-zinc-500 mt-0.5">
                    فرزند: {fatherName.trim()}
                  </p>
                )}
                {nationalCode.trim() && (
                  <p className="text-[10px] text-zinc-400 font-mono mt-0.5">
                    کد ملی: <bdi dir="ltr" className="tabular-nums">{toLocale(nationalCode.trim())}</bdi>
                  </p>
                )}
              </div>

              <p className="text-[11px] text-zinc-600 dark:text-zinc-400 leading-[1.75] text-start px-1">
                بدین‌وسیله گواهی می‌شود که نامبرده با موفقیت مباحث و سرفصل‌های تخصصی دوره را سپری کرده و حائز رتبه علمی شایسته شده است.
              </p>

              <div className="pt-2 border-t border-zinc-200 dark:border-zinc-800 flex items-center justify-between text-[10px] text-zinc-500 font-mono">
                <span className="font-sans font-bold text-zinc-700 dark:text-zinc-300">
                  حجت الاسلام دکتر زنجیرزن حسینی
                </span>
                <bdi dir="ltr" className="tabular-nums">ZAN-CERT-1403-XXXX</bdi>
              </div>
            </div>

            <p className="text-[11px] text-zinc-500 dark:text-zinc-400 mt-3 leading-relaxed">
              توجه: پس از گذراندن سرفصل‌های هر درس‌گفتار به میزان بالای ۹۰٪، گواهی رسمی با نام فوق و کد رهگیری یکتا در زبانه «گواهی‌نامه‌ها» صادر خواهد شد.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}

export default DashboardSettingsTab;
