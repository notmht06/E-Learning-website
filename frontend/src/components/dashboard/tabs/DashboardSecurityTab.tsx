'use client';

import React, { useState, useEffect } from 'react';
import { motion } from 'motion/react';
import {
  ShieldCheck,
  Smartphone,
  Monitor,
  Lock,
  AlertCircle,
  KeyRound,
  Loader2,
} from 'lucide-react';
import { useData } from '@/context/DataContext';
import { useAuth } from '@/context/AuthContext';
import { useLanguage } from '@/context/LanguageContext';
import { apiClient } from '@/services/apiClient';
import { TarhakDeleteButton } from '@/components/ui/TarhakDeleteButton';

interface ActiveDeviceItem {
  id: string;
  device_name: string;
  ip_address?: string;
  last_active_at: string;
  is_active: boolean;
  is_current?: boolean;
}

export function DashboardSecurityTab() {
  const { drmSessions } = useData();
  const { user, logout } = useAuth();
  const { dict, toLocale, currentLang, localizeHref } = useLanguage();

  const [devices, setDevices] = useState<ActiveDeviceItem[]>([]);
  const [maxDevices, setMaxDevices] = useState<number>(3);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [revokingId, setRevokingId] = useState<string | null>(null);

  const formatLastActive = (dateStr: string) => {
    if (!dateStr) return '—';
    const parsed = Date.parse(dateStr);
    if (!isNaN(parsed)) {
      return new Date(parsed).toLocaleDateString(
        dict.ui_en_us,
        {
          year: 'numeric',
          month: 'short',
          day: 'numeric',
          hour: '2-digit',
          minute: '2-digit',
        }
      );
    }
    return dateStr;
  };

  useEffect(() => {
    let mounted = true;
    apiClient.auth
      .getSessions()
      .then((res) => {
        if (mounted && res && Array.isArray(res.sessions)) {
          setDevices(res.sessions);
          setMaxDevices(res.max_concurrent_devices || 3);
        }
      })
      .catch((err) => {
        console.warn('Failed to load active sessions from backend:', err);
        if (mounted) {
          setDevices([]);
        }
      })
      .finally(() => {
        if (mounted) setIsLoading(false);
      });

    return () => {
      mounted = false;
    };
  }, [drmSessions]);

  const handleRevokeDevice = async (sessionId: string) => {
    setRevokingId(sessionId);
    try {
      const isCurrentDevice = devices.find((d) => d.id === sessionId)?.is_current;
      await apiClient.auth.revokeSession(sessionId);
      setDevices((prev) => prev.filter((d) => d.id !== sessionId));
      if (isCurrentDevice) {
        logout();
        if (typeof window !== 'undefined') {
          window.location.href = localizeHref('/login');
        }
      }
    } catch (err) {
      console.error('Failed to revoke session:', err);
    } finally {
      setRevokingId(null);
    }
  };

  return (
    <div className="space-y-6 text-start">
      {/* Header */}
      <div className="surface-card rounded-[20px] p-5 sm:p-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] flex items-center justify-center shrink-0">
            <ShieldCheck className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
              {dict.ui_security_active_device_sessions}
            </h2>
            <p className="text-xs text-[#6E655F] dark:text-[#A89F96] mt-0.5">
              {dict.ui_authorized_playback_devices_max_3_conc}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl surface-inset text-xs font-mono text-[#6E655F] dark:text-[#A89F96]">
          <Lock className="w-3.5 h-3.5 text-[#B85D36] dark:text-[#E08A63]" />
          <span>HMAC-SHA256 DRM</span>
        </div>
      </div>

      {/* Security Status Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="surface-card rounded-[20px] p-5 space-y-2">
          <div className="flex items-center gap-2 text-xs text-[#6E655F] dark:text-[#A89F96]">
            <KeyRound className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
            <span>
              {dict.ui_two_factor_auth}
            </span>
          </div>
          <p className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
            {dict.ui_active_via_mobile_otp}
          </p>
        </div>

        <div className="surface-card rounded-[20px] p-5 space-y-2">
          <div className="flex items-center gap-2 text-xs text-[#6E655F] dark:text-[#A89F96]">
            <Smartphone className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
            <span>
              {dict.ui_active_devices}
            </span>
          </div>
          <p className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2] font-num tabular-nums">
            {toLocale(devices.length)}{' '}
            {currentLang === 'en'
              ? `of ${maxDevices} slots used`
              : currentLang === 'ar'
              ? `من ${toLocale(maxDevices)} أجهزة مستخدمة`
              : `از ${toLocale(maxDevices)} دستگاه مجاز`}
          </p>
        </div>

        <div className="surface-card rounded-[20px] p-5 space-y-2">
          <div className="flex items-center gap-2 text-xs text-[#6E655F] dark:text-[#A89F96]">
            <AlertCircle className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
            <span>
              {dict.ui_forensic_watermark}
            </span>
          </div>
          <p className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2] font-mono tabular-nums">
            {user?.phone ? `${user.phone.slice(0, 4)}***${user.phone.slice(-3)}` : 'DRM-ACTIVE'}
          </p>
        </div>
      </div>

      {/* Active Sessions Table */}
      <div className="surface-card rounded-[20px] p-5 sm:p-6 space-y-4">
        <h3 className="text-xs font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
          {dict.ui_active_authenticated_sessions}
        </h3>

        {isLoading ? (
          <div className="py-6 text-center text-xs text-[#6E655F] dark:text-[#A89F96] flex items-center justify-center gap-2">
            <Loader2 className="w-4 h-4 animate-spin text-[#B85D36]" />
            <span>
              {dict.ui_checking_active_sessions}
            </span>
          </div>
        ) : (
          <div className="divide-y divide-[#E6DFD5]/60 dark:divide-[#2A2622]">
            {devices.map((d, idx) => (
              <motion.div
                key={d.id}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.18, delay: idx * 0.04 }}
                className="py-3.5 flex items-center justify-between gap-4 text-xs"
              >
                <div className="flex items-center gap-3 min-w-0">
                  <div className="w-9 h-9 rounded-xl surface-inset text-[#B85D36] dark:text-[#E08A63] flex items-center justify-center shrink-0">
                    {d.device_name.toLowerCase().includes('mobile') ||
                    d.device_name.toLowerCase().includes('android') ||
                    d.device_name.toLowerCase().includes('iphone') ? (
                      <Smartphone className="w-4 h-4" />
                    ) : (
                      <Monitor className="w-4 h-4" />
                    )}
                  </div>
                  <div className="min-w-0">
                    <p className="font-bold text-[#1F1A17] dark:text-[#FAF7F2] truncate">
                      {d.device_name}
                    </p>
                    <p className="text-[11px] text-[#8C827A] dark:text-[#A89F96] font-mono truncate">
                      {d.ip_address || '127.0.0.1'} • {formatLastActive(d.last_active_at)}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  {d.is_current ? (
                    <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-emerald-500/10 text-emerald-700 dark:text-emerald-400">
                      {dict.ui_this_device}
                    </span>
                  ) : (
                    <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63]">
                      {dict.ui_active}
                    </span>
                  )}
                  <TarhakDeleteButton
                    onConfirmDelete={() => handleRevokeDevice(d.id)}
                    deleteText={dict.ui_revoke || 'لغو نشست'}
                    cancelText={dict.ui_cancel || 'انصراف'}
                    countdownSeconds={3}
                  />
                </div>
              </motion.div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

export default DashboardSecurityTab;
