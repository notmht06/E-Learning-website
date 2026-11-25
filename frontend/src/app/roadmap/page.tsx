'use client';

import React from 'react';
import Link from 'next/link';
import { motion } from 'motion/react';
import {
  Compass,
} from 'lucide-react';
import { Navbar } from '@/components/Navbar';
import { CurriculumRoadmap } from '@/components/CurriculumRoadmap';
import { useLanguage } from '@/context/LanguageContext';
import { useData } from '@/context/DataContext';

export default function RoadmapPage() {
  const { dict, localizeHref, currentLang } = useLanguage();
  const { siteConfig, roadmapStages } = useData();

  const pageTitle =
    currentLang === 'fa' && siteConfig?.roadmap_title_fa
      ? siteConfig.roadmap_title_fa
      : dict.roadmap_stage_title;

  const pageSubtitle =
    currentLang === 'fa' && siteConfig?.roadmap_subtitle_fa
      ? siteConfig.roadmap_subtitle_fa
      : dict.roadmap_stage_subtitle;

  return (
    <div className="min-h-screen flex flex-col bg-[#F7F4EF] dark:bg-[#1F1A17] text-zinc-900 dark:text-zinc-100 transition-colors pb-12">
      <Navbar />

      <main className="flex-1 w-full min-w-0 max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
        {/* Header Breadcrumb & Title */}
        <div className="space-y-4 text-start border-b border-zinc-200 dark:border-zinc-800 pb-6">
          <div className="flex items-center gap-2 text-xs font-mono text-zinc-400">
            <Link href={localizeHref('/')} className="hover:text-zinc-700 dark:hover:text-zinc-200">
              {dict.nav_home}
            </Link>
            <span>/</span>
            <span className="text-[#B85D36]">{dict.nav_roadmap}</span>
          </div>

          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div>
              <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[11px] font-mono font-medium bg-[#B85D36]/10 text-[#B85D36] dark:text-[#E08A63] border border-[#B85D36]/20 mb-2">
                <Compass className="w-3.5 h-3.5" />
                <span>{dict.roadmap_tab_timeline || 'سیر مطالعاتی ترتیبی'}</span>
              </div>
              <h1 className="text-2xl sm:text-3xl font-bold text-zinc-900 dark:text-zinc-50 tracking-tight">
                {pageTitle}
              </h1>
              <p className="text-xs sm:text-sm text-zinc-600 dark:text-zinc-400 max-w-3xl leading-relaxed mt-2 text-justify">
                {pageSubtitle}
              </p>
            </div>
          </div>
        </div>

        {/* Dynamic Sequential Curriculum Roadmap */}
        <section className="space-y-4">
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.28, ease: [0.16, 1, 0.3, 1] }}
          >
            <CurriculumRoadmap stages={roadmapStages} />
          </motion.div>
        </section>
      </main>
    </div>
  );
}
