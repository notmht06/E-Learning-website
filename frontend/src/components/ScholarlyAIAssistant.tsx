'use client';

import React, { useState, useRef, useEffect, useMemo } from 'react';
import {
  Sparkles,
  MessageSquare,
  X,
  Send,
  Mic,
  MicOff,
  Paperclip,
  Volume2,
  Copy,
  Check,
  FileText,
  RotateCcw,
  BookOpen,
  HelpCircle,
  ExternalLink,
  Video,
  Headphones,
  Clock,
  History,
  Zap,
  Globe,
  Trash2,
  GitBranch,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { motion, AnimatePresence } from 'motion/react';
import { useLanguage } from '@/context/LanguageContext';
import { useData } from '@/context/DataContext';
import { apiClient } from '@/services/apiClient';

interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  citations?: Array<{
    source: string;
    page_or_session: string;
    snippet: string;
    media_type?: string;
    timestamp_label?: string;
    start_sec?: number;
    end_sec?: number;
    url?: string;
  }>;
  suggestedFollowups?: string[];
  mode?: string;
  agentTrace?: Array<{ node: string; status: string; detail: string }>;
  timestamp: string;
}

const getInitialWelcome = (lang: string, siteConfig?: any, dict?: Record<string, string>): Message => ({
  id: 'welcome',
  role: 'assistant',
  content:
    (lang === 'fa' && siteConfig?.ai_welcome_message)
      ? siteConfig.ai_welcome_message
      : (dict ? dict.ai_welcome_default_greeting : ''),
  timestamp: dict ? dict.ui_just_now : '',
  suggestedFollowups:
    (lang === 'fa' && Array.isArray(siteConfig?.suggested_questions) && siteConfig.suggested_questions.length > 0)
      ? siteConfig.suggested_questions
      : lang === 'en'
      ? [
          'What are the proofs for the Principality of Existence in Asfar?',
          'What is the structure of lights in Suhrawardi’s Illuminationism?',
          'What is the recommended study roadmap for Islamic philosophy?',
        ]
      : lang === 'ar'
      ? [
          'ما هي براهين أصالة الوجود في الأسفار الأربعة؟',
          'كيف ينتظم عالم الأنوار في حكمة الإشراق للسهروردي؟',
          'ما هو السير الدراسي المقترح للبدء في الفلسفة الإسلامية؟',
        ]
      : [
          'براهین اصالت وجود در اسفار اربعه چیست؟',
          'نظام انوار در حکمت اشراق سهروردی چگونه است؟',
          'سیر مطالعاتی پیشنهادی برای شروع فلسفه اسلامی چیست؟',
        ],
});

