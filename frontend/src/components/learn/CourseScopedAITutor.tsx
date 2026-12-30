'use client';

import React, { useState, useEffect, useRef, useCallback } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import {
  Sparkles,
  Send,
  BookOpen,
  Clock,
  Copy,
  Check,
  RefreshCw,
  ThumbsUp,
  ThumbsDown,
  Download,
  PanelRightOpen,
  PanelRightClose,
  Trash2,
  GitBranch,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  Plus,
} from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';
import { useData } from '@/context/DataContext';
import { apiClient } from '@/services/apiClient';
import { SCHOLAR_NAME } from '@/lib/constants';

export interface CourseScopedAITutorProps {
  courseId: string;
  courseTitle: string;
  chapterId?: number;
  chapterTitle?: string;
  subject?: string;
  compact?: boolean;
  onSeekToSecond?: (sec: number) => void;
}

interface CitationItem {
  source: string;
  page_or_session: string;
  snippet: string;
  media_type?: string;
  timestamp_label?: string;
  start_sec?: number;
  url?: string;
}

interface TraceStep {
  node: string;
  status: string;
  detail: string;
}

interface TutorMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  citations?: CitationItem[];
  suggestedFollowups?: string[];
  mode?: string;
  agentTrace?: TraceStep[];
}

interface ThreadSummary {
  id: string;
  title: string;
  mode: string;
  message_count?: number;
  updated_at: string;
}

