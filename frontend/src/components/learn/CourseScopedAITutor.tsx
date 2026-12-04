'use client';

import React, { useState, useEffect, useRef, useCallback } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import {
  Sparkles,
  Send,
  BookOpen,
  Clock,
  RotateCcw,
  User,
  Bot,
  Copy,
  Check,
  RefreshCw,
  ThumbsUp,
  ThumbsDown,
  Download,
  History,
  Trash2,
  Zap,
  Globe,
  GitBranch,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  Plus,
} from 'lucide-react';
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
    <span className="inline-flex items-center gap-1 py-1 px-0.5" aria-label="...">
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
  const { currentLang, toLocale, dict } = useLanguage();
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [copiedMsgId, setCopiedMsgId] = useState<string | null>(null);
  const [feedbackMap, setFeedbackMap] = useState<Record<string, 'up' | 'down'>>({});
  const [boostEnabled, setBoostEnabled] = useState(false);
  const [browserEnabled, setBrowserEnabled] = useState(false);
  const [showSlashMenu, setShowSlashMenu] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [threads, setThreads] = useState<ThreadSummary[]>([]);
  const [activeThreadId, setActiveThreadId] = useState<string | null>(null);
  const [expandedTraceMap, setExpandedTraceMap] = useState<Record<string, boolean>>({});
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const threadRef = useRef<HTMLDivElement>(null);

  const loadThreads = useCallback(async () => {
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
  }, [courseId]);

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
      setShowHistory(false);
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
    setShowHistory(false);
  };

  const handleInputChange = (val: string) => {
    setInput(val);
    const trimmed = val.trimStart();
    setShowSlashMenu(trimmed === '/' || trimmed === '/b' || trimmed === '/bo' || trimmed === '/br');
  };

  const applySlashCommand = (cmd: '/boost' | '/browser') => {
    if (cmd === '/boost') setBoostEnabled(true);
    if (cmd === '/browser') setBrowserEnabled(true);
    setInput((prev) => prev.replace(/\/[a-zA-Z]*$/, '').trimStart());
    setShowSlashMenu(false);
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
    setShowSlashMenu(false);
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
          boost: boostEnabled,
          browser: browserEnabled,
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

  return (
    <div className="bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] rounded-3xl shadow-xs flex flex-col overflow-hidden text-start relative">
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
                LangGraph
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
            onClick={() => setShowHistory((prev) => !prev)}
            title={dict.ai_tutor_history_title}
            aria-label={dict.ai_tutor_history_title}
            className={`px-2.5 py-1.5 rounded-xl border text-xs inline-flex items-center gap-1.5 leading-none cursor-pointer transition ${
              showHistory
                ? 'bg-[#B85D36] text-[#F7F4EF] border-[#B85D36]'
                : 'bg-white dark:bg-[#181614] border-[#E6DFD5] dark:border-[#2A2622] text-zinc-600 dark:text-zinc-300 hover:border-[#B85D36] hover:text-[#B85D36] dark:hover:text-[#E08A63]'
            }`}
          >
            <History className="w-3.5 h-3.5 shrink-0" />
            <span className="hidden sm:inline">{dict.ai_tutor_history_title}</span>
          </motion.button>

          <motion.button
            type="button"
            whileTap={{ scale: 0.95 }}
            onClick={handleExportChat}
            title={dict.ui_copy_text}
            aria-label={dict.ui_copy_text}
            className="px-2.5 py-1.5 rounded-xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] text-xs text-zinc-600 dark:text-zinc-300 hover:border-[#B85D36] hover:text-[#B85D36] dark:hover:text-[#E08A63] inline-flex items-center gap-1.5 leading-none cursor-pointer transition"
          >
            <Download className="w-3.5 h-3.5 shrink-0" />
          </motion.button>

          <motion.button
            type="button"
            whileTap={{ scale: 0.95 }}
            onClick={handleNewChat}
            className="px-3 py-1.5 rounded-xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] text-xs text-zinc-600 dark:text-zinc-300 hover:border-[#B85D36] hover:text-[#B85D36] dark:hover:text-[#E08A63] inline-flex items-center gap-1.5 leading-none cursor-pointer transition"
          >
            <Plus className="w-3.5 h-3.5 shrink-0" />
            <span>{dict.ai_tutor_reset}</span>
          </motion.button>
        </div>
      </div>

      {/* Collapsible History Drawer */}
      <AnimatePresence>
        {showHistory && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="overflow-hidden bg-[#FAF8F5] dark:bg-[#141210] border-b border-[#E6DFD5] dark:border-[#2A2622]"
          >
            <div className="p-3 sm:p-4 max-h-56 overflow-y-auto space-y-2">
              <div className="flex items-center justify-between text-xs font-bold text-[#1F1A17] dark:text-[#F7F4EF] pb-1">
                <span>{dict.ai_tutor_history_title}</span>
                {!isAuthenticated && (
                  <span className="text-[11px] font-normal text-[#B85D36] dark:text-[#E08A63]">
                    {dict.ai_tutor_login_for_history}
                  </span>
                )}
              </div>
              {threads.length === 0 ? (
                <p className="text-xs text-zinc-500 py-2 font-dana">
                  {dict.ai_tutor_no_history}
                </p>
              ) : (
                <div className="space-y-1.5">
                  {threads.map((thr) => (
                    <div
                      key={thr.id}
                      onClick={() => handleSelectThread(thr.id)}
                      className={`flex items-center justify-between gap-2 px-3 py-2 rounded-xl border text-xs cursor-pointer transition ${
                        activeThreadId === thr.id
                          ? 'bg-[#B85D36]/10 border-[#B85D36]/40 text-[#B85D36] dark:text-[#E08A63] font-bold'
                          : 'bg-white dark:bg-[#181614] border-[#E6DFD5] dark:border-[#2A2622] text-zinc-700 dark:text-zinc-300 hover:border-[#B85D36]/50'
                      }`}
                    >
                      <span className="truncate flex-1 font-dana">{thr.title}</span>
                      <div className="flex items-center gap-2 shrink-0">
                        {typeof thr.message_count === 'number' && (
                          <span className="text-[10px] text-zinc-400 font-num">
                            {toLocale(String(thr.message_count))}
                          </span>
                        )}
                        <button
                          type="button"
                          onClick={(e) => handleDeleteThread(e, thr.id)}
                          aria-label={dict.ai_tutor_delete_thread}
                          title={dict.ai_tutor_delete_thread}
                          className="p-1 rounded-lg text-zinc-400 hover:text-red-600 hover:bg-red-50 dark:hover:bg-red-950/30 transition"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Scrollable Chat Thread */}
      <div
        ref={threadRef}
        className="flex-1 p-4 sm:p-5 space-y-4 max-h-[460px] min-h-[300px] overflow-y-auto bg-[#FBF9F6]/60 dark:bg-[#12100E]/40"
      >
        <AnimatePresence initial={false}>
          {messages.map((msg, msgIdx) => {
            const isUser = msg.role === 'user';
            const isTraceExpanded = Boolean(expandedTraceMap[msg.id]);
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
                        {/* Mode & LangGraph Trace Toggle */}
                        {!isUser && msg.agentTrace && msg.agentTrace.length > 0 && (
                          <div className="pb-1">
                            <button
                              type="button"
                              onClick={() =>
                                setExpandedTraceMap((prev) => ({
                                  ...prev,
                                  [msg.id]: !prev[msg.id],
                                }))
                              }
                              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-[#FAF8F5] dark:bg-[#141210] border border-[#E6DFD5] dark:border-[#2A2622] text-[10px] text-[#8A532B] dark:text-[#D49A4E] hover:border-[#B85D36] transition cursor-pointer"
                            >
                              <GitBranch className="w-3 h-3" />
                              <span>{dict.ai_tutor_trace_title}</span>
                              {msg.mode && msg.mode !== 'standard' && (
                                <span className="px-1.5 py-0.2 rounded bg-[#B85D36]/15 text-[#B85D36] dark:text-[#E08A63] font-bold">
                                  {msg.mode}
                                </span>
                              )}
                              {isTraceExpanded ? (
                                <ChevronUp className="w-3 h-3" />
                              ) : (
                                <ChevronDown className="w-3 h-3" />
                              )}
                            </button>
                            {isTraceExpanded && (
                              <div className="mt-2 p-2.5 rounded-xl bg-[#FAF8F5] dark:bg-[#141210] border border-[#E6DFD5] dark:border-[#2A2622] space-y-1 text-[11px]">
                                {msg.agentTrace.map((step, sIdx) => (
                                  <div key={sIdx} className="flex items-start gap-2 text-zinc-600 dark:text-zinc-400">
                                    <span className="font-mono text-[10px] text-[#B85D36] dark:text-[#E08A63] shrink-0">
                                      {step.node}:
                                    </span>
                                    <span className="font-dana">{step.detail}</span>
                                  </div>
                                ))}
                              </div>
                            )}
                          </div>
                        )}

                        <p className="whitespace-pre-line text-start font-dana leading-[1.75]">
                          {msg.content}
                        </p>

                        {!isUser && (
                          <div className="flex items-center justify-end gap-1 pt-1">
                            <button
                              type="button"
                              onClick={() => handleFeedback(msg.id, 'up')}
                              aria-label="Thumbs Up"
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
                              onClick={() => handleFeedback(msg.id, 'down')}
                              aria-label="Thumbs Down"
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
                                className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] leading-none text-[#8C827A] hover:text-[#B85D36] hover:bg-[#FBF0EB] dark:hover:bg-[#E08A63]/15 transition-colors cursor-pointer disabled:opacity-50"
                              >
                                <RefreshCw className="w-3 h-3 shrink-0" />
                              </button>
                            )}
                            <button
                              type="button"
                              onClick={() => handleCopyMessage(msg.id, msg.content)}
                              className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] leading-none text-[#8C827A] hover:text-[#B85D36] hover:bg-[#FBF0EB] dark:hover:bg-[#E08A63]/15 transition-colors cursor-pointer"
                            >
                              {copiedMsgId === msg.id ? (
                                <Check className="w-3 h-3 text-emerald-600 shrink-0" />
                              ) : (
                                <Copy className="w-3 h-3 shrink-0" />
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
                              {cite.url ? (
                                <a
                                  href={cite.url}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="px-2 py-0.5 rounded-md bg-[#B85D36]/10 text-[#B85D36] dark:text-[#E08A63] text-[11px] inline-flex items-center gap-1 hover:bg-[#B85D36] hover:text-white transition"
                                >
                                  <ExternalLink className="w-3 h-3" />
                                  <span>{dict.ai_tutor_media_web}</span>
                                </a>
                              ) : cite.timestamp_label ? (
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
                              ) : null}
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

      {/* Capability Toolbar + Docked Input Composer */}
      <div className="bg-[#FAF8F5] dark:bg-[#141210] border-t border-[#E6DFD5] dark:border-[#2A2622] p-3 sm:p-4 space-y-2.5 relative">
        {/* Slash Command Autocomplete Menu */}
        <AnimatePresence>
          {showSlashMenu && (
            <motion.div
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: 6 }}
              className="absolute bottom-full mb-2 start-4 end-4 bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] rounded-2xl shadow-md p-2 space-y-1 z-20"
            >
              <button
                type="button"
                onClick={() => applySlashCommand('/boost')}
                className="w-full flex items-center justify-between px-3 py-2 rounded-xl hover:bg-[#FAF8F5] dark:hover:bg-[#141210] text-xs text-start transition cursor-pointer"
              >
                <span className="flex items-center gap-2 font-bold text-[#B85D36] dark:text-[#E08A63]">
                  <Zap className="w-3.5 h-3.5" />
                  <span>/boost</span>
                </span>
                <span className="text-zinc-500 font-dana">{dict.ai_tutor_boost_label}</span>
              </button>
              <button
                type="button"
                onClick={() => applySlashCommand('/browser')}
                className="w-full flex items-center justify-between px-3 py-2 rounded-xl hover:bg-[#FAF8F5] dark:hover:bg-[#141210] text-xs text-start transition cursor-pointer"
              >
                <span className="flex items-center gap-2 font-bold text-[#B85D36] dark:text-[#E08A63]">
                  <Globe className="w-3.5 h-3.5" />
                  <span>/browser</span>
                </span>
                <span className="text-zinc-500 font-dana">{dict.ai_tutor_browser_label}</span>
              </button>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Capability Pills (/boost, /browser) */}
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setBoostEnabled((prev) => !prev)}
              className={`px-2.5 py-1 rounded-xl border text-[11px] inline-flex items-center gap-1.5 transition cursor-pointer ${
                boostEnabled
                  ? 'bg-[#B85D36] text-[#F7F4EF] border-[#B85D36]'
                  : 'bg-white dark:bg-[#181614] border-[#E6DFD5] dark:border-[#2A2622] text-zinc-600 dark:text-zinc-300 hover:border-[#B85D36]'
              }`}
            >
              <Zap className="w-3 h-3" />
              <span>{dict.ai_tutor_boost_label}</span>
            </button>
            <button
              type="button"
              onClick={() => setBrowserEnabled((prev) => !prev)}
              className={`px-2.5 py-1 rounded-xl border text-[11px] inline-flex items-center gap-1.5 transition cursor-pointer ${
                browserEnabled
                  ? 'bg-[#B85D36] text-[#F7F4EF] border-[#B85D36]'
                  : 'bg-white dark:bg-[#181614] border-[#E6DFD5] dark:border-[#2A2622] text-zinc-600 dark:text-zinc-300 hover:border-[#B85D36]'
              }`}
            >
              <Globe className="w-3 h-3" />
              <span>{dict.ai_tutor_browser_label}</span>
            </button>
          </div>
          <span className="text-[10px] text-zinc-400 hidden sm:inline font-dana">
            {dict.ai_tutor_slash_hint}
          </span>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSend();
          }}
          className="flex items-center gap-2"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => handleInputChange(e.target.value)}
            placeholder={dict.ai_tutor_input_placeholder}
            className="flex-1 px-4 py-2.5 rounded-xl bg-white dark:bg-[#181614] border border-[#E6DFD5] dark:border-[#2A2622] text-xs sm:text-sm outline-none focus:border-[#B85D36] dark:focus:border-[#E08A63] font-dana transition-colors"
          />
          <motion.button
            type="submit"
            whileTap={{ scale: 0.92 }}
            whileHover={{ scale: 1.04 }}
            disabled={!input.trim() || isLoading}
            aria-label={dict.ai_tutor_submit_btn || 'Send'}
            title={dict.ai_tutor_submit_btn || 'Send'}
            className="w-9 h-9 rounded-full bg-[#B85D36] hover:bg-[#9E4B28] disabled:opacity-45 text-[#F7F4EF] flex items-center justify-center transition-colors cursor-pointer shrink-0 shadow-xs"
          >
            <Send className="w-4 h-4" />
          </motion.button>
        </form>
      </div>
    </div>
  );
}
