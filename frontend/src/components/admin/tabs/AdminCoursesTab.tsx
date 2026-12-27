'use client';

import React, { useState, useRef } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import {
  Plus,
  Search,
  Trash2,
  Edit,
  X,
  Upload,
  Image as ImageIcon,
  FileVideo,
  FileAudio,
  RotateCw,
  Video,
  Headphones,
  Check,
  FileText,
  Layers,
  FolderPlus,
  Eye,
  ClipboardCheck,
} from 'lucide-react';
import { useData, AudioChapter, CourseSeason } from '@/context/DataContext';
import { useLanguage } from '@/context/LanguageContext';
import { AudioCourse, coursesDatabase } from '@/lib/data';
import { AudioUploaderModal } from '@/components/AudioUploaderModal';
import { apiClient } from '@/services/apiClient';
import { UndoDeleteBar, useUndoDelete } from '@/components/ui/UndoDeleteBar';
import { FileUploadProgress, type UploadProgressItem } from '@/components/ui/FileUploadProgress';
import { ThemedSelect } from '@/components/ui/ThemedSelect';
import RichTextCmsEditor from '../RichTextCmsEditor';
import ChapterQuizBuilderModal from '../ChapterQuizBuilderModal';
import { PersianCalendarPicker } from '@/components/ui/PersianCalendarPicker';
import { Radio, Calendar as CalendarIcon, BellRing } from 'lucide-react';

