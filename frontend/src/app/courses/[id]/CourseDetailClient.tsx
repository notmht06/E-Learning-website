'use client';

import React, { useState } from 'react';
import { useRouter } from 'next/navigation';
import { Sparkles, BookOpen } from 'lucide-react';
import { Navbar } from '@/components/Navbar';
import { CartModal } from '@/components/CartModal';
import { AuthModal } from '@/components/auth/AuthModal';
import { coursesDatabase } from '@/lib/data';
import { getLocalizedCourse } from '@/lib/localization';
import { useData } from '@/context/DataContext';
import { useLanguage } from '@/context/LanguageContext';
import { useAuth } from '@/context/AuthContext';
import { CourseDetailHero } from '@/components/course/CourseDetailHero';
import { CourseSyllabusAccordion } from '@/components/course/CourseSyllabusAccordion';
import { CourseInstructorCard } from '@/components/course/CourseInstructorCard';
import { CourseReviewsSection } from '@/components/course/CourseReviewsSection';
import { CourseEnrollmentCard } from '@/components/course/CourseEnrollmentCard';
import { StickyEnrollmentBar } from '@/components/course/StickyEnrollmentBar';
import { useCourseEnrollment } from '@/components/course/useCourseEnrollment';
import { CourseScopedAITutor } from '@/components/learn/CourseScopedAITutor';

