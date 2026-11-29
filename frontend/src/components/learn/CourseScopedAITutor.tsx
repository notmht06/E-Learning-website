'use client';

import React, { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { Sparkles, Send, BookOpen, Clock, RotateCcw, User, Bot, Copy, Check, RefreshCw, ThumbsUp, ThumbsDown, Download } from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';
import { apiClient } from '@/services/apiClient';
import { SCHOLAR_NAME } from '@/lib/constants';

export interface CourseScopedAITutorProps {
  courseId: string;
  courseTitle: string;
  chapterId?: number;
  chapterTitle?: string;
  subject?: string;
  onSeekToSecond?: (sec: number) => void;
}

interface CitationItem {
  source: string;
  page_or_session: string;
  snippet: string;
  media_type?: string;
  timestamp_label?: string;
  start_sec?: number;
}

interface TutorMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  citations?: CitationItem[];
  suggestedFollowups?: string[];
}

function TypingDots() {
  return (
    <span className="inline-flex items-center gap-1 py-1 px-0.5" aria-label="در حال نگارش...">
      {[0, 1, 2].map((i) => (
        <motion.span
          key={i}
          className="w-1.5 h-1.5 rounded-full bg-[#B85D36] dark:bg-[#E08A63]"
          animate={{ y: [0, -4, 0], opacity: [0.45, 1, 0.45] }}
          transition={{
            duration: 0.75,
            repeat: Infinity,
            delay: i * 0.14,
            ease: 'easeInOut',
          }}
        />
      ))}
    </span>
  );
}

