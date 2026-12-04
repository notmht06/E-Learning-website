'use client';

import React, { useState } from 'react';
import { FileText, Download, Sparkles, ClipboardCheck } from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';
import { triggerTactileHaptic } from '@/lib/haptics';
import { LessonNotesTab } from './LessonNotesTab';
import { LessonAttachmentsTab } from './LessonAttachmentsTab';
import { LessonAiQnATab } from './LessonAiQnATab';
import { LessonQuizTab } from './LessonQuizTab';

export interface LessonWorkspaceTabsProps {
  courseId: string;
  chapterId: number;
  courseTitle: string;
  chapterTitle: string;
}

export type WorkspaceTabKey = 'notes' | 'attachments' | 'ai' | 'quiz';

export function LessonWorkspaceTabs({
  courseId,
  chapterId,
  courseTitle,
  chapterTitle,
}: LessonWorkspaceTabsProps) {
  const { dict, currentLang } = useLanguage();
  const [activeTab, setActiveTab] = useState<WorkspaceTabKey>('notes');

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
    {
      key: 'ai',
      label: dict.learn_tab_ai_discourse,
      icon: Sparkles,
    },
    {
      key: 'quiz',
      label: 'آزمونک پایان فصل',
      icon: ClipboardCheck,
    },
  ];

  const handleSelectTab = (key: WorkspaceTabKey) => {
    triggerTactileHaptic('tick');
    setActiveTab(key);
  };

  return (
    <div className="space-y-4">
      {/* Segmented Tab Navigation Bar */}
      <nav
        aria-label="منوی بخش‌های آموزشی جلسه"
        className="grid grid-cols-2 sm:flex sm:items-center gap-1.5 p-1 rounded-2xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#22242A] shadow-xs select-none"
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
            />
          </div>
        )}

        {activeTab === 'ai' && (
          <div key="tab-panel-ai" className="animate-tab-fade">
            <LessonAiQnATab
              courseId={courseId}
              chapterId={chapterId}
              courseTitle={courseTitle}
              chapterTitle={chapterTitle}
            />
          </div>
        )}

        {activeTab === 'quiz' && (
          <div key="tab-panel-quiz" className="animate-tab-fade">
            <LessonQuizTab courseId={courseId} chapterId={chapterId} />
          </div>
        )}
      </div>
    </div>
  );
}
