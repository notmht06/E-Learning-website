'use client';

import React, { useState, useEffect } from 'react';
import { FileText, Download, ClipboardCheck } from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';
import { apiClient } from '@/services/apiClient';
import { triggerTactileHaptic } from '@/lib/haptics';
import { LessonNotesTab } from './LessonNotesTab';
import { LessonAttachmentsTab } from './LessonAttachmentsTab';
import { LessonQuizTab } from './LessonQuizTab';

export interface LessonWorkspaceTabsProps {
  courseId: string;
  chapterId: number;
  courseTitle: string;
  chapterTitle: string;
  audioUrl?: string;
  vttUrl?: string;
  onActiveTabChange?: (tab: WorkspaceTabKey) => void;
}

export type WorkspaceTabKey = 'notes' | 'attachments' | 'quiz';

export function LessonWorkspaceTabs({
  courseId,
  chapterId,
  courseTitle,
  chapterTitle,
  audioUrl,
  vttUrl,
  onActiveTabChange,
}: LessonWorkspaceTabsProps) {
  const { dict } = useLanguage();
  const [activeTab, setActiveTab] = useState<WorkspaceTabKey>('notes');
  const [hasQuiz, setHasQuiz] = useState<boolean>(false);

  useEffect(() => {
    let active = true;
    setHasQuiz(false);
    apiClient.quizzes
      .getChapterQuiz(courseId, chapterId)
      .then((res) => {
        if (!active) return;
        const available = Boolean(res.has_quiz && Array.isArray(res.questions) && res.questions.length > 0);
        setHasQuiz(available);
        if (!available) {
          setActiveTab((prev) => {
            if (prev === 'quiz') {
              onActiveTabChange?.('notes');
              return 'notes';
            }
            return prev;
          });
        }
      })
      .catch(() => {
        if (active) setHasQuiz(false);
      });
    return () => {
      active = false;
    };
  }, [courseId, chapterId, onActiveTabChange]);

  const tabs: Array<{ key: WorkspaceTabKey; label: string; icon: React.ComponentType<{ className?: string }> }> = [
    {
      key: 'notes',
      label: dict.learn_tab_transcripts,
      icon: FileText,
    },
    {
      key: 'attachments',
      label: dict.learn_tab_attachments,
      icon: Download,
    },
    ...(hasQuiz
      ? [
          {
            key: 'quiz' as WorkspaceTabKey,
            label: dict.quiz_tab_label,
            icon: ClipboardCheck,
          },
        ]
      : []),
  ];

  const handleSelectTab = (key: WorkspaceTabKey) => {
    triggerTactileHaptic('tick');
    setActiveTab(key);
    onActiveTabChange?.(key);
  };

  return (
    <div className="space-y-4">
      {/* Segmented Tab Navigation Bar */}
      <nav
        aria-label="منوی بخش‌های آموزشی جلسه"
        className={`grid grid-cols-1 ${hasQuiz ? 'sm:grid-cols-3' : 'sm:grid-cols-2'} gap-1.5 p-1 rounded-2xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#22242A] shadow-xs select-none`}
      >
        {tabs.map((tab) => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.key;

          return (
            <button
              key={tab.key}
              type="button"
              onClick={() => handleSelectTab(tab.key)}
              className={`sm:flex-1 px-2.5 sm:px-3.5 py-2.5 rounded-xl text-xs font-bold transition flex items-center justify-center gap-1.5 sm:gap-2 cursor-pointer ${
                isActive
                  ? 'bg-[#B85D36] text-[#F7F4EF] shadow-xs'
                  : 'text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100 hover:bg-zinc-100 dark:hover:bg-zinc-800/60'
              }`}
            >
              <Icon className={`w-3.5 h-3.5 shrink-0 ${isActive ? 'text-[#E8B874]' : 'text-zinc-400'}`} />
              <span className="whitespace-nowrap">{tab.label}</span>
            </button>
          );
        })}
      </nav>

      {/* Tab Panels with Smooth Hardware-Accelerated Fade */}
      <div className="min-h-[300px]">
        {activeTab === 'notes' && (
          <div key="tab-panel-notes" className="animate-tab-fade">
            <LessonNotesTab
              courseId={courseId}
              chapterId={chapterId}
              courseTitle={courseTitle}
              chapterTitle={chapterTitle}
            />
          </div>
        )}

        {activeTab === 'attachments' && (
          <div key="tab-panel-attachments" className="animate-tab-fade">
            <LessonAttachmentsTab
              courseId={courseId}
              chapterId={chapterId}
              courseTitle={courseTitle}
              chapterTitle={chapterTitle}
              audioUrl={audioUrl}
              vttUrl={vttUrl}
            />
          </div>
        )}

        {activeTab === 'quiz' && hasQuiz && (
          <div key="tab-panel-quiz" className="animate-tab-fade">
            <LessonQuizTab courseId={courseId} chapterId={chapterId} />
          </div>
        )}
      </div>
    </div>
  );
}
