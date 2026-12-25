'use client';

import React, { useEffect, useMemo, useState } from 'react';
import { Download, FileText, Music, Captions, ShieldCheck, Check, FolderOpen } from 'lucide-react';
import { apiClient } from '@/services/apiClient';
import { useLanguage } from '@/context/LanguageContext';
import { triggerTactileHaptic } from '@/lib/haptics';

export interface LessonAttachmentsTabProps {
  courseId: string;
  chapterId: number;
  courseTitle: string;
  chapterTitle: string;
  audioUrl?: string;
  vttUrl?: string;
}

interface RealAttachmentItem {
  id: string;
  title: string;
  desc: string;
  meta: string;
  icon: React.ComponentType<{ className?: string }>;
  downloadName: string;
  url?: string;
  textContent?: string;
}

function inferAudioExtension(url: string): string {
  const clean = url.split('?')[0].toLowerCase();
  if (clean.endsWith('.wav')) return 'wav';
  if (clean.endsWith('.m4a')) return 'm4a';
  if (clean.endsWith('.ogg')) return 'ogg';
  if (clean.endsWith('.mp4')) return 'mp4';
  if (clean.endsWith('.mp3')) return 'mp3';
  return 'mp3';
}

export function LessonAttachmentsTab({
  courseId,
  chapterId,
  courseTitle,
  chapterTitle,
  audioUrl,
  vttUrl,
}: LessonAttachmentsTabProps) {
  const { dict } = useLanguage();
  const [downloadedId, setDownloadedId] = useState<string | null>(null);
  const [aiSummary, setAiSummary] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    setAiSummary(null);

    apiClient.courses
      .getChapterAiSummary(courseId, chapterId)
      .then((res) => {
        if (mounted && res?.summary_fa) {
          setAiSummary(res.summary_fa);
        }
      })
      .catch((err) => {
        console.warn('Failed to load chapter summary for attachments:', err);
      });

    return () => {
      mounted = false;
    };
  }, [courseId, chapterId]);

  const attachments = useMemo<RealAttachmentItem[]>(() => {
    const items: RealAttachmentItem[] = [];

    if (audioUrl) {
      const ext = inferAudioExtension(audioUrl);
      items.push({
        id: 'audio-master',
        title: dict.learn_attachment_audio_master,
        desc: chapterTitle,
        meta: ext.toUpperCase(),
        icon: Music,
        url: audioUrl,
        downloadName: `${courseId}-ch${chapterId}.${ext}`,
      });
    }

    if (vttUrl) {
      items.push({
        id: 'subtitles-vtt',
        title: 'زیرنویس جلسه (WebVTT)',
        desc: chapterTitle,
        meta: 'VTT',
        icon: Captions,
        url: vttUrl,
        downloadName: `subtitles-${courseId}-ch${chapterId}.vtt`,
      });
    }

    if (aiSummary) {
      items.push({
        id: 'ai-summary-txt',
        title: 'خلاصه تحلیلی جلسه',
        desc: `${courseTitle} — ${chapterTitle}`,
        meta: 'TXT · UTF-8',
        icon: FileText,
        textContent: `${courseTitle} — ${chapterTitle}\n\n${aiSummary}`,
        downloadName: `summary-${courseId}-ch${chapterId}.txt`,
      });
    }

    return items;
  }, [audioUrl, vttUrl, aiSummary, courseId, chapterId, courseTitle, chapterTitle, dict.learn_attachment_audio_master]);

  const handleDownload = (item: RealAttachmentItem) => {
    triggerTactileHaptic('thump');
    const link = document.createElement('a');
    let objectUrlToRevoke: string | null = null;

    if (item.textContent) {
      const blob = new Blob([item.textContent], { type: 'text/plain;charset=utf-8' });
      objectUrlToRevoke = URL.createObjectURL(blob);
      link.href = objectUrlToRevoke;
    } else if (item.url) {
      link.href = item.url;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
    } else {
      return;
    }

    link.download = item.downloadName;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);

    if (objectUrlToRevoke) {
      URL.revokeObjectURL(objectUrlToRevoke);
    }

    setDownloadedId(item.id);
    window.setTimeout(() => {
      setDownloadedId((prev) => (prev === item.id ? null : prev));
    }, 1800);
  };

  return (
    <div className="space-y-4 text-start">
      <div className="p-5 sm:p-6 rounded-2xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#22242A] space-y-4 shadow-xs">
        <header className="border-b border-[#E6DFD5] dark:border-[#22242A] pb-3 flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm font-bold text-[#1F1A17] dark:text-[#F7F4EF]">
            <Download className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
            <span>{dict.learn_tab_attachments}</span>
          </div>

          <div className="flex items-center gap-1.5 text-xs text-zinc-500 font-mono">
            <ShieldCheck className="w-3.5 h-3.5 text-[#E08A63]" />
            <span>DRM-VERIFIED</span>
          </div>
        </header>

        {attachments.length === 0 ? (
          <div className="py-10 px-4 text-center rounded-xl bg-[#F7F4EF] dark:bg-[#1F1A17] border border-[#E6DFD5] dark:border-[#22242A] space-y-2">
            <FolderOpen className="w-7 h-7 mx-auto text-[#B85D36]/70 dark:text-[#E08A63]/70" />
            <p className="text-xs sm:text-sm font-bold text-[#1F1A17] dark:text-[#F7F4EF]">
              فایل پیوستی برای این جلسه منتشر نشده است.
            </p>
            <p className="text-[11px] sm:text-xs text-zinc-500">
              پس از بارگذاری صوت، زیرنویس یا خلاصه جلسه، لینک دریافت آن در همین بخش نمایش داده می‌شود.
            </p>
          </div>
        ) : (
          <div className="space-y-3">
            {attachments.map((item) => {
              const Icon = item.icon;
              const isDownloaded = downloadedId === item.id;

              return (
                <div
                  key={item.id}
                  className="p-4 rounded-xl bg-[#F7F4EF] dark:bg-[#1F1A17] border border-[#E6DFD5] dark:border-[#22242A] flex flex-col sm:flex-row sm:items-center justify-between gap-4 transition"
                >
                  <div className="flex items-start gap-3">
                    <div className="w-10 h-10 rounded-xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#22242A] flex items-center justify-center text-[#B85D36] dark:text-[#E08A63] shrink-0">
                      <Icon className="w-5 h-5 stroke-[1.75]" />
                    </div>

                    <div className="space-y-1">
                      <h4 className="text-xs sm:text-sm font-bold text-[#1F1A17] dark:text-[#F7F4EF]">
                        {item.title}
                      </h4>
                      <p className="text-[11px] sm:text-xs text-zinc-500 max-w-xl leading-relaxed">
                        {item.desc}
                      </p>
                      <span className="text-[11px] font-mono text-[#E08A63] block pt-0.5">
                        {item.meta}
                      </span>
                    </div>
                  </div>

                  <button
                    type="button"
                    onClick={() => handleDownload(item)}
                    className="px-4 py-2.5 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-[#F7F4EF] text-xs font-bold transition flex items-center justify-center gap-2 cursor-pointer shrink-0 self-start sm:self-center shadow-xs"
                  >
                    {isDownloaded ? (
                      <>
                        <Check className="w-3.5 h-3.5" />
                        <span>{dict.ui_downloaded}</span>
                      </>
                    ) : (
                      <>
                        <Download className="w-3.5 h-3.5" />
                        <span>{dict.learn_attachment_dl_btn}</span>
                      </>
                    )}
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