export function AdminCoursesTab() {
  const {
    courses,
    addCourse,
    updateCourse,
    deleteCourse,
    addEpisode,
    updateEpisode,
    deleteEpisode,
    addSeason,
    updateSeason,
    deleteSeason,
    categories,
  } = useData();
  const { toLocale, dict } = useLanguage();
  const reduceMotion = useReducedMotion() ?? false;

  const [search, setSearch] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('all');
  const [isCourseModalOpen, setIsCourseModalOpen] = useState(false);
  const [editingCourseId, setEditingCourseId] = useState<string | null>(null);
  const [selectedCourseForStudio, setSelectedCourseForStudio] = useState<string | null>(null);
  const [isMediaUploaderOpen, setIsMediaUploaderOpen] = useState(false);
  const [editingChapterForMedia, setEditingChapterForMedia] = useState<AudioChapter | null>(null);
  const handoutFileInputRef = useRef<HTMLInputElement | null>(null);
  const [isUploadingHandout, setIsUploadingHandout] = useState(false);
  const [handoutUploadItem, setHandoutUploadItem] = useState<UploadProgressItem | null>(null);
  const [selectedChapterForHandout, setSelectedChapterForHandout] = useState<{ id: number; title: string } | null>(null);
  const [isAddingSeason, setIsAddingSeason] = useState(false);
  const [isReminderModalOpen, setIsReminderModalOpen] = useState(false);
  const [reminderCourseId, setReminderCourseId] = useState('');
  const [reminderTimeLabel, setReminderTimeLabel] = useState('چهارشنبه ساعت ۱۸:۰۰');
  const [reminderMessage, setReminderMessage] = useState('');
  const [reminderSendSms, setReminderSendSms] = useState(true);
  const [isSendingReminder, setIsSendingReminder] = useState(false);
  const [reminderFeedback, setReminderFeedback] = useState<string | null>(null);
  const [newSeasonTitle, setNewSeasonTitle] = useState('');
  const [targetSeasonForUpload, setTargetSeasonForUpload] = useState<string | null>(null);
  const [quizChapterTarget, setQuizChapterTarget] = useState<{ id: number; title: string } | null>(null);
  const { pending, triggerDelete, undo, expire, isPending } = useUndoDelete();

  const handleHandoutUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !activeStudioCourse) return;
    setIsUploadingHandout(true);
    const id = `handout-${Date.now()}`;
    const ext = file.name.split('.').pop()?.toLowerCase() || 'pdf';
    setHandoutUploadItem({
      id,
      name: file.name.replace(/\.[^/.]+$/, ''),
      ext,
      bytes: file.size,
      status: 'uploading',
      progress: 5,
      mediaKind: 'document',
    });
    try {
      const uploadRes = await apiClient.admin.uploadMedia(file, (pct) => {
        setHandoutUploadItem((prev) => (prev ? { ...prev, status: 'uploading', progress: pct } : prev));
      });
      const chId = selectedChapterForHandout?.id;
      const chTitle = selectedChapterForHandout?.title || '';
      await apiClient.admin.uploadAndIndexHandout(activeStudioCourse.id, {
        title: chTitle ? `جزوه جلسه: ${chTitle}` : `جزوه رسمی ${file.name.replace(/\.[^/.]+$/, '')}`,
        file_url: uploadRes.file_url,
        chapter_id: chId,
      });
      setHandoutUploadItem((prev) => (prev ? { ...prev, status: 'success', progress: 100 } : prev));
    } catch (err: any) {
      console.error('Failed to upload/index handout:', err);
      setHandoutUploadItem((prev) =>
        prev ? { ...prev, status: 'error', errorMessage: err?.message || 'خطا در بارگذاری جزوه' } : prev
      );
    } finally {
      setIsUploadingHandout(false);
      setSelectedChapterForHandout(null);
      if (e.target) e.target.value = '';
    }
  };

  const [isSubmittingCourse, setIsSubmittingCourse] = useState(false);
  const [isUploadingCover, setIsUploadingCover] = useState(false);
  const [coverUploadItem, setCoverUploadItem] = useState<UploadProgressItem | null>(null);

  // Course Form State (Create & Edit)
  const [formTitle, setFormTitle] = useState('');
  const [formCategory, setFormCategory] = useState('فلسفه');
  const [formLevel, setFormLevel] = useState('سطوح عالی و خارج');
  const [formPrice, setFormPrice] = useState('رایگان');
  const [formType, setFormType] = useState<'offline' | 'online'>('offline');
  const [formContentKind, setFormContentKind] = useState<'lecture_session' | 'studio_course'>('lecture_session');
  const [selectedKindFilter, setSelectedKindFilter] = useState<'all' | 'lecture_session' | 'studio_course'>('all');
  const [formMediaType, setFormMediaType] = useState<'video' | 'audio'>('video');
  const [formThumbnail, setFormThumbnail] = useState('/images/ostad_zanjirzan.jpg');
  const [formDesc, setFormDesc] = useState('');
  const [formSchedule, setFormSchedule] = useState('دوشنبه‌ها ساعت ۱۸:۰۰ الی ۱۹:۳۰');
  const [formSkyroomUrl, setFormSkyroomUrl] = useState('https://www.skyroom.online/ch/zanjirzan/live');
  const coverInputRef = useRef<HTMLInputElement>(null);

  const coursesList = Object.values(courses).filter((c) => {
    if (isPending(`course-${c.id}`)) return false;
    const matchesSearch = !search || c.title_fa.includes(search);
    const matchesCat = selectedCategory === 'all' || c.subject === selectedCategory;
    const matchesKind =
      selectedKindFilter === 'all' ||
      (selectedKindFilter === 'studio_course'
        ? c.content_kind === 'studio_course'
        : c.content_kind !== 'studio_course');
    return matchesSearch && matchesCat && matchesKind;
  });

  const openCreateCourseModal = () => {
    setEditingCourseId(null);
    setFormTitle('');
    setFormCategory(categories[0]?.name_fa || 'فلسفه');
    setFormLevel('سطوح عالی و خارج');
    setFormPrice('رایگان');
    setFormType('offline');
    setFormContentKind('lecture_session');
    setFormMediaType('video');
    setFormThumbnail('/images/ostad_zanjirzan.jpg');
    setFormDesc('');
    setFormSchedule('دوشنبه‌ها ساعت ۱۸:۰۰ الی ۱۹:۳۰');
    setFormSkyroomUrl('https://www.skyroom.online/ch/zanjirzan/live');
    setIsCourseModalOpen(true);
  };

  const openEditCourseModal = (course: AudioCourse) => {
    setEditingCourseId(course.id);
    setFormTitle(course.title_fa);
    setFormCategory(course.subject || 'فلسفه');
    setFormLevel(course.level_fa || 'سطوح عالی و خارج');
    setFormPrice(course.price_fa || 'رایگان');
    setFormType(course.course_type || 'offline');
    setFormContentKind(course.content_kind || 'lecture_session');
    setFormMediaType(course.media_type === 'audio' ? 'audio' : 'video');
    setFormThumbnail(course.thumbnail || '/images/ostad_zanjirzan.jpg');
    setFormDesc(course.desc_fa || '');
    setFormSchedule(course.schedule || 'دوشنبه‌ها ساعت ۱۸:۰۰ الی ۱۹:۳۰');
    setFormSkyroomUrl(course.skyroom_url || course.skyroomUrl || 'https://www.skyroom.online/ch/zanjirzan/live');
    setIsCourseModalOpen(true);
  };

  const handleCoverFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setIsUploadingCover(true);
    const id = `cover-${Date.now()}`;
    const ext = file.name.split('.').pop()?.toLowerCase() || 'jpg';
    setCoverUploadItem({
      id,
      name: file.name.replace(/\.[^/.]+$/, ''),
      ext,
      bytes: file.size,
      status: 'uploading',
      progress: 5,
      mediaKind: 'image',
    });
    try {
      const res = await apiClient.admin.uploadMedia(file, (pct) => {
        setCoverUploadItem((prev) => (prev ? { ...prev, status: 'uploading', progress: pct } : prev));
      });
      setFormThumbnail(res.file_url);
      setCoverUploadItem((prev) => (prev ? { ...prev, status: 'success', progress: 100 } : prev));
    } catch (err: any) {
      console.error('Cover upload error:', err);
      setCoverUploadItem((prev) =>
        prev ? { ...prev, status: 'error', errorMessage: err?.message || 'خطا در بارگذاری تصویر' } : prev
      );
    } finally {
      setIsUploadingCover(false);
    }
  };

  const handleSaveCourse = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formTitle.trim() || isSubmittingCourse) return;
    setIsSubmittingCourse(true);

    try {
      if (editingCourseId && courses[editingCourseId]) {
        await updateCourse(editingCourseId, {
          title_fa: formTitle.trim(),
          title_ar: formTitle.trim(),
          title_en: formTitle.trim(),
          subject: formCategory,
          level_fa: formLevel,
          price_fa: formPrice,
          course_type: formType,
          content_kind: formContentKind,
          media_type: formMediaType,
          thumbnail: formThumbnail,
          desc_fa: formDesc,
          schedule: formSchedule,
          skyroom_url: formSkyroomUrl,
          skyroomUrl: formSkyroomUrl,
        });
      } else {
        const id = `course-${Date.now()}`;
        const baseCourse = Object.values(coursesDatabase)[0];
        const newCourse: AudioCourse = {
          ...baseCourse,
          id,
          title_fa: formTitle.trim(),
          title_ar: formTitle.trim(),
          title_en: formTitle.trim(),
          instructor_fa: 'حجت الاسلام دکتر زنجیرزن حسینی',
          instructor_ar: 'حجة الإسلام الدكتور زنجير زن حسيني',
          instructor_en: 'Hujjat al-Islam Dr. Zanjirzan Hosseini',
          subject: formCategory,
          level_fa: formLevel,
          level_ar: formLevel,
          level_en: 'Advanced',
          price_fa: formPrice,
          price_ar: formPrice,
          price_en: 'Free',
          course_type: formType,
          content_kind: formContentKind,
          media_type: formMediaType,
          thumbnail: formThumbnail,
          desc_fa: formDesc || `درسگفتار تخصصی در شاخه ${formCategory}.`,
          schedule: formSchedule,
          skyroom_url: formSkyroomUrl,
          skyroomUrl: formSkyroomUrl,
          duration_fa: '۲۰ ساعت',
          duration_ar: '٢٠ ساعة',
          duration_en: '20 Hours',
          episodes_count: 1,
          chapters: [
            {
              id: 1,
              title_fa: 'جلسه اول: مدخل و آشنایی با مباحث دوره',
              duration: '۴۵:۰۰',
              isFreePreview: true,
              audioUrl: '',
              media_type: formMediaType,
            },
          ],
        };
        await addCourse(newCourse);
      }
      setIsCourseModalOpen(false);
    } catch (err) {
      console.warn('Course save error:', err);
    } finally {
      setIsSubmittingCourse(false);
    }
  };

  const activeStudioCourse = selectedCourseForStudio ? courses[selectedCourseForStudio] : null;

  return (
    <div className="space-y-6 text-start">
      {/* Top Filter and Actions Bar */}
      <div className="surface-card rounded-[20px] p-4 sm:p-5 flex flex-col xl:flex-row xl:items-center justify-between gap-3.5">
        <div className="flex flex-wrap items-center gap-2.5 w-full xl:w-auto">
          <div className="relative w-full sm:w-64">
            <Search className="w-4 h-4 text-[#8C827A] absolute start-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              aria-label={dict.admin_courses_search_placeholder}
              placeholder={dict.admin_courses_search_placeholder}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full ps-9 pe-3 py-2.5 rounded-xl surface-inset text-xs outline-none focus:ring-2 focus:ring-[#B85D36]/30 transition-all"
            />
          </div>

          <ThemedSelect
            ariaLabel={dict.admin_courses_cat_all}
            value={selectedCategory}
            onChange={setSelectedCategory}
            className="w-full sm:w-48"
            options={[
              { value: 'all', label: dict.admin_courses_cat_all },
              ...categories.map((c) => ({ value: c.name_fa || '', label: c.name_fa || '' })),
            ]}
          />

          {/* Taxonomy filter: All vs Lectures & Seminars vs Studio Courses */}
          <div className="flex flex-wrap items-center bg-zinc-100 dark:bg-zinc-800/80 p-1 rounded-xl text-[11px] font-bold gap-0.5 w-full sm:w-auto">
            {[
              { id: 'all', label: 'همه آثار' },
              { id: 'lecture_session', label: 'دروس و نشست‌ها' },
              { id: 'studio_course', label: 'دوره‌های استودیویی' },
            ].map((item) => {
              const isActive = selectedKindFilter === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setSelectedKindFilter(item.id as 'all' | 'lecture_session' | 'studio_course')}
                  className={`relative flex-1 sm:flex-initial px-3 py-1.5 rounded-lg transition-colors cursor-pointer whitespace-nowrap ${
                    isActive
                      ? 'text-[#B85D36] dark:text-[#E08A63]'
                      : 'text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-200'
                  }`}
                >
                  {isActive && (
                    <motion.span
                      layoutId="courses-kind-pill"
                      transition={reduceMotion ? { duration: 0 } : { type: 'spring', stiffness: 450, damping: 32 }}
                      className="absolute inset-0 rounded-lg bg-white dark:bg-[#181614] shadow-xs"
                      aria-hidden="true"
                    />
                  )}
                  <span className="relative z-10">{item.label}</span>
                </button>
              );
            })}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 w-full xl:w-auto shrink-0">
          <button
            type="button"
            onClick={openCreateCourseModal}
            className="w-full sm:w-auto px-4 py-2.5 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold shadow-xs transition active:scale-95 flex items-center justify-center gap-2 cursor-pointer whitespace-nowrap"
          >
            <Plus className="w-4 h-4 shrink-0" />
            <span>{dict.admin_courses_btn_add}</span>
          </button>
        </div>
      </div>

      {/* Courses List (Responsive Cards on Mobile/Tablet + Table on Desktop) */}
      <div className="surface-card rounded-[20px] overflow-hidden">
        {/* Mobile & Tablet Card Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 p-4 lg:hidden">
          {coursesList.length === 0 ? (
            <div className="col-span-full py-8 text-center text-xs text-zinc-400">
              درس‌گفتاری با این مشخصات یافت نشد.
            </div>
          ) : (
            coursesList.map((course) => (
              <div
                key={`card-${course.id}`}
                className="rounded-2xl border border-[#E6DFD5] dark:border-[#2A2622] bg-[#FAF8F5]/70 dark:bg-[#141210]/70 p-3.5 flex flex-col gap-3"
              >
                <div className="flex items-start gap-3">
                  <img
                    src={course.thumbnail || '/images/ostad_zanjirzan.jpg'}
                    alt={course.title_fa}
                    className="w-12 h-12 rounded-xl object-cover border border-zinc-200 dark:border-zinc-700 shrink-0 shadow-xs"
                  />
                  <div className="min-w-0 flex-1">
                    <h4 className="text-sm font-bold text-zinc-900 dark:text-zinc-100 line-clamp-2 leading-snug">
                      {course.title_fa}
                    </h4>
                    <span className="text-[11px] text-zinc-400 font-normal mt-0.5 block truncate">
                      مدرس: حجت الاسلام دکتر زنجیرزن حسینی
                    </span>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                  <span
                    className={`px-2 py-0.5 rounded-md font-bold whitespace-nowrap ${
                      course.content_kind === 'studio_course'
                        ? 'bg-purple-100 dark:bg-purple-950/40 text-purple-700 dark:text-purple-300 border border-purple-200 dark:border-purple-800'
                        : 'bg-amber-100/70 dark:bg-amber-950/40 text-[#B85D36] dark:text-[#E08A63] border border-amber-200 dark:border-amber-900/40'
                    }`}
                  >
                    {course.content_kind === 'studio_course' ? 'دوره استودیویی' : 'دروس و نشست‌ها'}
                  </span>
                  <span className="px-2 py-0.5 rounded-md bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300 font-medium whitespace-nowrap">
                    {course.subject || 'فلسفه'}
                  </span>
                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-zinc-100/80 dark:bg-zinc-800/70 text-zinc-600 dark:text-zinc-300 whitespace-nowrap">
                    {course.media_type === 'video' ? (
                      <Video className="w-3 h-3 text-[#B85D36]" />
                    ) : (
                      <Headphones className="w-3 h-3 text-[#B85D36]" />
                    )}
                    {course.course_type === 'online'
                      ? dict.admin_courses_type_online
                      : dict.admin_courses_type_offline}
                  </span>
                  <span className="px-2 py-0.5 rounded-md bg-zinc-100/80 dark:bg-zinc-800/70 text-zinc-600 dark:text-zinc-300 font-num whitespace-nowrap">
                    {toLocale(course.chapters?.length || 0)} {dict.admin_courses_unit_session}
                  </span>
                  <span className="ms-auto font-bold text-[#B85D36] whitespace-nowrap">
                    {course.price_fa || dict.admin_courses_price_free}
                  </span>
                </div>

                <div className="flex items-center justify-end gap-1.5 pt-2 border-t border-[#E6DFD5]/70 dark:border-[#2A2622]">
                  <button
                    type="button"
                    onClick={() => setSelectedCourseForStudio(course.id)}
                    className="flex-1 sm:flex-none px-3 py-1.5 rounded-lg bg-[#B85D36] hover:bg-[#9E4B28] text-white text-[11px] font-bold transition active:scale-95 cursor-pointer shadow-xs whitespace-nowrap"
                  >
                    {dict.admin_courses_btn_studio}
                  </button>
                  {course.course_type === 'online' && (
                    <button
                      type="button"
                      onClick={() => {
                        setReminderCourseId(course.id);
                        setReminderTimeLabel(course.schedule || 'چهارشنبه ساعت ۱۸:۰۰');
                        setReminderFeedback(null);
                        setIsReminderModalOpen(true);
                      }}
                      className="p-2 rounded-lg border border-[#B85D36]/30 text-[#B85D36] dark:text-[#E08A63] hover:bg-[#FBF0EB] dark:hover:bg-[#E08A63]/15 transition active:scale-95 cursor-pointer"
                      title="ارسال اعلان فوری جلسه آنلاین"
                    >
                      <BellRing className="w-3.5 h-3.5" />
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => openEditCourseModal(course)}
                    className="p-2 rounded-lg border border-zinc-200 dark:border-zinc-700 text-zinc-600 dark:text-zinc-300 hover:border-[#B85D36] hover:text-[#B85D36] transition active:scale-95 cursor-pointer"
                    title="ویرایش مشخصات و کاور"
                  >
                    <Edit className="w-3.5 h-3.5" />
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      triggerDelete({
                        id: `course-${course.id}`,
                        title: course.title_fa,
                        onCommit: () => deleteCourse(course.id),
                      })
                    }
                    className="p-2 rounded-lg text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 transition active:scale-95 cursor-pointer"
                    title={dict.admin_courses_btn_delete_tooltip}
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            ))
          )}
        </div>

        {/* Desktop Table */}
        <div className="hidden lg:block overflow-x-auto">
          <table className="w-full min-w-[860px] text-xs text-start">
            <thead>
              <tr className="border-b border-[#E6DFD5]/80 dark:border-[#2A2622] text-[#6E655F] dark:text-[#A89F96] bg-[#F7F4EF]/70 dark:bg-[#141210]/60">
                <th scope="col" className="py-3.5 px-4 font-medium text-start min-w-[280px]">{dict.admin_courses_th_title}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">{dict.admin_courses_th_subject}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">{dict.admin_courses_th_type}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">{dict.admin_courses_th_episodes}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">{dict.admin_courses_th_price}</th>
                <th scope="col" className="py-3.5 px-4 font-medium text-start whitespace-nowrap">{dict.admin_courses_th_actions}</th>
              </tr>
            </thead>
            <motion.tbody
              key={`${selectedCategory}-${selectedKindFilter}-${search}`}
              initial={reduceMotion ? false : { opacity: 0.4, y: 4 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: reduceMotion ? 0 : 0.18, ease: [0.16, 1, 0.3, 1] }}
              className="divide-y divide-zinc-100 dark:divide-zinc-800/60"
            >
              {coursesList.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-8 text-center text-zinc-400">
                    درس‌گفتاری با این مشخصات یافت نشد.
                  </td>
                </tr>
              ) : (
                coursesList.map((course) => (
                  <tr key={course.id} className="hover:bg-zinc-50 dark:hover:bg-zinc-900/40 transition">
                    <td className="py-3 px-4 font-bold text-zinc-900 dark:text-zinc-100 min-w-[280px]">
                      <div className="flex items-center gap-3">
                        <img
                          src={course.thumbnail || '/images/ostad_zanjirzan.jpg'}
                          alt={course.title_fa}
                          className="w-11 h-11 rounded-xl object-cover border border-zinc-200 dark:border-zinc-700 shrink-0 shadow-xs"
                        />
                        <div className="min-w-0">
                          <div className="flex items-center gap-2">
                            <span className="line-clamp-1 block text-sm">{course.title_fa}</span>
                            <span className={`px-2 py-0.5 rounded-md text-[10px] font-bold shrink-0 whitespace-nowrap ${
                              course.content_kind === 'studio_course'
                                ? 'bg-purple-100 dark:bg-purple-950/40 text-purple-700 dark:text-purple-300 border border-purple-200 dark:border-purple-800'
                                : 'bg-amber-100/70 dark:bg-amber-950/40 text-[#B85D36] dark:text-[#E08A63] border border-amber-200 dark:border-amber-900/40'
                            }`}>
                              {course.content_kind === 'studio_course' ? 'دوره استودیویی' : 'دروس و نشست‌ها'}
                            </span>
                          </div>
                          <span className="text-[11px] text-zinc-400 font-normal mt-0.5 block truncate">
                            مدرس: حجت الاسلام دکتر زنجیرزن حسینی
                          </span>
                        </div>
                      </div>
                    </td>
                    <td className="py-3 px-4 text-zinc-600 dark:text-zinc-400 font-medium whitespace-nowrap">
                      <span className="px-2.5 py-1 rounded-lg bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300 text-[11px] font-medium whitespace-nowrap">
                        {course.subject || 'فلسفه'}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-zinc-600 dark:text-zinc-400 whitespace-nowrap">
                      <div className="flex items-center gap-1.5 whitespace-nowrap">
                        {course.media_type === 'video' ? (
                          <Video className="w-3.5 h-3.5 text-[#B85D36] shrink-0" />
                        ) : (
                          <Headphones className="w-3.5 h-3.5 text-[#B85D36] shrink-0" />
                        )}
                        <span>
                          {course.course_type === 'online'
                            ? dict.admin_courses_type_online
                            : dict.admin_courses_type_offline}
                        </span>
                      </div>
                    </td>
                    <td className="py-3 px-4 font-num text-zinc-600 dark:text-zinc-400 whitespace-nowrap">
                      {toLocale(course.chapters?.length || 0)} {dict.admin_courses_unit_session}
                    </td>
                    <td className="py-3 px-4 font-bold text-[#B85D36] whitespace-nowrap">
                      {course.price_fa || dict.admin_courses_price_free}
                    </td>
                    <td className="py-3 px-4 whitespace-nowrap">
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => setSelectedCourseForStudio(course.id)}
                          className="px-3 py-1.5 rounded-lg bg-[#B85D36] hover:bg-[#9E4B28] text-white text-[11px] font-bold transition active:scale-95 cursor-pointer shadow-xs whitespace-nowrap"
                        >
                          {dict.admin_courses_btn_studio}
                        </button>
                        {course.course_type === 'online' && (
                          <button
                            type="button"
                            onClick={() => {
                              setReminderCourseId(course.id);
                              setReminderTimeLabel(course.schedule || 'چهارشنبه ساعت ۱۸:۰۰');
                              setReminderFeedback(null);
                              setIsReminderModalOpen(true);
                            }}
                            className="p-2 rounded-lg border border-[#B85D36]/30 text-[#B85D36] dark:text-[#E08A63] hover:bg-[#FBF0EB] dark:hover:bg-[#E08A63]/15 transition active:scale-95 cursor-pointer"
                            title="ارسال اعلان فوری جلسه آنلاین"
                          >
                            <BellRing className="w-3.5 h-3.5" />
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => openEditCourseModal(course)}
                          className="p-2 rounded-lg border border-zinc-200 dark:border-zinc-700 text-zinc-600 dark:text-zinc-300 hover:border-[#B85D36] hover:text-[#B85D36] transition active:scale-95 cursor-pointer"
                          title="ویرایش مشخصات و کاور"
                        >
                          <Edit className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            triggerDelete({
                              id: `course-${course.id}`,
                              title: course.title_fa,
                              onCommit: () => deleteCourse(course.id),
                            })
                          }
                          className="p-2 rounded-lg text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 transition active:scale-95 cursor-pointer"
                          title={dict.admin_courses_btn_delete_tooltip}
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </motion.tbody>
          </table>
        </div>
      </div>

      {/* Episode Studio Modal (Manage & Upload Video/Audio Sessions) */}
      <AnimatePresence>
      {activeStudioCourse && (
        <motion.div
          key="studio-course-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="studio-course-modal-title"
          initial={reduceMotion ? false : { opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={reduceMotion ? undefined : { opacity: 0 }}
          transition={{ duration: reduceMotion ? 0 : 0.18 }}
          className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4"
        >
          <motion.div
            key="studio-course-card"
            initial={reduceMotion ? false : { opacity: 0, scale: 0.96, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={reduceMotion ? undefined : { opacity: 0, scale: 0.96, y: 10 }}
            transition={reduceMotion ? { duration: 0 } : { duration: 0.22, ease: [0.16, 1, 0.3, 1] }}
            className="surface-card rounded-[24px] max-w-2xl w-full max-h-[90vh] overflow-y-auto p-6 space-y-5 text-start shadow-2xl"
          >
            <div className="flex items-center justify-between border-b border-[#E6DFD5]/80 dark:border-[#2A2622] pb-4">
              <div>
                <h3 id="studio-course-modal-title" className="text-base font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
                  {dict.admin_courses_studio_title} {activeStudioCourse.title_fa}
                </h3>
                <p className="text-xs text-zinc-500 mt-1">
                  آپلود و مدیریت جلسات ویدیویی (MP4) و صوتی (MP3/WAV) این درس‌گفتار
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedCourseForStudio(null)}
                className="w-8 h-8 rounded-xl text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800 flex items-center justify-center transition active:scale-95 cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <h4 className="text-xs font-bold text-zinc-600 dark:text-zinc-300">
                  {dict.admin_courses_studio_episodes_list} ({toLocale(activeStudioCourse.chapters?.length || 0)})
                </h4>
                {activeStudioCourse.seasons && activeStudioCourse.seasons.length > 0 && (
                  <span className="px-2 py-0.5 rounded-md bg-[#B85D36]/10 text-[#B85D36] dark:text-[#E08A63] text-[11px] font-bold">
                    {toLocale(activeStudioCourse.seasons.length)} سرفصل
                  </span>
                )}
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => setIsAddingSeason(true)}
                  className="px-3.5 py-2 rounded-xl border border-zinc-200 dark:border-zinc-800 hover:border-[#B85D36] text-zinc-700 dark:text-zinc-200 text-xs font-bold flex items-center gap-1.5 cursor-pointer shadow-xs active:scale-95 transition whitespace-nowrap"
                  title="افزودن سرفصل جدید برای گروه‌بندی فصلی جلسات"
                >
                  <FolderPlus className="w-3.5 h-3.5 text-[#B85D36]" />
                  <span>+ افزودن سرفصل جدید</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setSelectedChapterForHandout(null);
                    handoutFileInputRef.current?.click();
                  }}
                  disabled={isUploadingHandout}
                  className="px-3.5 py-2 rounded-xl border border-zinc-200 dark:border-zinc-800 hover:border-[#B85D36] text-zinc-700 dark:text-zinc-200 text-xs font-bold flex items-center gap-1.5 cursor-pointer shadow-xs active:scale-95 transition disabled:opacity-50 whitespace-nowrap"
                  title="آپلود جزوه PDF و ایندکس خودکار در هوش مصنوعی دوره"
                >
                  <FileText className="w-3.5 h-3.5 text-[#B85D36]" />
                  <span>{isUploadingHandout ? 'درحال ایندکس...' : 'آپلود جزوه درس (PDF)'}</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setTargetSeasonForUpload(null);
                    setIsMediaUploaderOpen(true);
                  }}
                  className="px-4 py-2 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold flex items-center gap-2 cursor-pointer shadow-xs active:scale-95 transition whitespace-nowrap"
                >
                  <Upload className="w-3.5 h-3.5" />
                  <span>+ آپلود جلسه جدید</span>
                </button>
              </div>
            </div>

            {/* Inline Add Season Input */}
            <AnimatePresence>
              {isAddingSeason && (
                <motion.div
                  initial={reduceMotion ? false : { opacity: 0, height: 0 }}
                  animate={{ opacity: 1, height: 'auto' }}
                  exit={reduceMotion ? undefined : { opacity: 0, height: 0 }}
                  transition={{ duration: reduceMotion ? 0 : 0.2, ease: [0.16, 1, 0.3, 1] }}
                  className="overflow-hidden"
                >
                  <div className="p-3.5 rounded-2xl bg-zinc-50 dark:bg-zinc-900 border border-[#B85D36]/40 flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
                    <input
                      type="text"
                      placeholder="عنوان سرفصل یا فصل جدید (مثلاً: فصل اول: مبادی تصوریه علم اصول)..."
                      value={newSeasonTitle}
                      onChange={(e) => setNewSeasonTitle(e.target.value)}
                      className="flex-1 bg-white dark:bg-[#181614] border border-zinc-200 dark:border-zinc-700 rounded-xl px-3 py-2 text-xs text-zinc-900 dark:text-zinc-100 focus:outline-none focus:border-[#B85D36]"
                    />
                    <div className="flex items-center gap-2 shrink-0">
                      <button
                        type="button"
                        onClick={async () => {
                          if (!newSeasonTitle.trim()) return;
                          const newSeason: CourseSeason = {
                            id: `season-${Date.now()}`,
                            title: newSeasonTitle.trim(),
                            order: (activeStudioCourse.seasons?.length || 0) + 1,
                          };
                          await addSeason(activeStudioCourse.id, newSeason);
                          setNewSeasonTitle('');
                          setIsAddingSeason(false);
                        }}
                        className="px-4 py-2 rounded-xl bg-[#B85D36] text-white text-xs font-bold transition active:scale-95 cursor-pointer"
                      >
                        ثبت سرفصل
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setNewSeasonTitle('');
                          setIsAddingSeason(false);
                        }}
                        className="px-3 py-2 rounded-xl border border-zinc-200 dark:border-zinc-700 text-zinc-500 text-xs transition active:scale-95 cursor-pointer"
                      >
                        انصراف
                      </button>
                    </div>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>

            <input
              ref={handoutFileInputRef}
              type="file"
              accept=".pdf,.txt,.doc,.docx"
              className="hidden"
              onChange={handleHandoutUpload}
            />

            {handoutUploadItem && (
              <FileUploadProgress
                items={[handoutUploadItem]}
                compact
                onRemove={() => setHandoutUploadItem(null)}
              />
            )}

            {/* Episodes List: Grouped by Season if seasons exist */}
            {activeStudioCourse.seasons && activeStudioCourse.seasons.length > 0 ? (
              <div className="space-y-4 max-h-[55vh] overflow-y-auto pe-1">
                {activeStudioCourse.seasons.filter((s) => !isPending(`season-${s.id}`)).map((season, sIdx) => {
                  const seasonEpisodes = (activeStudioCourse.chapters || []).filter(
                    (ch) =>
                      !isPending(`ep-${activeStudioCourse.id}-${ch.id}`) &&
                      (ch.season_id === season.id || (!ch.season_id && sIdx === 0))
                  );
                  return (
                    <div
                      key={season.id}
                      className="p-3.5 rounded-2xl bg-zinc-50 dark:bg-zinc-900/60 border border-zinc-200 dark:border-zinc-800 space-y-3"
                    >
                      {/* Season Header */}
                      <div className="flex items-center justify-between pb-2 border-b border-zinc-200/60 dark:border-zinc-800/60">
                        <div className="flex items-center gap-2">
                          <span className="w-6 h-6 rounded-lg bg-[#B85D36]/10 dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] flex items-center justify-center font-bold text-xs font-num">
                            {toLocale(sIdx + 1)}
                          </span>
                          <span className="font-bold text-xs text-zinc-900 dark:text-zinc-100">
                            {season.title}
                          </span>
                          <span className="text-[11px] text-zinc-400 font-num">
                            ({toLocale(seasonEpisodes.length)} جلسه)
                          </span>
                        </div>
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => {
                              setTargetSeasonForUpload(season.id);
                              setIsMediaUploaderOpen(true);
                            }}
                            className="px-2.5 py-1 rounded-lg bg-[#B85D36]/10 hover:bg-[#B85D36]/20 text-[#B85D36] dark:text-[#E08A63] text-[11px] font-bold flex items-center gap-1 transition cursor-pointer"
                            title="افزودن جلسه به این فصل"
                          >
                            <Plus className="w-3 h-3" />
                            <span>افزودن جلسه</span>
                          </button>
                          <button
                            type="button"
                            onClick={async () => {
                              const nextId = (activeStudioCourse.chapters?.length || 0) + 1;
                              const quizTitle = `آزمون ارزیابی ${season.title}`;
                              await addEpisode(activeStudioCourse.id, {
                                id: nextId,
                                season_id: season.id,
                                title_fa: quizTitle,
                                duration: '۱۰ دقیقه',
                                isFreePreview: false,
                                media_type: 'quiz',
                              });
                              setQuizChapterTarget({ id: nextId, title: quizTitle });
                            }}
                            className="px-2.5 py-1 rounded-lg bg-[#FBF0EB] dark:bg-[#E08A63]/15 hover:bg-[#B85D36] hover:text-white text-[#B85D36] dark:text-[#E08A63] text-[11px] font-bold flex items-center gap-1 transition cursor-pointer"
                            title="افزودن آزمون به این سرفصل (مانند جلسه)"
                          >
                            <ClipboardCheck className="w-3 h-3" />
                            <span>افزودن آزمون</span>
                          </button>
                          <button
                            type="button"
                            onClick={() =>
                              triggerDelete({
                                id: `season-${season.id}`,
                                title: `سرفصل ${season.title}`,
                                onCommit: () => deleteSeason(activeStudioCourse.id, season.id),
                              })
                            }
                            className="p-1 text-zinc-400 hover:text-rose-600 transition cursor-pointer"
                            title="حذف سرفصل"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </div>

                      {/* Season Episodes */}
                      <div className="space-y-2">
                        {seasonEpisodes.length === 0 ? (
                          <p className="text-[11px] text-zinc-400 py-2 text-center">
                            هنوز جلسه‌ای برای این سرفصل ثبت نشده است.
                          </p>
                        ) : (
                          seasonEpisodes.map((ch, idx) => {
                            const isQuiz = ch.media_type === 'quiz';
                            const hasVideo = Boolean(ch.videoUrl || ch.media_type === 'video');
                            return (
                              <div
                                key={ch.id}
                                className="p-3 rounded-xl bg-white dark:bg-[#181614] border border-zinc-200 dark:border-zinc-800 flex items-center justify-between gap-3 text-xs hover:border-[#B85D36]/40 transition"
                              >
                                <div className="flex items-center gap-2.5 min-w-0">
                                  <span className="font-mono text-zinc-400 font-num">[{toLocale(idx + 1)}]</span>
                                  {isQuiz ? (
                                    <ClipboardCheck className="w-4 h-4 text-[#B85D36] shrink-0" />
                                  ) : hasVideo ? (
                                    <FileVideo className="w-4 h-4 text-[#B85D36] shrink-0" />
                                  ) : (
                                    <FileAudio className="w-4 h-4 text-[#B85D36] shrink-0" />
                                  )}
                                  <span className="font-bold text-zinc-900 dark:text-zinc-100 truncate">
                                    {ch.title_fa}
                                  </span>
                                  <span className="px-2 py-0.5 rounded-md bg-zinc-100 dark:bg-zinc-800 text-[10px] font-bold">
                                    {isQuiz ? 'آزمون' : hasVideo ? 'ویدیو' : 'صوت'}
                                  </span>
                                  {ch.isFreePreview && (
                                    <span className="px-2 py-0.5 rounded-md bg-[#B85D36]/15 text-[#B85D36] text-[10px] font-bold">
                                      رایگان
                                    </span>
                                  )}
                                </div>
                                <div className="flex items-center gap-1.5 shrink-0">
                                  <span className="font-num text-zinc-500">{ch.duration}</span>
                                  <button
                                    type="button"
                                    onClick={() => setQuizChapterTarget({ id: ch.id, title: ch.title_fa })}
                                    className="px-2 py-1 rounded-lg bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] hover:bg-[#B85D36] hover:text-white text-[11px] font-bold flex items-center gap-1 active:scale-95 transition cursor-pointer"
                                    title="تعریف و ویرایش آزمونک این فصل"
                                  >
                                    <ClipboardCheck className="w-3.5 h-3.5" />
                                    <span className="hidden sm:inline">آزمونک</span>
                                  </button>
                                  {!isQuiz && (
                                    <button
                                      type="button"
                                      onClick={() => {
                                        setEditingChapterForMedia(ch);
                                        setIsMediaUploaderOpen(true);
                                      }}
                                      className="p-1.5 rounded-lg text-zinc-500 hover:text-[#B85D36] hover:bg-zinc-100 dark:hover:bg-zinc-800 active:scale-95 transition cursor-pointer"
                                      title="آپلود و جایگزینی فایل صوتی یا ویدیویی این جلسه"
                                    >
                                      <Upload className="w-4 h-4" />
                                    </button>
                                  )}
                                  <button
                                    type="button"
                                    onClick={() => {
                                      setSelectedChapterForHandout({ id: ch.id, title: ch.title_fa });
                                      handoutFileInputRef.current?.click();
                                    }}
                                    className="p-1.5 rounded-lg text-zinc-500 hover:text-[#B85D36] hover:bg-zinc-100 dark:hover:bg-zinc-800 active:scale-95 transition cursor-pointer"
                                    title="آپلود جزوه PDF این جلسه"
                                  >
                                    <FileText className="w-4 h-4" />
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() =>
                                      triggerDelete({
                                        id: `ep-${activeStudioCourse.id}-${ch.id}`,
                                        title: ch.title_fa,
                                        onCommit: () => deleteEpisode(activeStudioCourse.id, ch.id),
                                      })
                                    }
                                    className="p-1.5 rounded-lg text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 active:scale-95 transition cursor-pointer"
                                    title={dict.admin_courses_studio_delete_ep_tooltip}
                                  >
                                    <Trash2 className="w-4 h-4" />
                                  </button>
                                </div>
                              </div>
                            );
                          })
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            ) : (
              <div className="space-y-2.5 max-h-80 overflow-y-auto pe-1">
                {activeStudioCourse.chapters?.length === 0 ? (
                  <div className="p-6 text-center text-xs text-zinc-400 rounded-2xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800">
                    هنوز جلسه‌ای برای این دوره ثبت نشده است. برای گروه‌بندی مانند سبزلرن ابتدا «+ افزودن سرفصل جدید» را بزنید.
                  </div>
                ) : (
                  activeStudioCourse.chapters?.map((ch, idx) => {
                    const hasVideo = Boolean(ch.videoUrl || ch.media_type === 'video');
                    return (
                      <div
                        key={ch.id}
                        className="p-3.5 rounded-2xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 flex items-center justify-between gap-3 text-xs hover:border-[#B85D36]/40 transition"
                      >
                        <div className="flex items-center gap-2.5 min-w-0">
                          <span className="font-mono text-zinc-400 font-num">[{toLocale(idx + 1)}]</span>
                          {hasVideo ? (
                            <FileVideo className="w-4 h-4 text-[#B85D36] shrink-0" />
                          ) : (
                            <FileAudio className="w-4 h-4 text-[#B85D36] shrink-0" />
                          )}
                          <span className="font-bold text-zinc-900 dark:text-zinc-100 truncate">
                            {ch.title_fa}
                          </span>
                          <span className="px-2 py-0.5 rounded-md bg-zinc-200/70 dark:bg-zinc-800 text-[10px] font-bold">
                            {hasVideo ? 'ویدیو' : 'صوت'}
                          </span>
                          {ch.isFreePreview && (
                            <span className="px-2 py-0.5 rounded-md bg-[#B85D36]/15 text-[#B85D36] text-[10px] font-bold">
                              رایگان
                            </span>
                          )}
                        </div>
                        <div className="flex items-center gap-1.5 shrink-0">
                          <span className="font-num text-zinc-500">{ch.duration}</span>
                          <button
                            type="button"
                            onClick={() => setQuizChapterTarget({ id: ch.id, title: ch.title_fa })}
                            className="px-2 py-1 rounded-lg bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] hover:bg-[#B85D36] hover:text-white text-[11px] font-bold flex items-center gap-1 active:scale-95 transition cursor-pointer"
                            title="تعریف و ویرایش آزمونک این فصل"
                          >
                            <ClipboardCheck className="w-3.5 h-3.5" />
                            <span className="hidden sm:inline">آزمونک</span>
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setEditingChapterForMedia(ch);
                              setIsMediaUploaderOpen(true);
                            }}
                            className="p-1.5 rounded-lg text-zinc-500 hover:text-[#B85D36] hover:bg-zinc-100 dark:hover:bg-zinc-800 active:scale-95 transition cursor-pointer"
                            title="آپلود و جایگزینی فایل صوتی یا ویدیویی این جلسه"
                          >
                            <Upload className="w-4 h-4" />
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setSelectedChapterForHandout({ id: ch.id, title: ch.title_fa });
                              handoutFileInputRef.current?.click();
                            }}
                            className="p-1.5 rounded-lg text-zinc-500 hover:text-[#B85D36] hover:bg-zinc-100 dark:hover:bg-zinc-800 active:scale-95 transition cursor-pointer"
                            title="آپلود جزوه PDF این جلسه"
                          >
                            <FileText className="w-4 h-4" />
                          </button>
                          <button
                            type="button"
                            onClick={() =>
                              triggerDelete({
                                id: `ep-${activeStudioCourse.id}-${ch.id}`,
                                title: ch.title_fa,
                                onCommit: () => deleteEpisode(activeStudioCourse.id, ch.id),
                              })
                            }
                            className="p-1.5 rounded-lg text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 active:scale-95 transition cursor-pointer"
                            title={dict.admin_courses_studio_delete_ep_tooltip}
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </div>
                      </div>
                    );
                  })
                )}
              </div>
            )}
          </motion.div>
        </motion.div>
      )}
      </AnimatePresence>

      {/* Create / Edit Course Modal */}
      <AnimatePresence>
      {isCourseModalOpen && (
        <motion.div
          key="course-edit-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="course-edit-modal-title"
          initial={reduceMotion ? false : { opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={reduceMotion ? undefined : { opacity: 0 }}
          transition={{ duration: reduceMotion ? 0 : 0.18 }}
          className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4"
        >
          <motion.div
            key="course-edit-card"
            initial={reduceMotion ? false : { opacity: 0, scale: 0.96, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={reduceMotion ? undefined : { opacity: 0, scale: 0.96, y: 10 }}
            transition={reduceMotion ? { duration: 0 } : { duration: 0.22, ease: [0.16, 1, 0.3, 1] }}
            className="surface-card rounded-[24px] max-w-4xl w-full p-6 space-y-4 text-start shadow-2xl max-h-[92vh] overflow-y-auto"
          >
            <div className="flex items-center justify-between border-b border-[#E6DFD5]/80 dark:border-[#2A2622] pb-3">
              <h3 id="course-edit-modal-title" className="text-base font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
                {editingCourseId ? 'ویرایش مشخصات و کاور درس‌گفتار' : dict.admin_courses_modal_title}
              </h3>
              <button
                type="button"
                onClick={() => setIsCourseModalOpen(false)}
                className="w-8 h-8 rounded-xl text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800 flex items-center justify-center transition active:scale-95 cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleSaveCourse} className="space-y-4">
              {/* Course Cover Image Uploader */}
              <div className="p-4 rounded-2xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 space-y-3">
                <div className="flex items-center justify-between">
                  <label className="text-xs font-bold text-zinc-800 dark:text-zinc-200 flex items-center gap-1.5">
                    <ImageIcon className="w-4 h-4 text-[#B85D36]" />
                    <span>تصویر کاور درس‌گفتار:</span>
                  </label>
                  <input
                    ref={coverInputRef}
                    type="file"
                    accept="image/*"
                    onChange={handleCoverFileSelect}
                    className="hidden"
                  />
                  <button
                    type="button"
                    onClick={() => coverInputRef.current?.click()}
                    disabled={isUploadingCover}
                    className="px-3 py-1.5 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold flex items-center gap-1.5 cursor-pointer active:scale-95 transition"
                  >
                    {isUploadingCover ? (
                      <RotateCw className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <Upload className="w-3.5 h-3.5" />
                    )}
                    <span>{isUploadingCover ? 'در حال آپلود...' : 'آپلود عکس کاور'}</span>
                  </button>
                </div>

                <div className="flex items-center gap-3">
                  <img
                    src={formThumbnail || '/images/ostad_zanjirzan.jpg'}
                    alt="Course Cover Preview"
                    className="w-20 h-14 rounded-xl object-cover border border-zinc-300 dark:border-zinc-700 shrink-0 shadow-xs"
                  />
                  <input
                    type="text"
                    dir="ltr"
                    value={formThumbnail}
                    onChange={(e) => setFormThumbnail(e.target.value)}
                    placeholder="/images/ostad_zanjirzan.jpg"
                    className="flex-1 px-3 py-2 rounded-xl bg-white dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800 text-xs font-mono"
                  />
                </div>
                {coverUploadItem && (
                  <FileUploadProgress
                    items={[coverUploadItem]}
                    compact
                    onRemove={() => setCoverUploadItem(null)}
                  />
                )}
              </div>

              {/* Content Kind Selector (دروس و نشست‌ها vs دوره‌ها - با الهام از معماری نفحات) */}
              <div className="p-4 rounded-2xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 space-y-2.5">
                <div className="flex items-center justify-between">
                  <label className="text-xs font-bold text-zinc-800 dark:text-zinc-200">
                    {dict.admin_courses_field_content_kind || 'نوع محتوا و طبقه‌بندی اثر:'}
                  </label>
                  <span className="text-[10px] text-zinc-400 font-normal">
                    تفکیک جلسات حوزوی/دانشگاهی از آموزش‌های استودیویی
                  </span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  <button
                    type="button"
                    onClick={() => setFormContentKind('lecture_session')}
                    className={`p-3 rounded-xl border text-start transition flex items-start gap-2.5 cursor-pointer ${
                      formContentKind === 'lecture_session'
                        ? 'bg-white dark:bg-[#1C1E22] border-[#B85D36] dark:border-[#E08A63] shadow-xs ring-1 ring-[#B85D36]/30'
                        : 'bg-transparent border-zinc-200 dark:border-zinc-800 hover:bg-zinc-100 dark:hover:bg-zinc-800/50'
                    }`}
                  >
                    <div
                      className={`w-4 h-4 rounded-full border mt-0.5 flex items-center justify-center shrink-0 ${
                        formContentKind === 'lecture_session'
                          ? 'border-[#B85D36] dark:border-[#E08A63] bg-[#B85D36] dark:bg-[#E08A63]'
                          : 'border-zinc-400'
                      }`}
                    >
                      {formContentKind === 'lecture_session' && (
                        <div className="w-1.5 h-1.5 rounded-full bg-white" />
                      )}
                    </div>
                    <div className="min-w-0">
                      <span className="block text-xs font-bold text-zinc-900 dark:text-zinc-100">
                        دروس و نشست‌ها (حوزوی / دانشگاهی)
                      </span>
                      <span className="text-[10px] text-zinc-500 dark:text-zinc-400 block mt-0.5 leading-relaxed">
                        آرشیو جلسات کلاسی حوزه و دانشگاه، درس خارج و پیوند کلاس‌های آنلاین اسکای‌روم
                      </span>
                    </div>
                  </button>

                  <button
                    type="button"
                    onClick={() => setFormContentKind('studio_course')}
                    className={`p-3 rounded-xl border text-start transition flex items-start gap-2.5 cursor-pointer ${
                      formContentKind === 'studio_course'
                        ? 'bg-white dark:bg-[#1C1E22] border-[#B85D36] dark:border-[#E08A63] shadow-xs ring-1 ring-[#B85D36]/30'
                        : 'bg-transparent border-zinc-200 dark:border-zinc-800 hover:bg-zinc-100 dark:hover:bg-zinc-800/50'
                    }`}
                  >
                    <div
                      className={`w-4 h-4 rounded-full border mt-0.5 flex items-center justify-center shrink-0 ${
                        formContentKind === 'studio_course'
                          ? 'border-[#B85D36] dark:border-[#E08A63] bg-[#B85D36] dark:bg-[#E08A63]'
                          : 'border-zinc-400'
                      }`}
                    >
                      {formContentKind === 'studio_course' && (
                        <div className="w-1.5 h-1.5 rounded-full bg-white" />
                      )}
                    </div>
                    <div className="min-w-0">
                      <span className="block text-xs font-bold text-zinc-900 dark:text-zinc-100">
                        دوره آموزشی استودیویی (جامع و تدوین‌شده)
                      </span>
                      <span className="text-[10px] text-zinc-500 dark:text-zinc-400 block mt-0.5 leading-relaxed">
                        دوره‌های ویژه ضبط‌شده در استودیو با کیفیت بالا، فصل‌بندی فصلی و کارگاهی
                      </span>
                    </div>
                  </button>
                </div>
              </div>

              <div>
                <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                  {dict.admin_courses_modal_field_title}
                </label>
                <input
                  type="text"
                  placeholder={dict.admin_courses_modal_title_placeholder}
                  value={formTitle}
                  onChange={(e) => setFormTitle(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs font-bold outline-none focus:border-[#B85D36] transition-colors"
                  required
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                    {dict.admin_courses_modal_field_subject}
                  </label>
                  <ThemedSelect
                    value={formCategory}
                    onChange={setFormCategory}
                    options={categories.map((c) => ({ value: c.name_fa || '', label: c.name_fa || '' }))}
                  />
                </div>

                <div>
                  <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                    {dict.admin_courses_modal_field_type}
                  </label>
                  <ThemedSelect
                    value={formType}
                    onChange={(val) => setFormType(val as 'offline' | 'online')}
                    options={[
                      { value: 'offline', label: dict.admin_courses_type_offline },
                      { value: 'online', label: dict.admin_courses_type_online },
                    ]}
                  />
                </div>

              {/* Online Class Calendar & Skyroom URL Integration */}
              {formType === 'online' && (
                <div className="col-span-1 sm:col-span-2 p-4 rounded-2xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 space-y-3.5">
                  <div>
                    <label className="text-xs font-bold text-zinc-800 dark:text-zinc-200 block mb-1">
                      زمان‌بندی کلاس برخط و جلسات (ترکیب تقویم شمسی و ورودی متنی):
                    </label>
                    <PersianCalendarPicker
                      value={formSchedule}
                      onChange={setFormSchedule}
                      placeholder="مثال: دوشنبه‌ها ساعت ۱۸:۰۰ الی ۱۹:۳۰"
                    />
                  </div>

                  <div>
                    <label className="text-xs font-bold text-zinc-800 dark:text-zinc-200 block mb-1">
                      آدرس یا شناسه اتاق اسکای‌روم (جهت ورود با توکن احراز هویت):
                    </label>
                    <input
                      type="text"
                      dir="ltr"
                      placeholder="https://www.skyroom.online/ch/zanjirzan/live"
                      value={formSkyroomUrl}
                      onChange={(e) => setFormSkyroomUrl(e.target.value)}
                      className="w-full px-3.5 py-2 rounded-xl bg-white dark:bg-zinc-950 border border-zinc-200 dark:border-zinc-800 text-xs font-mono outline-none focus:border-[#B85D36] transition-colors"
                    />
                  </div>
                </div>
              )}

                <div>
                  <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                    فرمت رسانه دوره
                  </label>
                  <ThemedSelect
                    value={formMediaType}
                    onChange={(val) => setFormMediaType(val as 'video' | 'audio')}
                    options={[
                      { value: 'video', label: 'دوره ویدیویی' },
                      { value: 'audio', label: 'دوره صوتی' },
                    ]}
                  />
                </div>
              </div>

              <div>
                <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                  {dict.admin_courses_modal_field_price}
                </label>
                <input
                  type="text"
                  placeholder={dict.admin_courses_modal_price_placeholder}
                  value={formPrice}
                  onChange={(e) => setFormPrice(e.target.value)}
                  className="w-full px-3.5 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36] transition-colors"
                />
              </div>

              <div>
                <label className="text-xs font-bold text-zinc-700 dark:text-zinc-300 block mb-1.5">
                  {dict.admin_courses_modal_field_desc} (ویرایشگر پیشرفته CMS)
                </label>
                <RichTextCmsEditor
                  value={formDesc}
                  onChange={setFormDesc}
                  placeholder="اهداف آموزشی، مبانی استدلال، پیش‌نیازها و سرفصل‌های تفصیلی درس‌گفتار..."
                />
              </div>

              {/* Visual Live Course Card Preview */}
              <div className="p-4 rounded-2xl bg-zinc-100/70 dark:bg-[#0E0F12] border border-zinc-200 dark:border-zinc-800 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-bold text-zinc-700 dark:text-zinc-300 flex items-center gap-1.5">
                    <Eye className="w-3.5 h-3.5 text-[#B85D36] dark:text-[#E08A63]" />
                    <span>پیش‌نمایش زنده کارت در ویترین سایت:</span>
                  </span>
                  <span className="text-[10px] font-mono text-zinc-400">پیش‌نمایش در لحظه</span>
                </div>

                <div className="max-w-sm mx-auto bg-white dark:bg-[#181614] border border-zinc-200 dark:border-zinc-800 rounded-2xl overflow-hidden shadow-xs">
                  <div className="relative aspect-video w-full overflow-hidden bg-zinc-900">
                    <img
                      src={formThumbnail || '/images/ostad_zanjirzan.jpg'}
                      alt="Preview"
                      className="w-full h-full object-cover"
                    />
                    <div className="absolute top-2.5 start-2.5 flex items-center gap-1.5">
                      <span className="px-2 py-0.5 rounded-md bg-black/60 backdrop-blur-md text-[10px] font-bold text-white">
                        {formCategory}
                      </span>
                      <span className="px-2 py-0.5 rounded-md bg-[#B85D36] text-[10px] font-bold text-white">
                        {formContentKind === 'studio_course' ? 'دوره استودیویی' : 'دروس و نشست‌ها'}
                      </span>
                    </div>
                    <div className="absolute bottom-2.5 end-2.5 px-2 py-0.5 rounded-md bg-black/60 backdrop-blur-md text-[10px] text-zinc-200 font-num">
                      {formType === 'online'
                        ? 'کلاس آنلاین اسکای‌روم'
                        : formMediaType === 'video'
                        ? 'ویدیویی و صوتی'
                        : 'صوتی کلاسی'}
                    </div>
                  </div>

                  <div className="p-3.5 space-y-2 text-start">
                    <h4 className="text-xs font-bold text-zinc-900 dark:text-zinc-100 line-clamp-1 font-dana">
                      {formTitle.trim() || 'عنوان درس‌گفتار یا دوره جدید...'}
                    </h4>
                    <div className="flex items-center justify-between text-[11px] text-zinc-500 dark:text-zinc-400">
                      <span>مدرس: حجت الاسلام دکتر زنجیرزن حسینی</span>
                      <span className="font-bold text-[#B85D36] dark:text-[#E08A63]">
                        {formPrice || 'رایگان'}
                      </span>
                    </div>
                  </div>
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2 border-t border-zinc-100 dark:border-zinc-800">
                <button
                  type="button"
                  onClick={() => setIsCourseModalOpen(false)}
                  className="px-4 py-2 rounded-xl border border-zinc-200 dark:border-zinc-800 text-xs text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition active:scale-95 cursor-pointer"
                >
                  {dict.admin_courses_modal_btn_cancel}
                </button>
                <button
                  type="submit"
                  disabled={isSubmittingCourse}
                  className="px-5 py-2 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] disabled:opacity-50 text-white text-xs font-bold transition active:scale-95 cursor-pointer"
                >
                  {isSubmittingCourse
                    ? dict.admin_courses_submitting
                    : editingCourseId
                    ? 'ذخیره تغییرات دوره'
                    : dict.admin_courses_modal_btn_submit}
                </button>
              </div>
            </form>
          </motion.div>
        </motion.div>
      )}
      </AnimatePresence>

      {/* Real Video + Audio Uploader / Replacer Modal */}
      {isMediaUploaderOpen && activeStudioCourse && (
        <AudioUploaderModal
          isOpen={isMediaUploaderOpen}
          courseTitle={activeStudioCourse.title_fa}
          editingChapter={editingChapterForMedia}
          onClose={() => {
            setEditingChapterForMedia(null);
            setIsMediaUploaderOpen(false);
          }}
          onUploadSuccess={async (data) => {
            if (editingChapterForMedia) {
              await updateEpisode(activeStudioCourse.id, editingChapterForMedia.id, {
                title_fa: data.title_fa,
                duration: data.duration,
                isFreePreview: data.isFreePreview,
                audioUrl: data.audioUrl,
                videoUrl: data.videoUrl,
                media_type: data.media_type || (data.videoUrl ? 'video' : 'audio'),
              });
              setEditingChapterForMedia(null);
              setIsMediaUploaderOpen(false);
              return;
            }
            const nextId = (activeStudioCourse.chapters?.length || 0) + 1;
            const ch: AudioChapter = {
              id: nextId,
              title_fa: data.title_fa,
              duration: data.duration,
              isFreePreview: data.isFreePreview,
              audioUrl: data.audioUrl,
              videoUrl: data.videoUrl,
              media_type: data.media_type || (data.videoUrl ? 'video' : 'audio'),
              season_id: targetSeasonForUpload || undefined,
            };
            await addEpisode(activeStudioCourse.id, ch);
            setTargetSeasonForUpload(null);
            setIsMediaUploaderOpen(false);
          }}
        />
      )}

      {/* Class Reminder & SMS Dispatch Modal */}
      <AnimatePresence>
      {isReminderModalOpen && (
        <motion.div
          key="reminder-modal-backdrop"
          role="dialog"
          aria-modal="true"
          initial={reduceMotion ? false : { opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={reduceMotion ? undefined : { opacity: 0 }}
          transition={{ duration: reduceMotion ? 0 : 0.18 }}
          className="fixed inset-0 z-50 bg-black/50 backdrop-blur-xs flex items-center justify-center p-4"
        >
          <motion.div
            key="reminder-modal-card"
            initial={reduceMotion ? false : { opacity: 0, scale: 0.94, y: 12 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={reduceMotion ? undefined : { opacity: 0, scale: 0.94, y: 12 }}
            transition={reduceMotion ? { duration: 0 } : { type: 'spring', stiffness: 420, damping: 32 }}
            className="surface-card rounded-[24px] max-w-md w-full p-6 space-y-4 text-start shadow-xl"
          >
            <div className="flex items-center justify-between border-b border-[#E6DFD5]/70 dark:border-[#2A2622] pb-3">
              <h3 className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2] flex items-center gap-2">
                <BellRing className="w-4 h-4 text-[#B85D36]" />
                <span>ارسال یادآوری جلسه و پیامک به دانشجویان</span>
              </h3>
              <button
                type="button"
                onClick={() => setIsReminderModalOpen(false)}
                className="w-8 h-8 rounded-lg text-[#8C827A] hover:text-[#1F1A17] dark:hover:text-white flex items-center justify-center cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form
              onSubmit={async (e) => {
                e.preventDefault();
                if (!reminderCourseId || !reminderTimeLabel.trim()) return;
                setIsSendingReminder(true);
                setReminderFeedback(null);
                try {
                  const res = await apiClient.notifications.sendClassReminder({
                    course_id: reminderCourseId,
                    session_time_label: reminderTimeLabel.trim(),
                    custom_message: reminderMessage.trim() || undefined,
                    send_sms: reminderSendSms,
                  });
                  setReminderFeedback(
                    `${res.message} (پیامک: ${res.sms_dispatched_count} مورد · وضعیت: ${res.sms_mode})`
                  );
                } catch (err: any) {
                  setReminderFeedback(err?.message || 'خطا در ارسال یادآوری جلسه.');
                } finally {
                  setIsSendingReminder(false);
                }
              }}
              className="space-y-3"
            >
              <div className="p-3 rounded-xl bg-[#FBF0EB]/70 dark:bg-[#E08A63]/10 border border-[#B85D36]/20 text-[11px] text-[#6E655F] dark:text-[#D5CEC6] leading-relaxed">
                یادآوری خودکار جلسات آنلاین از بخش «تنظیمات کلان CMS» زمان‌بندی می‌شود. از این فرم برای ارسال اعلان فوری تغییر زمان یا یادآوری اضطراری به دانشجویان ثبت‌نام‌شده استفاده کنید.
              </div>

              <div>
                <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                  انتخاب دوره
                </label>
                <ThemedSelect
                  value={reminderCourseId}
                  onChange={setReminderCourseId}
                  options={Object.values(courses).map((c) => ({ value: c.id, label: c.title_fa }))}
                />
              </div>

              <div>
                <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                  زمان برگزاری جلسه (تقویم شمسی)
                </label>
                <PersianCalendarPicker
                  value={reminderTimeLabel}
                  onChange={setReminderTimeLabel}
                />
              </div>

              <div>
                <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                  متن پیام یادآوری (اختیاری)
                </label>
                <textarea
                  rows={3}
                  value={reminderMessage}
                  onChange={(e) => setReminderMessage(e.target.value)}
                  placeholder="در صورت خالی بودن، متن استاندارد با نام دوره، ساعت و استاد ارسال می‌شود."
                  className="w-full px-3 py-2 rounded-xl bg-[#F7F4EF] dark:bg-[#1F1A17] border border-[#E6DFD5] dark:border-[#22242A] text-xs outline-none focus:border-[#B85D36]"
                />
              </div>

              <label className="flex items-center gap-2 text-xs text-zinc-700 dark:text-zinc-300 cursor-pointer">
                <input
                  type="checkbox"
                  checked={reminderSendSms}
                  onChange={(e) => setReminderSendSms(e.target.checked)}
                  className="accent-[#B85D36]"
                />
                <span>ارسال هم‌زمان پیامک (SMS) به شماره موبایل دانشجویان ثبت‌نام‌شده</span>
              </label>

              {reminderFeedback && (
                <div className="p-3 rounded-xl bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-xs font-medium text-[#B85D36] dark:text-[#E08A63]">
                  {reminderFeedback}
                </div>
              )}

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setIsReminderModalOpen(false)}
                  className="px-4 py-2 rounded-xl border border-[#E6DFD5] dark:border-[#22242A] text-xs text-zinc-600 dark:text-zinc-400 cursor-pointer"
                >
                  بستن
                </button>
                <button
                  type="submit"
                  disabled={isSendingReminder}
                  className="px-5 py-2 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold cursor-pointer disabled:opacity-60"
                >
                  {isSendingReminder ? 'در حال ارسال...' : 'ارسال یادآوری'}
                </button>
              </div>
            </form>
          </motion.div>
        </motion.div>
      )}
      </AnimatePresence>

      {activeStudioCourse && quizChapterTarget && (
        <ChapterQuizBuilderModal
          isOpen={Boolean(quizChapterTarget)}
          courseId={activeStudioCourse.id}
          chapterId={quizChapterTarget.id}
          chapterTitle={quizChapterTarget.title}
          onClose={() => setQuizChapterTarget(null)}
        />
      )}

      <UndoDeleteBar pending={pending} onUndo={undo} onExpire={expire} />
    </div>
  );
}