function TypingDots() {
  return (
    <span className="inline-flex items-center gap-1 py-1.5 px-0.5" aria-label="...">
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
  compact = false,
  onSeekToSecond,
}: CourseScopedAITutorProps) {
  const { currentLang, toLocale, dict } = useLanguage();
  const { siteConfig } = useData();
  const aiEnabled = Boolean(siteConfig?.ai_enabled);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [copiedMsgId, setCopiedMsgId] = useState<string | null>(null);
  const [feedbackMap, setFeedbackMap] = useState<Record<string, 'up' | 'down'>>({});
  const [showSidebar, setShowSidebar] = useState(!compact);
  const [threads, setThreads] = useState<ThreadSummary[]>([]);
  const [activeThreadId, setActiveThreadId] = useState<string | null>(null);
  const [expandedTraceMap, setExpandedTraceMap] = useState<Record<string, boolean>>({});
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const threadRef = useRef<HTMLDivElement>(null);

  const loadThreads = useCallback(async () => {
    if (!aiEnabled) {
      setThreads([]);
      return;
    }
    const token = typeof window !== 'undefined' ? localStorage.getItem('zanjirzan_token') : null;
    setIsAuthenticated(Boolean(token));
    if (!token) {
      setThreads([]);
      return;
    }
    try {
      const res = await apiClient.ai.threads.list(courseId);
      setThreads(res.threads || []);
    } catch (err) {
      console.warn('Failed to load AI threads:', err);
    }
  }, [courseId, aiEnabled]);

  useEffect(() => {
    loadThreads();
  }, [loadThreads]);

  const handleCopyMessage = (msgId: string, content: string) => {
    if (!content) return;
    navigator.clipboard?.writeText(content).catch((err) => console.warn('Clipboard copy failed:', err));
    setCopiedMsgId(msgId);
    setTimeout(() => setCopiedMsgId((prev) => (prev === msgId ? null : prev)), 2000);
  };

  const handleExportChat = () => {
    const lines = messages.map((m) =>
      `${m.role === 'user' ? 'User' : 'AI'}:\n${m.content}\n`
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
      ? `Welcome to the AI Scholarly Tutor for "${courseTitle}". Ask any question regarding the arguments, proofs, and terminology of this course.`
      : currentLang === 'ar'
      ? `مرحباً بك في المساعد العلمي الذكي الخاص بدورة «${courseTitle}». اطرح أي سؤال حول براهين ومصطلحات هذه الدورة.`
      : `به دستیار هوشمند دوره «${courseTitle}» خوش آمدید. هر پرسشی درباره براهین، اصطلاحات و مباحث این دوره دارید مطرح کنید.`;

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
    setActiveThreadId(null);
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

  const handleSelectThread = async (threadId: string) => {
    try {
      const detail = await apiClient.ai.threads.get(threadId);
      setActiveThreadId(detail.id);
      const loadedMsgs: TutorMessage[] = (detail.messages || []).map((m) => ({
        id: m.id,
        role: m.role,
        content: m.content,
        citations: m.citations,
        suggestedFollowups: m.suggested_followups,
        mode: m.mode,
        agentTrace: m.agent_trace,
      }));
      const fb: Record<string, 'up' | 'down'> = {};
      (detail.messages || []).forEach((m) => {
        if (m.feedback === 'up' || m.feedback === 'down') {
          fb[m.id] = m.feedback;
        }
      });
      setFeedbackMap(fb);
      setMessages(
        loadedMsgs.length > 0
          ? loadedMsgs
          : [
              {
                id: 'welcome',
                role: 'assistant',
                content: welcomeText,
                suggestedFollowups: defaultFollowups,
              },
            ]
      );
    } catch (err) {
      console.warn('Failed to load thread detail:', err);
    }
  };

  const handleDeleteThread = async (e: React.MouseEvent, threadId: string) => {
    e.stopPropagation();
    try {
      await apiClient.ai.threads.delete(threadId);
      setThreads((prev) => prev.filter((t) => t.id !== threadId));
      if (activeThreadId === threadId) {
        setActiveThreadId(null);
        setMessages([
          {
            id: 'welcome-reset',
            role: 'assistant',
            content: welcomeText,
            suggestedFollowups: defaultFollowups,
          },
        ]);
      }
    } catch (err) {
      console.warn('Failed to delete thread:', err);
    }
  };

  const handleNewChat = () => {
    setActiveThreadId(null);
    setMessages([
      {
        id: 'welcome-reset',
        role: 'assistant',
        content: welcomeText,
        suggestedFollowups: defaultFollowups,
      },
    ]);
  };

  const handleFeedback = async (msgId: string, val: 'up' | 'down') => {
    const nextVal = feedbackMap[msgId] === val ? null : val;
    setFeedbackMap((prev) => {
      const updated = { ...prev };
      if (nextVal) {
        updated[msgId] = nextVal;
      } else {
        delete updated[msgId];
      }
      return updated;
    });
    if (msgId.startsWith('msg-')) {
      try {
        await apiClient.ai.threads.feedback(msgId, nextVal);
      } catch (err) {
        console.warn('Failed to persist feedback:', err);
      }
    }
  };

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
          thread_id: activeThreadId || undefined,
          boost: false,
          browser: false,
        },
        (liveText) => {
          setMessages((prev) =>
            prev.map((m) => (m.id === botId ? { ...m, content: liveText } : m))
          );
        }
      );

      if (res.thread_id && res.thread_id !== activeThreadId) {
        setActiveThreadId(res.thread_id);
        loadThreads();
      } else if (isAuthenticated) {
        loadThreads();
      }

      const finalMsgId = res.message_id || botId;
      setMessages((prev) =>
        prev.map((m) =>
          m.id === botId
            ? {
                ...m,
                id: finalMsgId,
                content: res.reply,
                citations: res.citations,
                suggestedFollowups: res.suggested_followups,
                mode: res.mode,
                agentTrace: res.agent_trace,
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

  if (!aiEnabled) {
    return (
      <div className="bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] rounded-3xl p-8 text-center space-y-3">
        <div className="w-12 h-12 rounded-2xl bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] flex items-center justify-center mx-auto">
          <Sparkles className="w-5 h-5" />
        </div>
        <span className="inline-block px-3 py-1 rounded-full bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] text-[11px] font-bold">
          {dict.ai_coming_soon_badge}
        </span>
        <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100">
          {dict.ai_coming_soon_title}
        </h3>
        <p className="text-xs text-zinc-500 max-w-md mx-auto leading-relaxed">
          {dict.ai_coming_soon_desc}
        </p>
      </div>
    );
  }

  return (
    <div className="relative bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] rounded-3xl shadow-xs flex flex-col md:flex-row overflow-hidden text-start min-h-[520px] max-h-[680px]">
      {/* ChatGPT-style Thread History Sidebar */}
      <AnimatePresence initial={false}>
        {showSidebar && (
          <motion.aside
            initial={{ width: 0, opacity: 0 }}
            animate={{ width: 'auto', opacity: 1 }}
            exit={{ width: 0, opacity: 0 }}
            transition={{ duration: 0.2, ease: [0.16, 1, 0.3, 1] }}
            className={
              compact
                ? 'absolute inset-y-0 start-0 z-20 w-64 shadow-xl bg-[#FAF8F5] dark:bg-[#141210] border-e border-[#E6DFD5] dark:border-[#2A2622] flex flex-col overflow-hidden'
                : 'w-full md:w-64 shrink-0 bg-[#FAF8F5] dark:bg-[#141210] border-b md:border-b-0 md:border-e border-[#E6DFD5] dark:border-[#2A2622] flex flex-col max-h-56 md:max-h-none overflow-hidden'
            }
          >
            <div className="p-3 border-b border-[#E6DFD5]/70 dark:border-[#2A2622] flex items-center justify-between gap-2">
              <button
                type="button"
                onClick={handleNewChat}
                className="flex-1 px-3 py-2 rounded-xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] hover:border-[#B85D36] text-xs font-bold text-[#1F1A17] dark:text-[#FAF7F2] inline-flex items-center justify-center gap-1.5 transition cursor-pointer"
              >
                <Plus className="w-3.5 h-3.5 text-[#B85D36]" />
                <span>{dict.ai_tutor_reset}</span>
              </button>
            </div>

            <div className="flex-1 overflow-y-auto p-2.5 space-y-1">
              <div className="px-2 py-1 text-[11px] font-bold text-[#8C827A] dark:text-[#A89F96]">
                {dict.ai_tutor_history_title}
              </div>

              {!isAuthenticated && (
                <p className="px-2 py-1 text-[11px] text-[#B85D36] dark:text-[#E08A63]">
                  {dict.ai_tutor_login_for_history}
                </p>
              )}

              {threads.length === 0 ? (
                <p className="px-2 py-2 text-xs text-zinc-400 font-dana">
                  {dict.ai_tutor_no_history}
                </p>
              ) : (
                threads.map((thr) => (
                  <div
                    key={thr.id}
                    onClick={() => handleSelectThread(thr.id)}
                    className={`group flex items-center justify-between gap-2 px-2.5 py-2 rounded-xl text-xs cursor-pointer transition ${
                      activeThreadId === thr.id
                        ? 'bg-[#FBF0EB] dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] font-bold'
                        : 'text-[#4A423C] dark:text-zinc-300 hover:bg-black/5 dark:hover:bg-white/5'
                    }`}
                  >
                    <span className="truncate flex-1 font-dana">{thr.title}</span>
                    <button
                      type="button"
                      onClick={(e) => handleDeleteThread(e, thr.id)}
                      aria-label={dict.ai_tutor_delete_thread}
                      title={dict.ai_tutor_delete_thread}
                      className="opacity-60 group-hover:opacity-100 p-1 rounded-lg text-zinc-400 hover:text-red-600 transition shrink-0"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ))
              )}
            </div>
          </motion.aside>
        )}
      </AnimatePresence>

      {/* Main ChatGPT Canvas */}
      <div className="flex-1 flex flex-col min-w-0 bg-white dark:bg-[#181614]">
        {/* Minimal Top Header */}
        <div className="flex items-center justify-between gap-3 px-4 py-3 border-b border-[#E6DFD5]/70 dark:border-[#2A2622]">
          <div className="flex items-center gap-2.5 min-w-0">
            <button
              type="button"
              onClick={() => setShowSidebar((prev) => !prev)}
              aria-label={dict.ai_tutor_history_title}
              title={dict.ai_tutor_history_title}
              className="p-2 rounded-xl hover:bg-[#FAF8F5] dark:hover:bg-[#141210] text-[#6E655F] dark:text-[#A89F96] transition cursor-pointer shrink-0"
            >
              {showSidebar ? (
                <PanelRightClose className="w-4 h-4" />
              ) : (
                <PanelRightOpen className="w-4 h-4" />
              )}
            </button>

            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h3 className="text-xs sm:text-sm font-bold text-[#1F1A17] dark:text-[#F7F4EF] truncate">
                  {dict.ai_tutor_title}
                </h3>
              </div>
              <p className="text-[11px] text-[#8C827A] truncate">
                {courseTitle} • {dict.scholar_name || SCHOLAR_NAME}
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={handleExportChat}
            title={dict.ui_copy_text}
            aria-label={dict.ui_copy_text}
            className="p-2 rounded-xl hover:bg-[#FAF8F5] dark:hover:bg-[#141210] text-[#6E655F] dark:text-[#A89F96] hover:text-[#B85D36] transition cursor-pointer shrink-0"
          >
            <Download className="w-4 h-4" />
          </button>
        </div>

        {/* Centered Editorial Message Stream */}
        <div
          ref={threadRef}
          className="flex-1 overflow-y-auto px-4 sm:px-6 py-5"
        >
          <div className="max-w-3xl mx-auto space-y-6">
            <AnimatePresence initial={false}>
              {messages.map((msg, msgIdx) => {
                const isUser = msg.role === 'user';
                const isTraceExpanded = Boolean(expandedTraceMap[msg.id]);

                if (isUser) {
                  return (
                    <motion.div
                      key={msg.id}
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      className="flex justify-end"
                    >
                      <div className="max-w-[85%] sm:max-w-[75%] rounded-3xl px-4 py-2.5 bg-[#EFECE5] dark:bg-[#24201C] text-[#1F1A17] dark:text-[#FAF7F2] text-xs sm:text-sm leading-relaxed font-dana">
                        <p className="whitespace-pre-line">{msg.content}</p>
                      </div>
                    </motion.div>
                  );
                }

                return (
                  <motion.div
                    key={msg.id}
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="space-y-3"
                  >
                    <div className="flex items-start gap-3">
                      <div className="w-7 h-7 rounded-full bg-[#B85D36] text-[#F7F4EF] flex items-center justify-center shrink-0 mt-0.5 shadow-2xs">
                        <Sparkles className="w-3.5 h-3.5 text-[#E8B874]" />
                      </div>

                      <div className="flex-1 min-w-0 space-y-2.5 text-xs sm:text-sm text-[#1F1A17] dark:text-zinc-200">
                        {msg.content ? (
                          <div className="space-y-2">
                            <p className="whitespace-pre-line font-dana leading-[1.85]">
                              {msg.content}
                            </p>

                            {/* Collapsible Reasoning Trace */}
                            {msg.agentTrace && msg.agentTrace.length > 0 && (
                              <div>
                                <button
                                  type="button"
                                  onClick={() =>
                                    setExpandedTraceMap((prev) => ({
                                      ...prev,
                                      [msg.id]: !prev[msg.id],
                                    }))
                                  }
                                  className="inline-flex items-center gap-1.5 text-[11px] font-bold text-[#B85D36] dark:text-[#E08A63] rounded-lg border border-transparent px-2 py-1 transition-colors duration-200 hover:border-[#B85D36]/40 hover:bg-[#FBF0EB] dark:hover:border-[#E08A63]/40 dark:hover:bg-[#E08A63]/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/35 cursor-pointer"
                                >
                                  <GitBranch className="w-3 h-3" />
                                  <span>{dict.ai_tutor_trace_title}</span>
                                  {isTraceExpanded ? (
                                    <ChevronUp className="w-3 h-3" />
                                  ) : (
                                    <ChevronDown className="w-3 h-3" />
                                  )}
                                </button>
                                <AnimatePresence>
                                  {isTraceExpanded && (
                                    <motion.div
                                      initial={{ height: 0, opacity: 0 }}
                                      animate={{ height: 'auto', opacity: 1 }}
                                      exit={{ height: 0, opacity: 0 }}
                                      className="overflow-hidden mt-2 space-y-1 p-2.5 rounded-xl bg-[#FAF8F5] dark:bg-[#141210] border border-[#E6DFD5] dark:border-[#2A2622]"
                                    >
                                      {msg.agentTrace.map((tStep, tIdx) => {
                                        const friendlyLabels: Record<string, string> = {
                                          course_scope_guard: 'بررسی محدوده دوره',
                                          philosophical_query_rewriter: 'تحلیل پرسش',
                                          scoped_multimedia_retriever: 'جست‌وجو در منابع درس',
                                          web_browser_search: 'جست‌وجوی منابع تکمیلی',
                                          grounding_hallucination_grader: 'اعتبارسنجی ارجاعات',
                                          sadrian_response_synthesizer: 'تدوین پاسخ علمی',
                                        };
                                        const label = friendlyLabels[tStep.node] || 'مرحله بررسی';
                                        const cleanDetail = (tStep.detail || '')
                                          .replace(/\s*\(Vector DB\)/gi, '')
                                          .replace(/\s*LLM\s*\([^)]*\)/gi, 'دستیار هوشمند');
                                        return (
                                          <div key={tIdx} className="text-[11px] text-zinc-600 dark:text-zinc-400 flex items-center gap-2">
                                            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 shrink-0" />
                                            <span className="font-bold text-[#1F1A17] dark:text-zinc-200">{label}:</span>
                                            <span>{cleanDetail}</span>
                                          </div>
                                        );
                                      })}
                                    </motion.div>
                                  )}
                                </AnimatePresence>
                              </div>
                            )}

                            {/* Citations */}
                            {msg.citations && msg.citations.length > 0 && (
                              <div className="pt-2 space-y-1.5">
                                <span className="text-[11px] font-bold text-[#B85D36] dark:text-[#E08A63] inline-flex items-center gap-1">
                                  <BookOpen className="w-3.5 h-3.5" />
                                  <span>{dict.ai_tutor_citations_title}</span>
                                </span>
                                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                                  {msg.citations.map((cite, idx) => (
                                    <div
                                      key={idx}
                                      className="p-2.5 rounded-xl bg-[#FAF8F5] dark:bg-[#141210] border border-[#E6DFD5] dark:border-[#2A2622] text-xs space-y-1"
                                    >
                                      <div className="flex items-center justify-between gap-2">
                                        <span className="font-bold text-[#1F1A17] dark:text-zinc-100 truncate">
                                          {cite.source}
                                        </span>
                                        {cite.url ? (
                                          <a
                                            href={cite.url}
                                            target="_blank"
                                            rel="noopener noreferrer"
                                            className="text-[#B85D36] dark:text-[#E08A63] inline-flex items-center gap-1 text-[11px] shrink-0"
                                          >
                                            <ExternalLink className="w-3 h-3" />
                                          </a>
                                        ) : cite.timestamp_label ? (
                                          <button
                                            type="button"
                                            onClick={() => {
                                              if (onSeekToSecond && typeof cite.start_sec === 'number') {
                                                onSeekToSecond(cite.start_sec);
                                              }
                                            }}
                                            className="px-2 py-0.5 rounded-md bg-[#B85D36]/10 text-[#B85D36] dark:text-[#E08A63] font-num text-[11px] inline-flex items-center gap-1 cursor-pointer hover:bg-[#B85D36] hover:text-white transition shrink-0"
                                          >
                                            <Clock className="w-3 h-3" />
                                            <span>{toLocale(cite.timestamp_label)}</span>
                                          </button>
                                        ) : null}
                                      </div>
                                      <p className="text-[11px] text-zinc-500 line-clamp-2 font-dana">
                                        «{cite.snippet}»
                                      </p>
                                    </div>
                                  ))}
                                </div>
                              </div>
                            )}

                            {/* Action Row */}
                            <div className="flex items-center gap-1 pt-1">
                              <button
                                type="button"
                                onClick={() => handleFeedback(msg.id, 'up')}
                                aria-label="پاسخ مفید بود"
                                className={`p-1.5 rounded-lg transition-colors cursor-pointer ${
                                  feedbackMap[msg.id] === 'up'
                                    ? 'text-emerald-600 bg-emerald-50 dark:bg-emerald-950/30'
                                    : 'text-[#8C827A] hover:text-[#B85D36] hover:bg-[#FBF0EB]'
                                }`}
                              >
                                <ThumbsUp className="w-3.5 h-3.5" />
                              </button>
                              <button
                                type="button"
                                onClick={() => handleFeedback(msg.id, 'down')}
                                aria-label="پاسخ نیاز به بهبود دارد"
                                className={`p-1.5 rounded-lg transition-colors cursor-pointer ${
                                  feedbackMap[msg.id] === 'down'
                                    ? 'text-red-600 bg-red-50 dark:bg-red-950/30'
                                    : 'text-[#8C827A] hover:text-[#B85D36] hover:bg-[#FBF0EB]'
                                }`}
                              >
                                <ThumbsDown className="w-3.5 h-3.5" />
                              </button>
                              {msgIdx === messages.length - 1 && msgIdx > 0 && (
                                <button
                                  type="button"
                                  onClick={() => handleRegenerate(msgIdx)}
                                  disabled={isLoading}
                                  className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] text-[#8C827A] hover:text-[#B85D36] hover:bg-[#FBF0EB] transition-colors cursor-pointer disabled:opacity-50"
                                >
                                  <RefreshCw className="w-3 h-3" />
                                  <span>بازتولید</span>
                                </button>
                              )}
                              <button
                                type="button"
                                onClick={() => handleCopyMessage(msg.id, msg.content)}
                                className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] text-[#8C827A] hover:text-[#B85D36] hover:bg-[#FBF0EB] transition-colors cursor-pointer"
                              >
                                {copiedMsgId === msg.id ? (
                                  <>
                                    <Check className="w-3 h-3 text-emerald-600" />
                                    <span className="text-emerald-600">کپی شد</span>
                                  </>
                                ) : (
                                  <>
                                    <Copy className="w-3 h-3" />
                                    <span>کپی</span>
                                  </>
                                )}
                              </button>
                            </div>
                          </div>
                        ) : isLoading ? (
                          <TypingDots />
                        ) : null}
                      </div>
                    </div>

                    {/* Quick-Prompt Chips */}
                    {msg.suggestedFollowups && msg.suggestedFollowups.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 ps-10">
                        {msg.suggestedFollowups.map((fup, i) => (
                          <button
                            key={i}
                            type="button"
                            onClick={() => handleSend(fup)}
                            disabled={isLoading}
                            className="px-3 py-1.5 rounded-2xl bg-[#FAF8F5] dark:bg-[#141210] hover:border-[#B85D36] hover:text-[#B85D36] border border-[#E6DFD5] dark:border-[#2A2622] text-[11px] text-zinc-700 dark:text-zinc-300 transition cursor-pointer font-dana disabled:opacity-50"
                          >
                            {fup}
                          </button>
                        ))}
                      </div>
                    )}
                  </motion.div>
                );
              })}
            </AnimatePresence>
          </div>
        </div>

        {/* Clean ChatGPT-style Bottom Pill Composer */}
        <div className="p-3 sm:p-4 border-t border-[#E6DFD5]/60 dark:border-[#2A2622]">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSend();
            }}
            className="max-w-3xl mx-auto flex items-center gap-2 px-3 py-1.5 rounded-3xl bg-[#FAF8F5] dark:bg-[#141210] border border-[#E6DFD5] dark:border-[#2A2622] focus-within:border-[#B85D36] dark:focus-within:border-[#E08A63] transition-colors"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={dict.ai_tutor_input_placeholder}
              className="flex-1 px-2 py-2 bg-transparent text-xs sm:text-sm outline-none font-dana"
            />
            <motion.button
              type="submit"
              whileTap={{ scale: 0.92 }}
              disabled={!input.trim() || isLoading}
              aria-label={dict.ai_tutor_submit_btn || 'Send'}
              title={dict.ai_tutor_submit_btn || 'Send'}
              className="w-9 h-9 rounded-full bg-[#B85D36] hover:bg-[#9E4B28] disabled:opacity-40 text-[#F7F4EF] flex items-center justify-center transition-colors cursor-pointer shrink-0 shadow-2xs"
            >
              <Send className="w-4 h-4" />
            </motion.button>
          </form>
        </div>
      </div>
    </div>
  );
}