export function CourseScopedAITutor({
  courseId,
  courseTitle,
  chapterId = 1,
  chapterTitle = '',
  subject = 'حکمت متعالیه',
  onSeekToSecond,
}: CourseScopedAITutorProps) {
  const { currentLang, toLocale, dict, isRtl } = useLanguage();
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [copiedMsgId, setCopiedMsgId] = useState<string | null>(null);
  const [feedbackMap, setFeedbackMap] = useState<Record<string, 'up' | 'down'>>({});
  const threadRef = useRef<HTMLDivElement>(null);

  const handleCopyMessage = (msgId: string, content: string) => {
    if (!content) return;
    navigator.clipboard?.writeText(content).catch(() => {});
    setCopiedMsgId(msgId);
    setTimeout(() => setCopiedMsgId((prev) => (prev === msgId ? null : prev)), 2000);
  };

  const handleExportChat = () => {
    const lines = messages.map((m) =>
      `${m.role === 'user' ? 'پرسش دانشجو' : 'دستیار هوشمند'}:\n${m.content}\n`
    );
    const blob = new Blob([lines.join('\n---\n\n')], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `chat-${courseId}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleRegenerate = (msgIndex: number) => {
    if (isLoading) return;
    for (let i = msgIndex - 1; i >= 0; i--) {
      if (messages[i].role === 'user' && messages[i].content) {
        handleSend(messages[i].content);
        break;
      }
    }
  };

  const welcomeText =
    currentLang === 'en'
      ? `Welcome to the dedicated AI Scholarly Tutor for "${courseTitle}". Ask any question regarding the arguments, proofs, and terminology of this course.`
      : currentLang === 'ar'
      ? `مرحباً بك في المساعد العلمي الذكي الخاص بدورة «${courseTitle}». اطرح أي سؤال حول براهين ومصطلحات هذه الدورة.`
      : `به دستیار هوشمند اختصاصی دوره «${courseTitle}» خوش آمدید. هر پرسشی پیرامون براهین، اصطلاحات و مباحث مطرح‌شده در جلسات این دوره دارید مطرح فرمایید.`;

  const defaultFollowups =
    currentLang === 'en'
      ? [
          `What is the main thesis of ${courseTitle}?`,
          'How does the professor prove the Primacy of Existence?',
          'Explain the key terminology of this session.',
        ]
      : currentLang === 'ar'
      ? [
          `ما هي المسألة المحورية في ${courseTitle}؟`,
          'كيف يقرر الأستاذ برهان أصالة الوجود؟',
          'اشرح المصطلحات الأساسية في هذه الجلسة.',
        ]
      : [
          'خلاصه این جلسه چیست؟',
          'نکات کلیدی و براهین درس را فهرست کن',
          'توضیح ساده‌تر این مبحث',
        ];

  const [messages, setMessages] = useState<TutorMessage[]>([
    {
      id: 'welcome',
      role: 'assistant',
      content: welcomeText,
      suggestedFollowups: defaultFollowups,
    },
  ]);

  useEffect(() => {
    setMessages([
      {
        id: 'welcome',
        role: 'assistant',
        content: welcomeText,
        suggestedFollowups: defaultFollowups,
      },
    ]);
  }, [courseId, currentLang, welcomeText]);

  useEffect(() => {
    if (threadRef.current) {
      threadRef.current.scrollTo({
        top: threadRef.current.scrollHeight,
        behavior: 'smooth',
      });
    }
  }, [messages, isLoading]);

  const handleSend = async (customQuery?: string) => {
    const q = (customQuery || input).trim();
    if (!q || isLoading) return;

    const userMsg: TutorMessage = {
      id: `u-${Date.now()}`,
      role: 'user',
      content: q,
    };
    const botId = `a-${Date.now() + 1}`;

    setMessages((prev) => [
      ...prev,
      userMsg,
      { id: botId, role: 'assistant', content: '' },
    ]);
    setInput('');
    setIsLoading(true);

    try {
      const contextualPrompt = `[دوره فعلی دانشجو: ${courseTitle} (${courseId}) - ${chapterTitle}] پرسش: ${q}`;
      const res = await apiClient.ai.streamChat(
        {
          message: contextualPrompt,
          course_id: courseId,
          subject_filter: subject,
          lang: currentLang,
        },
        (liveText) => {
          setMessages((prev) =>
            prev.map((m) => (m.id === botId ? { ...m, content: liveText } : m))
          );
        }
      );

      setMessages((prev) =>
        prev.map((m) =>
          m.id === botId
            ? {
                ...m,
                content: res.reply,
                citations: res.citations,
                suggestedFollowups: res.suggested_followups,
              }
            : m
        )
      );
    } catch (err) {
      console.error('CourseScopedAITutor streamChat error:', err);
      setMessages((prev) =>
        prev.map((m) =>
          m.id === botId
            ? {
                ...m,
                content: dict.ai_tutor_error_msg,
              }
            : m
        )
      );
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] rounded-3xl shadow-xs flex flex-col overflow-hidden text-start">
      {/* Chatbot Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-4 bg-[#FAF8F5] dark:bg-[#141210] border-b border-[#E6DFD5] dark:border-[#2A2622]">
        <div className="flex items-center gap-3 min-w-0">
          <div className="w-10 h-10 rounded-2xl bg-[#B85D36] text-[#F7F4EF] flex items-center justify-center shrink-0 shadow-xs">
            <Sparkles className="w-5 h-5 text-[#E8B874]" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <h3 className="text-sm font-bold text-[#1F1A17] dark:text-[#F7F4EF] truncate">
                {dict.ai_tutor_title}
              </h3>
              <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-[#B85D36]/10 text-[#B85D36] dark:text-[#E08A63] border border-[#B85D36]/20 shrink-0">
                AI
              </span>
            </div>
            <p className="text-xs text-zinc-500 font-dana truncate">
              {courseTitle} • {dict.scholar_name || SCHOLAR_NAME}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <motion.button
            type="button"
            whileTap={{ scale: 0.95 }}
            onClick={handleExportChat}
            title="ذخیره گفتگو"
            aria-label="ذخیره گفتگو"
            className="px-2.5 py-1.5 rounded-xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] text-xs text-zinc-600 dark:text-zinc-300 hover:border-[#B85D36] hover:text-[#B85D36] dark:hover:text-[#E08A63] inline-flex items-center gap-1.5 leading-none cursor-pointer transition"
          >
            <Download className="w-3.5 h-3.5 shrink-0" />
            <span className="hidden sm:inline">ذخیره</span>
          </motion.button>
          <motion.button
            type="button"
            whileTap={{ scale: 0.95 }}
            onClick={() =>
              setMessages([
                {
                  id: 'welcome-reset',
                  role: 'assistant',
                  content: welcomeText,
                  suggestedFollowups: defaultFollowups,
                },
              ])
            }
            className="px-3 py-1.5 rounded-xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] text-xs text-zinc-600 dark:text-zinc-300 hover:border-[#B85D36] hover:text-[#B85D36] dark:hover:text-[#E08A63] inline-flex items-center gap-1.5 leading-none cursor-pointer transition"
          >
            <RotateCcw className="w-3.5 h-3.5 shrink-0" />
            <span>{dict.ai_tutor_reset}</span>
          </motion.button>
        </div>
      </div>

      {/* Scrollable Chat Thread */}
      <div
        ref={threadRef}
        className="flex-1 p-4 sm:p-5 space-y-4 max-h-[460px] min-h-[300px] overflow-y-auto bg-[#FBF9F6]/60 dark:bg-[#12100E]/40"
      >
        <AnimatePresence initial={false}>
          {messages.map((msg, msgIdx) => {
            const isUser = msg.role === 'user';
            return (
              <motion.div
                key={msg.id}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
                className={`flex flex-col ${isUser ? 'items-end' : 'items-start'} space-y-2`}
              >
                <div
                  className={`flex items-end gap-2.5 max-w-[92%] sm:max-w-[85%] ${
                    isUser ? 'flex-row-reverse' : 'flex-row'
                  }`}
                >
                  {/* Avatar */}
                  <div
                    className={`w-7 h-7 rounded-xl flex items-center justify-center shrink-0 mb-0.5 ${
                      isUser
                        ? 'bg-[#B85D36]/15 text-[#B85D36] dark:text-[#E08A63]'
                        : 'bg-[#1F1A17] dark:bg-[#2A2622] text-[#E8B874]'
                    }`}
                  >
                    {isUser ? <User className="w-3.5 h-3.5" /> : <Bot className="w-3.5 h-3.5" />}
                  </div>

                  {/* Message Bubble */}
                  <div
                    className={`rounded-2xl px-4 py-3 text-xs sm:text-sm leading-relaxed shadow-2xs ${
                      isUser
                        ? 'bg-[#B85D36] text-[#F7F4EF] rounded-be-sm'
                        : 'bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] text-[#1F1A17] dark:text-zinc-200 rounded-bs-sm'
                    }`}
                  >
                    {msg.content ? (
                      <div className="space-y-2">
                        <p className="whitespace-pre-line text-start font-dana leading-[1.75]">
                          {msg.content}
                        </p>
                        {!isUser && (
                          <div className="flex items-center justify-end gap-1 pt-1">
                            <button
                              type="button"
                              onClick={() =>
                                setFeedbackMap((prev) => ({
                                  ...prev,
                                  [msg.id]: prev[msg.id] === 'up' ? (undefined as unknown as 'up') : 'up',
                                }))
                              }
                              aria-label="پاسخ مفید بود"
                              title="پاسخ مفید بود"
                              className={`p-1.5 rounded-lg transition-colors cursor-pointer ${
                                feedbackMap[msg.id] === 'up'
                                  ? 'text-emerald-600 bg-emerald-50 dark:bg-emerald-950/30'
                                  : 'text-[#8C827A] hover:text-[#B85D36] hover:bg-[#FBF0EB] dark:hover:bg-[#E08A63]/15'
                              }`}
                            >
                              <ThumbsUp className="w-3 h-3" />
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                setFeedbackMap((prev) => ({
                                  ...prev,
                                  [msg.id]: prev[msg.id] === 'down' ? (undefined as unknown as 'down') : 'down',
                                }))
                              }
                              aria-label="پاسخ نیاز به بهبود دارد"
                              title="پاسخ نیاز به بهبود دارد"
                              className={`p-1.5 rounded-lg transition-colors cursor-pointer ${
                                feedbackMap[msg.id] === 'down'
                                  ? 'text-red-600 bg-red-50 dark:bg-red-950/30'
                                  : 'text-[#8C827A] hover:text-[#B85D36] hover:bg-[#FBF0EB] dark:hover:bg-[#E08A63]/15'
                              }`}
                            >
                              <ThumbsDown className="w-3 h-3" />
                            </button>
                            {msgIdx === messages.length - 1 && msgIdx > 0 && (
                              <button
                                type="button"
                                onClick={() => handleRegenerate(msgIdx)}
                                disabled={isLoading}
                                aria-label="بازتولید پاسخ"
                                title="بازتولید پاسخ"
                                className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] leading-none text-[#8C827A] hover:text-[#B85D36] hover:bg-[#FBF0EB] dark:hover:bg-[#E08A63]/15 transition-colors cursor-pointer disabled:opacity-50"
                              >
                                <RefreshCw className="w-3 h-3 shrink-0" />
                                <span>بازتولید</span>
                              </button>
                            )}
                            <button
                              type="button"
                              onClick={() => handleCopyMessage(msg.id, msg.content)}
                              aria-label={copiedMsgId === msg.id ? 'کپی شد' : 'کپی پاسخ'}
                              title={copiedMsgId === msg.id ? 'کپی شد' : 'کپی پاسخ'}
                              className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] leading-none text-[#8C827A] hover:text-[#B85D36] hover:bg-[#FBF0EB] dark:hover:bg-[#E08A63]/15 transition-colors cursor-pointer"
                            >
                              {copiedMsgId === msg.id ? (
                                <>
                                  <Check className="w-3 h-3 text-emerald-600 shrink-0" />
                                  <span className="text-emerald-600">کپی شد</span>
                                </>
                              ) : (
                                <>
                                  <Copy className="w-3 h-3 shrink-0" />
                                  <span>کپی</span>
                                </>
                              )}
                            </button>
                          </div>
                        )}
                      </div>
                    ) : isLoading ? (
                      <TypingDots />
                    ) : null}

                    {/* Citations */}
                    {msg.citations && msg.citations.length > 0 && (
                      <div className="mt-3 pt-3 border-t border-[#E6DFD5] dark:border-[#2A2622] space-y-2">
                        <span className="text-[11px] font-bold text-[#B85D36] dark:text-[#E08A63] flex items-center gap-1">
                          <BookOpen className="w-3.5 h-3.5" />
                          <span>{dict.ai_tutor_citations_title}</span>
                        </span>
                        {msg.citations.map((cite, idx) => (
                          <div
                            key={idx}
                            className="p-3 rounded-xl bg-[#FAF8F5] dark:bg-[#141210] border border-[#E6DFD5] dark:border-[#2A2622] text-xs space-y-1"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-bold text-[#1F1A17] dark:text-zinc-100">
                                {cite.source}
                              </span>
                              {cite.timestamp_label && (
                                <button
                                  type="button"
                                  onClick={() => {
                                    if (onSeekToSecond && typeof cite.start_sec === 'number') {
                                      onSeekToSecond(cite.start_sec);
                                    }
                                  }}
                                  className="px-2 py-0.5 rounded-md bg-[#B85D36]/10 text-[#B85D36] dark:text-[#E08A63] font-num text-[11px] flex items-center gap-1 cursor-pointer hover:bg-[#B85D36] hover:text-white transition"
                                >
                                  <Clock className="w-3 h-3" />
                                  <span>{toLocale(cite.timestamp_label)}</span>
                                </button>
                              )}
                            </div>
                            <p className="text-[11px] text-zinc-500">{cite.page_or_session}</p>
                            <p className="text-xs text-zinc-600 dark:text-zinc-400 font-dana">
                              «{cite.snippet}»
                            </p>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>

                {/* Quick-Prompt Chips */}
                {msg.suggestedFollowups && msg.suggestedFollowups.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 ps-9 pt-0.5">
                    {msg.suggestedFollowups.map((fup, i) => (
                      <motion.button
                        key={i}
                        type="button"
                        whileHover={{ y: -1 }}
                        whileTap={{ scale: 0.97 }}
                        onClick={() => handleSend(fup)}
                        disabled={isLoading}
                        className="px-3 py-1.5 rounded-xl bg-white dark:bg-[#181614] hover:border-[#B85D36] hover:text-[#B85D36] dark:hover:text-[#E08A63] border border-[#E6DFD5] dark:border-[#2A2622] text-[11px] text-zinc-700 dark:text-zinc-300 transition cursor-pointer font-dana disabled:opacity-50"
                      >
                        {fup}
                      </motion.button>
                    ))}
                  </div>
                )}
              </motion.div>
            );
          })}
        </AnimatePresence>
      </div>

      {/* Docked Input Composer */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          handleSend();
        }}
        className="flex items-center gap-2 p-3 sm:p-4 bg-[#FAF8F5] dark:bg-[#141210] border-t border-[#E6DFD5] dark:border-[#2A2622]"
      >
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={dict.ai_tutor_input_placeholder}
          className="flex-1 px-4 py-2.5 rounded-xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] text-xs sm:text-sm outline-none focus:border-[#B85D36] dark:focus:border-[#E08A63] font-dana transition-colors"
        />
        <motion.button
          type="submit"
          whileTap={{ scale: 0.92 }}
          whileHover={{ scale: 1.04 }}
          disabled={!input.trim() || isLoading}
          aria-label={dict.ai_tutor_submit_btn || 'ارسال'}
          title={dict.ai_tutor_submit_btn || 'ارسال'}
          className="w-9 h-9 rounded-full bg-[#B85D36] hover:bg-[#9E4B28] disabled:opacity-45 text-[#F7F4EF] flex items-center justify-center transition-colors cursor-pointer shrink-0 shadow-xs"
        >
          <Send className="w-4 h-4" />
        </motion.button>
      </form>
    </div>
  );
}