export function CourseDetailClient({ courseId }: { courseId: string }) {
  const router = useRouter();
  const { user, isAuthenticated } = useAuth();
  const { courses, siteConfig } = useData();
  const aiEnabled = Boolean(siteConfig?.ai_enabled);
  const course = courses[courseId] || courses['course-mantiq-mabadi'] || Object.values(coursesDatabase)[0];
  const { currentLang, dict, toLocale, localizeHref } = useLanguage();

  const [isAuthModalOpen, setIsAuthModalOpen] = useState(false);
  const [targetChapterOnLogin, setTargetChapterOnLogin] = useState<number | undefined>(undefined);
  const [activeDetailTab, setActiveDetailTab] = useState<'syllabus' | 'ai'>('syllabus');

  const locCourse = getLocalizedCourse(course, currentLang);
  const title = locCourse?.title || course.title_fa;
  const price = locCourse?.price || course.price_fa || (currentLang === 'en' ? 'Free (Endowment)' : 'رایگان (وقف عام)');

  const handleRequestLogin = (chapterIndex?: number) => {
    setTargetChapterOnLogin(chapterIndex);
    setIsAuthModalOpen(true);
  };

  const handleAuthSuccess = () => {
    setIsAuthModalOpen(false);
    const chapterQuery = targetChapterOnLogin !== undefined ? `?chapter=${targetChapterOnLogin}` : '';
    router.push(localizeHref(`/courses/${course.id}/learn${chapterQuery}`));
  };

  const {
    isEnrolled,
    isLoading,
    error,
    cartItems,
    isCartOpen,
    openCart,
    closeCart,
    removeItem,
    handleEnroll,
  } = useCourseEnrollment(course.id);

  return (
    <div className="min-h-screen flex flex-col selection:bg-[#B85D36]/20 selection:text-[#B85D36] pb-16 bg-[#F7F4EF] dark:bg-[#1F1A17] text-zinc-900 dark:text-zinc-100 transition-colors">
      <Navbar cartCount={cartItems.length} onOpenCart={openCart} />

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-12 flex-1 w-full text-start">
        {/* Stage 6: Sabzlearn-Inspired 2-Column Hero & Preview Media Player */}
        <CourseDetailHero
          course={course}
          title={title}
          level={locCourse?.level || course.level_fa}
          duration={locCourse?.duration || course.duration_fa}
          sessionsCount={course.chapters?.length || course.episodes_count || 0}
          description={locCourse?.desc || course.desc_fa}
          price={price}
          isEnrolled={isEnrolled}
          isLoading={isLoading}
          onEnroll={() => handleEnroll(title, price)}
          onRequestLogin={() => handleRequestLogin(0)}
          dict={dict}
          currentLang={currentLang}
          toLocale={toLocale}
        />

        {/* Stage 7: Course Syllabus Accordion, Course-Level AI Tutor, Scholar Biography & FAQ Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start pt-4 border-t border-[#E6DFD5] dark:border-[#24262D]">
          {/* Main 8-Column Content Flow */}
          <div className="lg:col-span-8 space-y-8">
            {/* Course-Level Navigation Tabs */}
            <div
              role="tablist"
              aria-label="بخش‌های دوره"
              className="grid grid-cols-2 gap-1.5 p-1 rounded-2xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#24262D] shadow-xs"
            >
              <button
                type="button"
                role="tab"
                aria-selected={activeDetailTab === 'syllabus'}
                onClick={() => setActiveDetailTab('syllabus')}
                className={`px-4 py-2.5 rounded-xl text-xs font-bold transition flex items-center justify-center gap-2 cursor-pointer ${
                  activeDetailTab === 'syllabus'
                    ? 'bg-[#B85D36] text-[#F7F4EF] shadow-xs'
                    : 'text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100'
                }`}
              >
                <BookOpen className="w-4 h-4 shrink-0" />
                <span>سرفصل‌ها و معرفی دوره</span>
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={activeDetailTab === 'ai'}
                onClick={() => setActiveDetailTab('ai')}
                className={`px-4 py-2.5 rounded-xl text-xs font-bold transition flex items-center justify-center gap-2 cursor-pointer ${
                  activeDetailTab === 'ai'
                    ? 'bg-[#B85D36] text-[#F7F4EF] shadow-xs'
                    : 'text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-zinc-100'
                }`}
              >
                <Sparkles className="w-4 h-4 shrink-0" />
                <span>{aiEnabled ? 'دستیار هوشمند دوره' : `دستیار هوشمند دوره (${dict.ai_coming_soon_badge})`}</span>
              </button>
            </div>

            {activeDetailTab === 'ai' ? (
              <div className="space-y-4">
                {aiEnabled ? (
                  isAuthenticated ? (
                    <CourseScopedAITutor
                      courseId={course.id}
                      courseTitle={title}
                      subject={course.subject}
                    />
                  ) : (
                    <div className="rounded-2xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#24262D] p-6 text-center space-y-3">
                      <div className="w-11 h-11 rounded-2xl bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] flex items-center justify-center mx-auto">
                        <Sparkles className="w-5 h-5" />
                      </div>
                      <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100">
                        گفتگو با دستیار هوشمند دوره
                      </h3>
                      <p className="text-xs text-zinc-500 max-w-md mx-auto leading-relaxed">
                        برای پرسش از دستیار هوشمند درباره سرفصل‌ها، منابع درسی و مفاهیم این دوره، وارد حساب کاربری خود شوید.
                      </p>
                      <button
                        type="button"
                        onClick={() => handleRequestLogin(0)}
                        className="px-5 py-2.5 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold transition cursor-pointer"
                      >
                        ورود و شروع گفتگو
                      </button>
                    </div>
                  )
                ) : (
                  <CourseScopedAITutor
                    courseId={course.id}
                    courseTitle={title}
                    subject={course.subject}
                  />
                )}
              </div>
            ) : (
              <>
                <CourseSyllabusAccordion
                  course={course}
                  chapters={course.chapters || []}
                  locChapters={locCourse?.chapters}
                  isEnrolled={isEnrolled}
                  onRequestLogin={handleRequestLogin}
                />

                <CourseInstructorCard />

                <CourseReviewsSection courseId={course.id} />
              </>
            )}
          </div>

          {/* Sticky Enrollment Card Sidebar */}
          <div className="lg:col-span-4 sticky top-24">
            <CourseEnrollmentCard
              courseId={course.id}
              price={price}
              isEnrolled={isEnrolled}
              isLoading={isLoading}
              error={error}
              driveFolderId={course.driveFolderId}
              telegramUrl={course.telegramUrl}
              courseType={course.course_type}
              schedule={course.schedule}
              capacity={course.capacity}
              enrolledCount={course.enrolledCount}
              skyroomUrl={course.skyroomUrl}
              onEnroll={() => handleEnroll(title, price)}
              dict={dict}
              currentLang={currentLang}
            />
          </div>
        </div>
      </main>

      {/* Stage 6: Floating Sticky Enrollment Bar on Scroll */}
      <StickyEnrollmentBar
        course={course}
        title={title}
        price={price}
        isEnrolled={isEnrolled}
        isLoading={isLoading}
        onEnroll={() => handleEnroll(title, price)}
      />

      <CartModal
        isOpen={isCartOpen}
        items={cartItems}
        currentLang={currentLang}
        onClose={closeCart}
        onRemoveItem={removeItem}
      />

      <AuthModal
        isOpen={isAuthModalOpen}
        onClose={() => setIsAuthModalOpen(false)}
        onSuccess={handleAuthSuccess}
        title="برای مشاهده این جلسه وارد شوید"
        subtitle="این جلسه به‌صورت رایگان در دسترس است. برای تماشای آن کافی است وارد حساب کاربری خود شوید یا یک حساب جدید بسازید."
      />
    </div>
  );
}
