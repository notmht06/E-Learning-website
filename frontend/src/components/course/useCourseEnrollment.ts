'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/context/AuthContext';
import { useCart } from '@/context/CartContext';
import { useLanguage } from '@/context/LanguageContext';

export function useCourseEnrollment(courseId: string) {
  const router = useRouter();
  const { localizeHref } = useLanguage();
  const { user, enrollCourse } = useAuth();
  const {
    items: cartItems,
    isOpen: isCartOpen,
    openCart,
    closeCart,
    addItem,
    removeItem,
  } = useCart();
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const isEnrolled = !!user && (user.role === 'ADMIN' || user.enrolledCourseIds.includes(courseId));

  const handleEnroll = async (title: string, price: string) => {
    if (!user) {
      router.push(localizeHref(`/login?redirect=${encodeURIComponent(`/courses/${courseId}`)}`));
      return;
    }
    setIsLoading(true);
    setError(null);
    const isFreeCourse = !price || /رایگان|free|مجانی|وقف/i.test(price);
    try {
      if (isFreeCourse) {
        await enrollCourse(courseId);
      } else {
        addItem({
          id: courseId,
          title: `ثبت‌نام: ${title}`,
          price,
          type: 'course',
          itemType: 'course',
        });
        openCart();
      }
    } catch (err: any) {
      setError(err?.message || 'خطا در ثبت‌نام دوره. لطفاً مجدداً تلاش کنید.');
    } finally {
      setIsLoading(false);
    }
  };

  return {
    user,
    isEnrolled,
    isLoading,
    error,
    cartItems,
    isCartOpen,
    openCart,
    closeCart,
    removeItem,
    handleEnroll,
  };
}