export function ScholarlyAIAssistant() {
  const { currentLang, dict, toLocale } = useLanguage();
  const { siteConfig } = useData();
  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState<Message[]>([getInitialWelcome(currentLang, siteConfig, dict)]);
  const [inputText, setInputText] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [activeSubject, setActiveSubject] = useState<string>('همه');
  const [uploadedFile, setUploadedFile] = useState<{ name: string; content: string } | null>(null);
  const [boostEnabled, setBoostEnabled] = useState(false);
  const [browserEnabled, setBrowserEnabled] = useState(false);
  const [showSlashMenu, setShowSlashMenu] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [threads, setThreads] = useState<Array<{ id: string; title: string; message_count?: number }>>([]);
  const [activeThreadId, setActiveThreadId] = useState<string | null>(null);
  const [expandedTraceMap, setExpandedTraceMap] = useState<Record<string, boolean>>({});
  const [isAuthenticated, setIsAuthenticated] = useState(false);

  const loadThreads = async () => {
    const token = typeof window !== 'undefined' ? localStorage.getItem('zanjirzan_token') : null;
    setIsAuthenticated(Boolean(token));
    if (!token) {
      setThreads([]);
      return;
    }
    try {
      const res = await apiClient.ai.threads.list();
      setThreads(res.threads || []);
    } catch (err) {
      console.warn('ScholarlyAIAssistant loadThreads failed:', err);
    }
  };

  useEffect(() => {
    if (isOpen) {
      loadThreads();
    }
  }, [isOpen]);

  useEffect(() => {
    setMessages((prev) => {
      if (prev.length === 1 && (prev[0].id === 'welcome' || prev[0].id === 'welcome-reset')) {
        return [getInitialWelcome(currentLang, siteConfig, dict)];
      }
      return prev;
    });
  }, [currentLang, siteConfig, dict]);

  const subjectOptions = useMemo(() => {
    if (currentLang === 'en') {
      return [
        { label: 'All', value: 'همه' },
        { label: 'Transcendent Wisdom', value: 'حکمت متعالیه' },
        { label: 'Illuminationist Philosophy', value: 'فلسفه اشراق' },
        { label: 'Logic', value: 'مبادی منطق' },
        { label: 'Jurisprudence Theory', value: 'اصول فقه' },
      ];
    }
    if (currentLang === 'ar') {
      return [
        { label: 'الكل', value: 'همه' },
        { label: 'الحكمة المتعالية', value: 'حکمت متعالیه' },
        { label: 'حكمة الإشراق', value: 'فلسفه اشراق' },
        { label: 'مبادئ المنطق', value: 'مبادی منطق' },
        { label: 'أصول الفقه', value: 'اصول فقه' },
      ];
    }
    return [
      { label: 'همه', value: 'همه' },
      { label: 'حکمت متعالیه', value: 'حکمت متعالیه' },
      { label: 'فلسفه اشراق', value: 'فلسفه اشراق' },
      { label: 'مبادی منطق', value: 'مبادی منطق' },
      { label: 'اصول فقه', value: 'اصول فقه' },
    ];
  }, [currentLang]);
  const [isRecording, setIsRecording] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const recognitionRef = useRef<any>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  const cleanupRecognition = () => {
    if (recognitionRef.current) {
      try {
        recognitionRef.current.onstart = null;
        recognitionRef.current.onresult = null;
        recognitionRef.current.onerror = null;
        recognitionRef.current.onend = null;
        recognitionRef.current.stop();
      } catch (recErr) {
        console.debug('Recognition stop ignored:', recErr);
      }
      recognitionRef.current = null;
    }
    setIsRecording(false);
  };

  const cancelSpeechSynthesis = () => {
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      try {
        window.speechSynthesis.cancel();
      } catch (speechErr) {
        console.debug('Speech synthesis cancel ignored:', speechErr);
      }
    }
  };

  useEffect(() => {
    return () => {
      cleanupRecognition();
      cancelSpeechSynthesis();
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
        abortControllerRef.current = null;
      }
    };
  }, []);

  useEffect(() => {
    if (!isOpen) {
      cleanupRecognition();
      cancelSpeechSynthesis();
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
        abortControllerRef.current = null;
      }
      setIsLoading(false);
    }
  }, [isOpen]);

  useEffect(() => {
    if (isOpen) {
      messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, isOpen]);

  // Web Speech API Voice Recognition setup
  const toggleRecording = () => {
    if (isRecording) {
      cleanupRecognition();
      return;
    }

    if (typeof window !== 'undefined') {
      const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
      if (!SpeechRecognition) {
        alert(
          currentLang === 'en'
            ? 'Speech recognition is not supported in this browser. Please use keyboard input.'
            : 'قابلیت تبدیل صوت به متن در این مرورگر پشتیبانی نمی‌شود. لطفاً از ورودی متنی استفاده فرمایید.'
        );
        return;
      }

      try {
        const recognition = new SpeechRecognition();
        recognition.lang = 'fa-IR';
        recognition.interimResults = true;
        recognition.continuous = false;

        recognition.onstart = () => {
          setIsRecording(true);
        };

        recognition.onresult = (event: any) => {
          const transcript = Array.from(event.results)
            .map((res: any) => res[0].transcript)
            .join('');
          setInputText(transcript);
        };

        recognition.onerror = (event: any) => {
          console.warn('Speech recognition error:', event.error);
          cleanupRecognition();
        };

        recognition.onend = () => {
          cleanupRecognition();
        };

        recognitionRef.current = recognition;
        recognition.start();
      } catch (err) {
        console.error('Speech recognition start failed:', err);
        cleanupRecognition();
      }
    }
  };

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = (event) => {
      const text = event.target?.result as string;
      setUploadedFile({
        name: file.name,
        content: text.slice(0, 10000),
      });
    };
    reader.readAsText(file);
  };

  const handleSpeak = (text: string) => {
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      if (window.speechSynthesis.speaking) {
        window.speechSynthesis.cancel();
        return;
      }
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = dict.ui_en_us;
      utterance.rate = 0.95;
      window.speechSynthesis.speak(utterance);
    }
  };

  const handleCopy = (id: string, text: string) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  const handleSendMessage = async (textToSend?: string) => {
    const query = (textToSend || inputText).trim();
    if (!query || isLoading) return;

    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    const controller = new AbortController();
    abortControllerRef.current = controller;

    const userMsg: Message = {
      id: `user-${Date.now()}`,
      role: 'user',
      content: query,
      timestamp: dict.ui_just_now,
    };

    const assistantMsgId = `assistant-${Date.now() + 1}`;
    const placeholderAssistantMsg: Message = {
      id: assistantMsgId,
      role: 'assistant',
      content: '',
      timestamp: dict.ui_just_now,
    };

    setMessages((prev) => [...prev, userMsg, placeholderAssistantMsg]);
    setInputText('');
    setIsLoading(true);

    try {
      const historyPayload = messages
        .filter((m) => m.id !== 'welcome' && m.id !== 'welcome-reset' && m.content.trim().length > 0)
        .slice(-6)
        .map((m) => ({ role: m.role, content: m.content }));

      const res = await apiClient.ai.streamChat(
        {
          message: query,
          history: historyPayload,
          subject_filter: activeSubject !== 'همه' ? activeSubject : undefined,
          thread_id: activeThreadId || undefined,
          boost: boostEnabled,
          browser: browserEnabled,
          file_context: uploadedFile?.content,
          file_name: uploadedFile?.name,
          lang: currentLang,
          strict_corpus_only: siteConfig?.strict_corpus_only ?? true,
        },
        (liveAccumulatedText) => {
          if (!controller.signal.aborted) {
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantMsgId ? { ...m, content: liveAccumulatedText } : m))
            );
          }
        },
        undefined,
        undefined,
        controller.signal
      );

      if (controller.signal.aborted) return;

      if (res.thread_id && res.thread_id !== activeThreadId) {
        setActiveThreadId(res.thread_id);
        loadThreads();
      } else if (isAuthenticated) {
        loadThreads();
      }

      const finalMsgId = res.message_id || assistantMsgId;
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantMsgId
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
    } catch (err: any) {
      if (controller.signal.aborted || err?.name === 'AbortError') {
        // Clean up empty assistant placeholder if cancelled before any chunks arrived
        setMessages((prev) => prev.filter((m) => m.id !== assistantMsgId || m.content.trim().length > 0));
        return;
      }
      const connectionErrorReply =
        dict.ui_failed_to_connect_to_the_scholarly_ass;

      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantMsgId
            ? {
                ...m,
                content: connectionErrorReply,
                citations: [],
                suggestedFollowups: [],
              }
            : m
        )
      );
    } finally {
      if (abortControllerRef.current === controller) {
        abortControllerRef.current = null;
      }
      setIsLoading(false);
    }
  };

  const handleResetChat = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    setIsLoading(false);
    setActiveThreadId(null);
    cleanupRecognition();
    cancelSpeechSynthesis();
    const initialWelcome = getInitialWelcome(currentLang, siteConfig, dict);
    setMessages([
      {
        ...initialWelcome,
        id: 'welcome-reset',
      },
    ]);
    setUploadedFile(null);
  };

  const handleSelectThread = async (threadId: string) => {
    try {
      const detail = await apiClient.ai.threads.get(threadId);
      setActiveThreadId(detail.id);
      const loaded = (detail.messages || []).map((m) => ({
        id: m.id,
        role: m.role,
        content: m.content,
        citations: m.citations,
        suggestedFollowups: m.suggested_followups,
        mode: m.mode,
        agentTrace: m.agent_trace,
        timestamp: dict.ui_just_now,
      }));
      setMessages(
        loaded.length > 0
          ? loaded
          : [getInitialWelcome(currentLang, siteConfig, dict)]
      );
      setShowHistory(false);
    } catch (err) {
      console.warn('Failed to load thread:', err);
    }
  };

  const handleInputChange = (val: string) => {
    setInputText(val);
    const trimmed = val.trimStart();
    setShowSlashMenu(trimmed === '/' || trimmed === '/b' || trimmed === '/bo' || trimmed === '/br');
  };

  const applySlashCommand = (cmd: '/boost' | '/browser') => {
    if (cmd === '/boost') setBoostEnabled(true);
    if (cmd === '/browser') setBrowserEnabled(true);
    setInputText((prev) => prev.replace(/\/[a-zA-Z]*$/, '').trimStart());
    setShowSlashMenu(false);
  };

  const handleDeleteThread = async (e: React.MouseEvent, threadId: string) => {
    e.stopPropagation();
    try {
      await apiClient.ai.threads.delete(threadId);
      setThreads((prev) => prev.filter((t) => t.id !== threadId));
      if (activeThreadId === threadId) {
        handleResetChat();
      }
    } catch (err) {
      console.warn('Failed to delete thread:', err);
    }
  };

  return (
    <>
      {/* Floating Activation Trigger Button */}
      <button
        onClick={() => setIsOpen(true)}
        className="fixed bottom-24 end-6 z-40 p-3.5 rounded-2xl bg-[#B85D36] hover:bg-[#9E4B28] text-white shadow-xl flex items-center gap-3 transition active:scale-95 border border-[#B85D36]/40 group"
        title="دستیار هوشمند فلسفی حیات"
        aria-label="دستیار هوشمند حیات"
      >
        <Sparkles className="w-5 h-5 text-[#E8B874] group-hover:rotate-12 transition duration-200" />
        <span className="text-xs font-bold hidden sm:inline-block">
          {dict.ui_ai_assistant}
        </span>
      </button>

      {/* Main AI Scholarly Assistant Modal/Drawer */}
      <AnimatePresence>
        {isOpen && (
          <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-0 sm:p-4 bg-black/60 backdrop-blur-xs">
            <motion.div
              initial={{ opacity: 0, y: 30, scale: 0.98 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 20, scale: 0.98 }}
              transition={{ duration: 0.22, ease: 'easeOut' }}
              className="bg-[#F7F4EF] dark:bg-[#121316] border border-stone-300/80 dark:border-neutral-800 rounded-t-3xl sm:rounded-3xl w-full max-w-2xl h-[88vh] sm:h-[680px] flex flex-col shadow-2xl overflow-hidden text-start font-sans"
            >
              {/* Header */}
              <div className="p-4 sm:p-5 bg-white dark:bg-[#16171B] border-b border-stone-200 dark:border-neutral-800 flex items-center justify-between gap-3 shrink-0">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-2xl bg-[#B85D36] text-white flex items-center justify-center shadow-xs shrink-0">
                    <Sparkles className="w-5 h-5 text-[#E8B874]" />
                  </div>
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-sm font-bold text-stone-900 dark:text-stone-100">
                        {dict.ui_scholarly_ai_assistant}
                      </h3>
                    </div>
                    <p className="text-[11px] text-stone-500 dark:text-stone-400">
                      {dict.ui_based_on_the_seminars_of_hojjat_al_isl}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    onClick={() => setShowHistory((prev) => !prev)}
                    className={`p-2 rounded-xl transition ${
                      showHistory
                        ? 'bg-[#B85D36] text-white'
                        : 'text-stone-500 hover:text-stone-800 dark:hover:text-stone-200 hover:bg-stone-100 dark:hover:bg-neutral-800'
                    }`}
                    title={dict.ai_tutor_history_title}
                  >
                    <History className="w-4 h-4" />
                  </button>
                  <button
                    onClick={handleResetChat}
                    className="p-2 rounded-xl text-stone-500 hover:text-stone-800 dark:hover:text-stone-200 hover:bg-stone-100 dark:hover:bg-neutral-800 transition"
                    title={dict.ui_new_conversation}
                  >
                    <RotateCcw className="w-4 h-4" />
                  </button>
                  <button
                    onClick={() => setIsOpen(false)}
                    className="p-2 rounded-xl text-stone-500 hover:text-stone-800 dark:hover:text-stone-200 hover:bg-stone-100 dark:hover:bg-neutral-800 transition"
                    title={dict.ui_close}
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>
              </div>

              {showHistory && (
                <div className="px-4 py-3 bg-[#FAF8F5] dark:bg-[#16171B] border-b border-stone-200 dark:border-neutral-800 max-h-44 overflow-y-auto space-y-1.5 shrink-0">
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <p className="text-xs font-bold text-stone-700 dark:text-stone-200">
                      {dict.ai_tutor_history_title}
                    </p>
                    {!isAuthenticated && (
                      <span className="text-[10px] text-[#B85D36] dark:text-[#E08A63]">
                        {dict.ai_tutor_login_for_history}
                      </span>
                    )}
                  </div>
                  {threads.length === 0 ? (
                    <p className="text-xs text-stone-500">{dict.ai_tutor_no_history}</p>
                  ) : (
                    threads.map((thr) => (
                      <div
                        key={thr.id}
                        onClick={() => handleSelectThread(thr.id)}
                        className={`flex items-center justify-between gap-2 px-3 py-1.5 rounded-xl border text-xs cursor-pointer transition ${
                          activeThreadId === thr.id
                            ? 'bg-[#B85D36]/10 border-[#B85D36]/40 text-[#B85D36] font-bold'
                            : 'bg-white dark:bg-neutral-900 border-stone-200 dark:border-neutral-800 text-stone-700 dark:text-stone-300'
                        }`}
                      >
                        <span className="truncate flex-1">{thr.title}</span>
                        <button
                          type="button"
                          onClick={(e) => handleDeleteThread(e, thr.id)}
                          className="p-1 text-stone-400 hover:text-red-600"
                          title={dict.ai_tutor_delete_thread}
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    ))
                  )}
                </div>
              )}

              {/* Subject Discipline Filter Chips */}
              <div className="px-4 py-3 bg-stone-100/70 dark:bg-[#18191D] border-b border-stone-200 dark:border-neutral-800 flex items-center gap-2 overflow-x-auto scrollbar-none text-xs shrink-0">
                {subjectOptions.map((sub) => (
                  <button
                    key={sub.value}
                    onClick={() => setActiveSubject(sub.value)}
                    className={`px-3 py-1 rounded-xl text-[11px] font-bold whitespace-nowrap transition cursor-pointer ${
                      activeSubject === sub.value
                        ? 'bg-[#B85D36] text-white'
                        : 'bg-white dark:bg-neutral-800 text-stone-600 dark:text-stone-300 hover:bg-stone-200 dark:hover:bg-neutral-700'
                    }`}
                  >
                    {sub.label}
                  </button>
                ))}
              </div>

              {/* Messages Container */}
              <div className="flex-1 p-4 sm:p-5 overflow-y-auto space-y-4">
                {messages.map((msg) => (
                  <div
                    key={msg.id}
                    className={`flex flex-col ${
                      msg.role === 'user' ? 'items-end' : 'items-start'
                    } space-y-2`}
                  >
                    <div
                      className={`max-w-[88%] rounded-2xl p-4 text-xs sm:text-sm leading-relaxed ${
                        msg.role === 'user'
                          ? 'bg-[#B85D36] text-white rounded-te-xs'
                          : 'bg-white dark:bg-[#18191D] border border-stone-200/90 dark:border-neutral-800 text-stone-800 dark:text-stone-200 rounded-ts-xs shadow-2xs'
                      }`}
                    >
                      {msg.role === 'assistant' && !msg.content && isLoading ? (
                        <div className="flex items-center gap-2 text-stone-500 py-1">
                          <Sparkles className="w-3.5 h-3.5 text-[#B85D36] dark:text-[#E08A63] animate-spin shrink-0" />
                          <span className="text-xs">
                            {dict.ui_retrieving_arguments_and_streaming_ana}
                          </span>
                        </div>
                      ) : (
                        <div className="space-y-2">
                          {msg.role === 'assistant' && msg.agentTrace && msg.agentTrace.length > 0 && (
                            <div>
                              <button
                                type="button"
                                onClick={() =>
                                  setExpandedTraceMap((prev) => ({
                                    ...prev,
                                    [msg.id]: !prev[msg.id],
                                  }))
                                }
                                className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-lg bg-[#FAF8F5] dark:bg-neutral-900 border border-stone-200 dark:border-neutral-800 text-[10px] text-[#8A532B] dark:text-[#D49A4E] hover:border-[#B85D36] transition cursor-pointer"
                              >
                                <GitBranch className="w-3 h-3" />
                                <span>{dict.ai_tutor_trace_title}</span>
                                {msg.mode && msg.mode !== 'standard' && (
                                  <span className="px-1 rounded bg-[#B85D36]/15 text-[#B85D36] dark:text-[#E08A63] font-bold">
                                    {msg.mode}
                                  </span>
                                )}
                                {expandedTraceMap[msg.id] ? (
                                  <ChevronUp className="w-3 h-3" />
                                ) : (
                                  <ChevronDown className="w-3 h-3" />
                                )}
                              </button>
                              {expandedTraceMap[msg.id] && (
                                <div className="mt-1.5 p-2 rounded-xl bg-[#FAF8F5] dark:bg-neutral-900 border border-stone-200 dark:border-neutral-800 space-y-1 text-[10px]">
                                  {msg.agentTrace.map((step, sIdx) => (
                                    <div key={sIdx} className="flex items-start gap-1.5 text-stone-600 dark:text-stone-400">
                                      <span className="font-mono text-[#B85D36] dark:text-[#E08A63] shrink-0">
                                        {step.node}:
                                      </span>
                                      <span>{step.detail}</span>
                                    </div>
                                  ))}
                                </div>
                              )}
                            </div>
                          )}
                          <p className="whitespace-pre-line text-start leading-[1.75]">{msg.content}</p>
                        </div>
                      )}

                      {/* Citations Card */}
                      {msg.citations && msg.citations.length > 0 && (
                        <div className="mt-3 pt-3 border-t border-stone-100 dark:border-neutral-800/80 space-y-2">
                          <span className="text-[11px] font-bold text-[#B85D36] dark:text-[#E08A63] flex items-center gap-1">
                            <BookOpen className="w-3.5 h-3.5" />
                            <span>
                              {dict.ui_scholarly_citations_references}
                            </span>
                          </span>
                          {msg.citations.map((cite, cIdx) => (
                            <div
                              key={cIdx}
                              className="p-2.5 rounded-xl bg-stone-50 dark:bg-neutral-900 border border-stone-200/80 dark:border-neutral-800 text-[11px] space-y-1"
                            >
                              <div className="flex items-center justify-between gap-2">
                                <div className="font-bold text-stone-800 dark:text-stone-200 truncate">
                                  {cite.source}
                                </div>
                                {cite.url ? (
                                  <a
                                    href={cite.url}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className="shrink-0 px-2 py-0.5 rounded-md bg-[#B85D36]/10 dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] text-[11px] font-medium flex items-center gap-1 hover:bg-[#B85D36] hover:text-white transition"
                                  >
                                    <ExternalLink className="w-3 h-3" />
                                    <span>{dict.ai_tutor_media_web}</span>
                                  </a>
                                ) : cite.media_type && cite.media_type !== 'text' && (
                                  <span className="shrink-0 px-2 py-0.5 rounded-md bg-[#B85D36]/10 dark:bg-[#E08A63]/15 text-[#B85D36] dark:text-[#E08A63] text-[11px] font-medium flex items-center gap-1">
                                    {cite.media_type === 'video' ? (
                                      <Video className="w-3 h-3" />
                                    ) : cite.media_type === 'web' ? (
                                      <Globe className="w-3 h-3" />
                                    ) : (
                                      <Headphones className="w-3 h-3" />
                                    )}
                                    <span>
                                      {cite.media_type === 'video'
                                        ? dict.ai_tutor_media_video
                                        : cite.media_type === 'web'
                                        ? dict.ai_tutor_media_web
                                        : dict.ai_tutor_media_audio}
                                    </span>
                                  </span>
                                )}
                              </div>
                              <div className="flex items-center gap-2 text-[11px] text-stone-500">
                                <span className="font-num">{cite.page_or_session}</span>
                                {cite.timestamp_label && (
                                  <>
                                    <span className="text-stone-300 dark:text-neutral-700">•</span>
                                    <span className="font-num text-[#B85D36] dark:text-[#E08A63] flex items-center gap-1 font-medium">
                                      <Clock className="w-3 h-3" />
                                      {cite.timestamp_label}
                                    </span>
                                  </>
                                )}
                              </div>
                              <p className="text-[11px] text-stone-600 dark:text-stone-400 leading-relaxed">
                                «{cite.snippet}»
                              </p>
                            </div>
                          ))}
                        </div>
                      )}

                      {/* Assistant Action Buttons */}
                      {msg.role === 'assistant' && (
                        <div className="mt-2.5 pt-2 border-t border-stone-100 dark:border-neutral-800/60 flex items-center justify-between text-[11px] text-stone-400">
                          <span className="text-[11px] font-num">{msg.timestamp}</span>
                          <div className="flex items-center gap-2">
                            <button
                              onClick={() => handleSpeak(msg.content)}
                              className="p-1 hover:text-[#B85D36] transition"
                              title={dict.ui_voice_readout}
                            >
                              <Volume2 className="w-3.5 h-3.5" />
                            </button>
                            <button
                              onClick={() => handleCopy(msg.id, msg.content)}
                              className="p-1 hover:text-[#B85D36] transition"
                              title={dict.ui_copy_text}
                            >
                              {copiedId === msg.id ? (
                                <Check className="w-3.5 h-3.5 text-[#B85D36]" />
                              ) : (
                                <Copy className="w-3.5 h-3.5" />
                              )}
                            </button>
                          </div>
                        </div>
                      )}
                    </div>

                    {/* Suggested followups */}
                    {msg.suggestedFollowups && msg.suggestedFollowups.length > 0 && (
                      <div className="flex flex-wrap gap-2 pt-1 max-w-[88%]">
                        {msg.suggestedFollowups.map((q, qIdx) => (
                          <button
                            key={qIdx}
                            onClick={() => handleSendMessage(q)}
                            className="px-3 py-1 rounded-lg bg-stone-100 dark:bg-neutral-800/80 hover:bg-[#B85D36]/10 hover:text-[#B85D36] border border-stone-200/60 dark:border-neutral-800 text-[11px] text-stone-600 dark:text-stone-300 transition text-start active:scale-95"
                          >
                            {q}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                ))}

                {isLoading && !messages.some((m) => m.role === 'assistant' && !m.content) && (
                  <div className="flex items-start">
                    <div className="rounded-2xl p-3 bg-white dark:bg-[#18191D] border border-stone-200 dark:border-neutral-800 text-xs text-stone-500 flex items-center gap-2">
                      <Sparkles className="w-3.5 h-3.5 text-[#B85D36] dark:text-[#E08A63] animate-spin shrink-0" />
                      <span>
                        {dict.ui_retrieving_and_analyzing_arguments_fro}
                      </span>
                    </div>
                  </div>
                )}

                <div ref={messagesEndRef} />
              </div>

              {/* Uploaded File Chip */}
              {uploadedFile && (
                <div className="px-4 py-2 bg-[#B85D36]/10 dark:bg-neutral-900 border-t border-stone-200 dark:border-neutral-800 flex items-center justify-between text-xs text-[#B85D36] dark:text-[#E08A63]">
                  <div className="flex items-center gap-2 truncate">
                    <FileText className="w-3.5 h-3.5 shrink-0" />
                    <span className="truncate">
                      {dict.ui_attached_document}
                      {uploadedFile.name}
                    </span>
                  </div>
                  <button
                    onClick={() => setUploadedFile(null)}
                    className="p-1 hover:text-[#B85D36] transition"
                    title={dict.ui_remove_file}
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>
              )}

              {/* Footer Input Box */}
              <div className="p-3 sm:p-4 bg-white dark:bg-[#16171B] border-t border-stone-200 dark:border-neutral-800 shrink-0 space-y-2 relative">
                <AnimatePresence>
                  {showSlashMenu && (
                    <motion.div
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: 6 }}
                      className="absolute bottom-full mb-2 start-4 end-4 bg-white dark:bg-[#18191D] border border-stone-200 dark:border-neutral-800 rounded-2xl shadow-md p-2 space-y-1 z-20"
                    >
                      <button
                        type="button"
                        onClick={() => applySlashCommand('/boost')}
                        className="w-full flex items-center justify-between px-3 py-2 rounded-xl hover:bg-stone-100 dark:hover:bg-neutral-800 text-xs text-start transition cursor-pointer"
                      >
                        <span className="flex items-center gap-2 font-bold text-[#B85D36] dark:text-[#E08A63]">
                          <Zap className="w-3.5 h-3.5" />
                          <span>/boost</span>
                        </span>
                        <span className="text-stone-500">{dict.ai_tutor_boost_label}</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => applySlashCommand('/browser')}
                        className="w-full flex items-center justify-between px-3 py-2 rounded-xl hover:bg-stone-100 dark:hover:bg-neutral-800 text-xs text-start transition cursor-pointer"
                      >
                        <span className="flex items-center gap-2 font-bold text-[#B85D36] dark:text-[#E08A63]">
                          <Globe className="w-3.5 h-3.5" />
                          <span>/browser</span>
                        </span>
                        <span className="text-stone-500">{dict.ai_tutor_browser_label}</span>
                      </button>
                    </motion.div>
                  )}
                </AnimatePresence>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setBoostEnabled((prev) => !prev)}
                    className={`px-2.5 py-1 rounded-xl border text-[11px] inline-flex items-center gap-1.5 transition cursor-pointer ${
                      boostEnabled
                        ? 'bg-[#B85D36] text-white border-[#B85D36]'
                        : 'bg-stone-100 dark:bg-neutral-800 border-stone-200 dark:border-neutral-700 text-stone-600 dark:text-stone-300'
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
                        ? 'bg-[#B85D36] text-white border-[#B85D36]'
                        : 'bg-stone-100 dark:bg-neutral-800 border-stone-200 dark:border-neutral-700 text-stone-600 dark:text-stone-300'
                    }`}
                  >
                    <Globe className="w-3 h-3" />
                    <span>{dict.ai_tutor_browser_label}</span>
                  </button>
                </div>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    handleSendMessage();
                  }}
                  className="flex items-center gap-2"
                >
                  <input
                    type="file"
                    ref={fileInputRef}
                    onChange={handleFileUpload}
                    className="hidden"
                    accept=".txt,.pdf,.doc,.docx"
                  />

                  <button
                    type="button"
                    onClick={() => fileInputRef.current?.click()}
                    className="p-3 rounded-xl bg-stone-100 dark:bg-neutral-800 text-stone-600 dark:text-stone-300 hover:text-[#B85D36] transition"
                    title={dict.ui_upload_treatise_or_document}
                  >
                    <Paperclip className="w-4 h-4" />
                  </button>

                  <button
                    type="button"
                    onClick={toggleRecording}
                    className={`p-3 rounded-xl transition ${
                      isRecording
                        ? 'bg-[#B85D36] text-white ring-2 ring-[#B85D36]/30 shadow-sm'
                        : 'bg-stone-100 dark:bg-neutral-800 text-stone-600 dark:text-stone-300 hover:text-[#B85D36]'
                    }`}
                    title={isRecording ? dict.ai_stop_recording : dict.ai_start_recording}
                  >
                    {isRecording ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
                  </button>

                  <input
                    type="text"
                    value={inputText}
                    onChange={(e) => handleInputChange(e.target.value)}
                    placeholder={
                      isRecording
                        ? dict.ui_listening_please_speak
                        : dict.ui_ask_a_philosophical_question_or_state_
                    }
                    className="flex-1 px-3.5 py-3 rounded-xl bg-stone-100 dark:bg-neutral-800/90 border border-stone-200 dark:border-neutral-700 text-xs sm:text-sm outline-none focus:border-[#B85D36] dark:focus:border-[#E08A63] text-stone-900 dark:text-stone-100 transition"
                  />

                  <button
                    type="submit"
                    disabled={!inputText.trim() || isLoading}
                    className="p-3 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white disabled:opacity-40 transition active:scale-95"
                    title={dict.ui_send_message}
                  >
                    <Send className="w-4 h-4" />
                  </button>
                </form>
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </>
  );
}
