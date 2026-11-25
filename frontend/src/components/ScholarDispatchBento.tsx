'use client';

import React, { useState, useEffect } from 'react';
import { Send, CheckCircle2, Loader2 } from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';
import { apiClient } from '@/services/apiClient';

export function ScholarDispatchBento() {
  const { dict } = useLanguage();
  const [contactInput, setContactInput] = useState('');
  const [isSubmitted, setIsSubmitted] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (typeof window !== 'undefined') {
      const saved = localStorage.getItem('zan_dispatch_subscribed');
      if (saved) {
        setIsSubmitted(true);
        setContactInput(saved);
      }
    }
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = contactInput.trim();
    if (!trimmed || isSubmitting) return;

    setIsSubmitting(true);
    try {
      await apiClient.auth.subscribe(trimmed);
    } catch (subErr) {
      console.warn('Subscribe API call failed, falling back to local storage:', subErr);
    } finally {
      setIsSubmitted(true);
      setIsSubmitting(false);
      if (typeof window !== 'undefined') {
        localStorage.setItem('zan_dispatch_subscribed', trimmed);
      }
    }
  };

  return (
    <section id="closing-cta" className="max-w-3xl mx-auto px-4 sm:px-6 w-full text-center">
      <div className="surface-card rounded-[24px] p-7 sm:p-9 space-y-5">
        <div className="space-y-2">
          <h2 className="text-lg sm:text-xl font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
            {dict.dispatch_title}
          </h2>
          <p className="text-sm sm:text-base text-[#6E655F] dark:text-[#A89F96] leading-relaxed">
            {dict.dispatch_desc}
          </p>
        </div>

        {isSubmitted ? (
          <div className="p-3 rounded-2xl bg-[#FBF0EB] dark:bg-[#211E1B] text-sm font-medium flex items-center justify-center gap-2 text-[#B85D36] dark:text-[#E08A63] max-w-sm mx-auto">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{dict.dispatch_success}</span>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="flex flex-col sm:flex-row gap-2.5 max-w-md mx-auto pt-1">
            <input
              type="text"
              required
              value={contactInput}
              onChange={(e) => setContactInput(e.target.value)}
              placeholder={dict.dispatch_placeholder}
              className="flex-1 px-4 py-3 rounded-xl surface-inset text-sm text-[#1F1A17] dark:text-[#FAF7F2] placeholder-[#6E655F]/70 focus:outline-none focus:ring-2 focus:ring-[#B85D36]/30 transition"
            />
            <button
              type="submit"
              disabled={isSubmitting}
              className="px-6 py-3 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] disabled:opacity-60 text-white text-sm font-bold transition-[background-color,transform] duration-200 active:scale-[0.97] flex items-center justify-center gap-2 cursor-pointer shadow-xs"
            >
              {isSubmitting ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <>
                  <span>{dict.dispatch_btn}</span>
                  <Send className="w-3.5 h-3.5" />
                </>
              )}
            </button>
          </form>
        )}
      </div>
    </section>
  );
}
