'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { Award, Printer, ShieldCheck, QrCode } from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';
import { useData } from '@/context/DataContext';
import { apiClient } from '@/services/apiClient';
import { getScholarName } from '@/lib/constants';
import { toLocaleDigits, COURSE_ID_ALIASES } from '@/lib/data';

interface CertItem {
  id: string;
  courseId: string;
  title: string;
  hours: string;
  instructor: string;
  date: string;
  score: string;
}

export function DashboardCertificatesTab() {
  const { dict, currentLang, localizeHref } = useLanguage();
  const { courses } = useData();
  const [certs, setCerts] = useState<CertItem[]>([]);

  useEffect(() => {
    let mounted = true;
    apiClient.certificates
      .myCertificates()
      .then((data) => {
        if (!mounted || !Array.isArray(data) || data.length === 0) return;
        const apiCerts: CertItem[] = data.map((c) => {
          let dateStr = '2024-09-11';
          if (c.issued_at) {
            try {
              const d = new Date(c.issued_at);
              if (currentLang === 'en') {
                dateStr = d.toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' });
              } else if (currentLang === 'ar') {
                dateStr = d.toLocaleDateString('ar-SA');
              } else {
                dateStr = d.toLocaleDateString('fa-IR');
              }
            } catch (intlErr) {
              console.debug('Failed to format certificate date with Intl:', intlErr);
              dateStr = c.issued_at.split('T')[0];
            }
          }

          const rawCourseId = c.course_id || '';
          const canonicalId = COURSE_ID_ALIASES[rawCourseId] || rawCourseId;
          const courseObj = courses[canonicalId] || courses[rawCourseId];
          const courseTitle = courseObj
            ? (currentLang === 'en' && courseObj.title_en ? courseObj.title_en : currentLang === 'ar' && courseObj.title_ar ? courseObj.title_ar : courseObj.title_fa)
            : rawCourseId;

          const title = currentLang === 'en'
            ? `Official Certificate of Completion: ${courseTitle}`
            : currentLang === 'ar'
            ? `شهادة إتمام الدورة التخصصية: ${courseTitle}`
            : `گواهی‌نامه اتمام دوره تخصصی ${courseTitle}`;

          const hours = currentLang === 'en'
            ? `${toLocaleDigits(40, currentLang)} Academic Hours`
            : currentLang === 'ar'
            ? `${toLocaleDigits(40, currentLang)} ساعة تدريسية`
            : `${toLocaleDigits(40, currentLang)} ساعت آموزشی`;

          const score = currentLang === 'en'
            ? `Distinction (${toLocaleDigits(100, currentLang)} / ${toLocaleDigits(100, currentLang)})`
            : currentLang === 'ar'
            ? `ممتاز (${toLocaleDigits(100, currentLang)} من ${toLocaleDigits(100, currentLang)})`
            : `عالی (${toLocaleDigits(100, currentLang)} از ${toLocaleDigits(100, currentLang)})`;

          return {
            id: c.certificate_code || c.id,
            courseId: rawCourseId,
            title,
            hours,
            instructor: getScholarName(currentLang),
            date: dateStr,
            score: c.score ? toLocaleDigits(c.score, currentLang) : score,
          };
        });
        setCerts(apiCerts);
      })
      .catch((err) => {
        console.warn('Failed to load certificates from API:', err);
      });

    return () => {
      mounted = false;
    };
  }, [currentLang, courses]);

  const bannerTitle = dict.ui_official_scholarly_completion_certific;

  const bannerSub = dict.ui_verified_academic_completion_credentia;

  const emptyTitle = dict.ui_no_certificates_issued_yet;

  const emptyDesc = currentLang === 'en'
    ? `Upon completing rational sciences lectures and successfully passing the scholarly examination, your official credential signed by ${getScholarName('en')} will appear here.`
    : currentLang === 'ar'
    ? `بعد إتمام المحاضرات واجتياز التقييم العلمي، ستصدر الشهادة الرسمية بتوقيع ${getScholarName('ar')} في هذا القسم.`
    : `پس از اتمام کامل درس‌گفتارهای آموزشی و قبولی در آزمون ارزیابی، گواهی رسمی ممهور به امضای ${getScholarName('fa')} در این بخش صادر خواهد شد.`;

  const verifiedLabel = dict.ui_verified_authenticated;

  const instructorPrefix = dict.ui_instructor_2;
  const durationLabel = dict.ui_curriculum_duration;
  const scoreLabel = dict.ui_evaluation_score;
  const issueDatePrefix = dict.ui_issued;
  const verifyBtn = dict.ui_verify_credential_qr;
  const printBtn = dict.ui_print;

  return (
    <div className="space-y-6 text-start font-sans">
      <div className="surface-card rounded-[20px] p-5 sm:p-6 flex items-center justify-between">
        <div>
          <h2 className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2] flex items-center gap-2">
            <Award className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
            <span>{bannerTitle}</span>
          </h2>
          <p className="text-xs text-[#6E655F] dark:text-[#A89F96] mt-1">
            {bannerSub}
          </p>
        </div>
      </div>

      {certs.length === 0 && (
        <div className="surface-card rounded-[20px] p-10 text-center space-y-3">
          <Award className="w-10 h-10 text-[#8C827A] dark:text-[#A89F96] mx-auto opacity-60" />
          <h3 className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
            {emptyTitle}
          </h3>
          <p className="text-xs text-[#6E655F] dark:text-[#A89F96] max-w-md mx-auto leading-relaxed">
            {emptyDesc}
          </p>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {certs.map((cert) => (
          <div
            key={cert.id}
            className="surface-card-interactive rounded-[20px] p-5 sm:p-6 flex flex-col justify-between space-y-4"
          >
            <div className="space-y-2">
              <div className="flex items-center justify-between text-xs">
                <bdi dir="ltr" className="font-num tabular-nums text-[#8C827A] dark:text-[#A89F96] font-semibold">{toLocaleDigits(cert.id, currentLang)}</bdi>
                <span className="text-emerald-700 dark:text-emerald-400 font-medium flex items-center gap-1">
                  <ShieldCheck className="w-3.5 h-3.5" />
                  <span>{verifiedLabel}</span>
                </span>
              </div>

              <h3 className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2]">{cert.title}</h3>
              <p className="text-xs text-[#6E655F] dark:text-[#A89F96]">{instructorPrefix}{cert.instructor}</p>

              <div className="p-3.5 rounded-xl surface-inset text-xs space-y-1.5 font-num tabular-nums text-[#6E655F] dark:text-[#A89F96]">
                <div className="flex justify-between">
                  <span>{durationLabel}</span>
                  <span className="font-bold text-[#1F1A17] dark:text-[#FAF7F2]">{cert.hours}</span>
                </div>
                <div className="flex justify-between">
                  <span>{scoreLabel}</span>
                  <span className="font-bold text-[#B85D36] dark:text-[#E08A63]">{cert.score}</span>
                </div>
              </div>
            </div>

            <div className="pt-3 border-t border-[#E6DFD5]/60 dark:border-[#2A2622] flex flex-wrap justify-between items-center gap-2">
              <span className="text-[11px] text-[#8C827A] dark:text-[#A89F96] font-num tabular-nums">
                {issueDatePrefix}{cert.date}
              </span>
              <div className="flex items-center gap-2">
                <Link
                  href={localizeHref(`/verify/${encodeURIComponent(cert.id)}`)}
                  className="px-2.5 py-1.5 rounded-xl surface-inset hover:bg-[#E6DFD5]/60 dark:hover:bg-[#2A2622] text-[#1F1A17] dark:text-[#FAF7F2] text-xs font-semibold transition flex items-center gap-1.5 active:scale-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/40"
                >
                  <QrCode className="w-3.5 h-3.5 text-[#B85D36] dark:text-[#E08A63]" />
                  <span>{verifyBtn}</span>
                </Link>
                <button
                  type="button"
                  onClick={() => window.print()}
                  className="px-3 py-1.5 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-medium transition flex items-center gap-1.5 cursor-pointer shadow-xs active:scale-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/50"
                >
                  <Printer className="w-3.5 h-3.5" />
                  <span>{printBtn}</span>
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
