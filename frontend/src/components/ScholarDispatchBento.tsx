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
      <div className="bg-white dark:bg-[#141518] border border-[#E5E7EB] dark:border-[#22242A] rounded-3xl p-6 sm:p-8 shadow-xs space-y-4">
        <div className="space-y-2">
          <h2 className="text-lg sm:text-xl font-bold text-[#0C0D0E] dark:text-[#FFFFFF]">
            {dict.dispatch_title}
          </h2>
          <p className="text-sm sm:text-base text-zinc-600 dark:text-zinc-400 leading-relaxed">
            {dict.dispatch_desc}
          </p>
        </div>

        {isSubmitted ? (
          <div className="p-3 rounded-2xl bg-[#FFFFFF] dark:bg-[#18191D] border border-[#1B3B6F]/30 text-sm font-medium flex items-center justify-center gap-2 text-[#1B3B6F] dark:text-[#6B94E8] max-w-sm mx-auto">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{dict.dispatch_success}</span>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="flex flex-col sm:flex-row gap-2 max-w-md mx-auto pt-2">
            <input
              type="text"
              required
              value={contactInput}
              onChange={(e) => setContactInput(e.target.value)}
              placeholder={dict.dispatch_placeholder}
              className="flex-1 px-4 py-3 rounded-full bg-[#FFFFFF] dark:bg-[#0C0D0E] border border-[#E5E7EB] dark:border-[#22242A] text-sm text-[#0C0D0E] dark:text-[#FFFFFF] placeholder-zinc-400 focus:outline-none focus:border-[#1B3B6F] transition"
            />
            <button
              type="submit"
              disabled={isSubmitting}
              className="px-6 py-3 rounded-full bg-[#1B3B6F] hover:bg-[#142D57] disabled:opacity-60 text-[#FFFFFF] text-sm font-bold transition flex items-center justify-center gap-2 cursor-pointer shadow-xs"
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
