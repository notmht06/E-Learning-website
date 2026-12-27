'use client';

import React, { useState, useEffect } from 'react';
import {
  Radio,
  CheckCircle2,
  FileAudio,
  Database,
  RefreshCw,
  Loader2,
  UploadCloud,
} from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';
import { useAuth } from '@/context/AuthContext';
import { useData } from '@/context/DataContext';
import { apiClient } from '@/services/apiClient';
import { DRMTokenData } from '@/types';
import { FileUploadProgress, type UploadProgressItem } from '@/components/ui/FileUploadProgress';
import { ThemedSelect } from '@/components/ui/ThemedSelect';
import { toast } from 'sonner';

export function AdminMediaTab() {
  const { toLocale, dict } = useLanguage();
  const { user } = useAuth();
  const { courses, siteConfig } = useData();
  const aiEnabled = Boolean(siteConfig?.ai_enabled);
  const [tokenResult, setTokenResult] = useState<DRMTokenData | null>(null);
  const [isIssuingToken, setIsIssuingToken] = useState(false);

  // RAG Audio/Video Transcript Ingestion State
  const [ragStats, setRagStats] = useState<{
    total_chunks: number;
    audio_chunks: number;
    video_chunks: number;
  } | null>(null);
  const [courseTitle, setCourseTitle] = useState('دوره خارج شرح اسفار اربعه');
  const [sessionName, setSessionName] = useState('جلسه ۱۵: برهان صدیقین');
  const [mediaType, setMediaType] = useState<'audio' | 'video'>('audio');
  const [transcriptText, setTranscriptText] = useState('');
  const [isIngesting, setIsIngesting] = useState(false);
  const [ingestSuccessMsg, setIngestSuccessMsg] = useState<string | null>(null);
  const [uploadQueue, setUploadQueue] = useState<UploadProgressItem[]>([]);
  const [jobs, setJobs] = useState<
    Array<{
      id: string;
      queue_name: string;
      task_name: string;
      status: string;
      attempts: number;
      max_retries: number;
      last_error?: string | null;
      created_at?: string | null;
    }>
  >([]);
  const [isLoadingJobs, setIsLoadingJobs] = useState(false);
  const fileMapRef = React.useRef<Map<string, File>>(new Map());

  const loadJobs = React.useCallback(async () => {
    setIsLoadingJobs(true);
    try {
      const res = await apiClient.admin.getJobs({ limit: 30 });
      setJobs(res.jobs || []);
    } catch (err) {
      console.warn('Failed to load background jobs:', err);
    } finally {
      setIsLoadingJobs(false);
    }
  }, []);

  const runFileUpload = async (id: string, file: File) => {
    setUploadQueue((prev) =>
      prev.map((r) => (r.id === id ? { ...r, status: 'uploading', progress: 5, errorMessage: undefined } : r))
    );
    try {
      const res = await apiClient.admin.uploadMedia(file, (pct) => {
        setUploadQueue((prev) =>
          prev.map((r) => (r.id === id ? { ...r, status: 'uploading', progress: pct } : r))
        );
      });
      setUploadQueue((prev) =>
        prev.map((r) => (r.id === id ? { ...r, status: 'success', progress: 100 } : r))
      );
      toast.success(`فایل «${file.name}» با موفقیت بارگذاری شد (${res.file_url}).`);
    } catch (err: any) {
      setUploadQueue((prev) =>
        prev.map((r) =>
          r.id === id ? { ...r, status: 'error', errorMessage: err?.message || 'خطا در بارگذاری' } : r
        )
      );
    }
  };

  const handleDirectMediaFiles = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    if (files.length === 0) return;
    const newItems: UploadProgressItem[] = files.map((file, idx) => {
      const id = `up-${Date.now()}-${idx}`;
      const ext = file.name.split('.').pop()?.toLowerCase() || '';
      fileMapRef.current.set(id, file);
      return {
        id,
        name: file.name.replace(/\.[^/.]+$/, ''),
        ext,
        bytes: file.size,
        status: 'idle',
        progress: 0,
      };
    });
    setUploadQueue((prev) => [...newItems, ...prev]);
    newItems.forEach((item) => {
      const file = fileMapRef.current.get(item.id);
      if (file) void runFileUpload(item.id, file);
    });
    e.target.value = '';
  };

  useEffect(() => {
    if (aiEnabled) {
      apiClient.ai
        .getIndexStats()
        .then((res) => setRagStats(res))
        .catch((err) => { console.warn('Failed to load RAG index stats:', err); });
    }
    void loadJobs();
  }, [loadJobs, aiEnabled]);

  const handleIssueSignedToken = async () => {
    const courseIds = Object.keys(courses);
    const targetCourseId = courseIds[0];
    if (!user?.id || !targetCourseId || isIssuingToken) {
      if (!targetCourseId) {
        toast.error(dict.admin_media_drm_no_course);
      }
      return;
    }
    setIsIssuingToken(true);
    try {
      const res = await apiClient.stream.getToken(user.id, targetCourseId, 1);
      setTokenResult(res);
    } catch (err: any) {
      toast.error(err?.message || dict.admin_media_drm_error);
    } finally {
      setIsIssuingToken(false);
    }
  };

  const handleIngestTranscript = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!transcriptText.trim() || isIngesting) return;
    setIsIngesting(true);
    setIngestSuccessMsg(null);
    try {
      const res = await apiClient.ai.ingestMediaTranscript({
        course_title: courseTitle,
        session_name: sessionName,
        media_type: mediaType,
        transcript_text: transcriptText.trim(),
        chunk_duration_sec: 120,
      });
      setIngestSuccessMsg(res.message || dict.admin_media_success_msg);
      setTranscriptText('');
      const updatedStats = await apiClient.ai.getIndexStats();
      setRagStats(updatedStats);
    } catch (err: any) {
      setIngestSuccessMsg(err?.message || dict.admin_media_error_msg);
    } finally {
      setIsIngesting(false);
    }
  };

  return (
    <div className="space-y-6 text-start">
      {/* Top Banner */}
      <div className="surface-card rounded-[20px] p-5 sm:p-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Radio className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
            <h2 className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2]">
              {dict.admin_media_banner_title}
            </h2>
          </div>
          <p className="text-xs text-[#6E655F] dark:text-[#A89F96] mt-1">
            {dict.admin_media_banner_desc}
          </p>
        </div>

        <button
          type="button"
          onClick={() => void handleIssueSignedToken()}
          disabled={isIssuingToken || !user?.id || Object.keys(courses).length === 0}
          className="px-3.5 py-2 rounded-xl surface-inset border border-[#E6DFD5]/80 dark:border-[#2A2622] hover:border-[#B85D36]/40 disabled:opacity-60 text-xs font-mono text-[#1F1A17] dark:text-[#FAF7F2] transition cursor-pointer inline-flex items-center gap-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/50"
        >
          {isIssuingToken && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
          <span>{dict.admin_media_btn_issue_token}</span>
        </button>
      </div>

      {tokenResult && (
        <div className="p-4 rounded-[16px] surface-inset border border-[#E6DFD5]/80 dark:border-[#2A2622] space-y-2 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-mono text-[#6E655F] dark:text-[#A89F96] text-[11px] uppercase tracking-wider">
              {dict.admin_media_drm_token_label}
            </span>
            <span className="font-num text-[11px] text-[#6E655F] dark:text-[#A89F96]">
              {dict.admin_media_drm_expires_label} {toLocale(tokenResult.expires_in_seconds)} {dict.admin_media_drm_seconds_unit}
            </span>
          </div>
          <p className="font-mono text-[#B85D36] dark:text-[#E08A63] break-all">{tokenResult.token}</p>
          {tokenResult.forensic_watermark && (
            <p className="font-mono text-[11px] text-[#6E655F] dark:text-[#A89F96]">
              {dict.admin_media_drm_watermark_label} {tokenResult.forensic_watermark}
            </p>
          )}
        </div>
      )}

      {/* Direct Media File Uploader with Tarhak FileUploadProgress */}
      <div className="surface-card rounded-[20px] p-5 sm:p-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-bold text-[#1F1A17] dark:text-[#FAF7F2] flex items-center gap-2">
              <UploadCloud className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
              <span>بارگذاری مستقیم فایل‌های صوتی، تصویری و متون</span>
            </h3>
            <p className="text-xs text-[#6E655F] dark:text-[#A89F96] mt-1">
              پشتیبانی از بارگذاری همزمان چند فایل با نمایش پیشرفت لحظه‌ای
            </p>
          </div>
          <label className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] text-white text-xs font-bold cursor-pointer transition active:scale-95 shrink-0">
            <UploadCloud className="w-4 h-4" />
            <span>انتخاب و آپلود فایل‌ها</span>
            <input
              type="file"
              multiple
              accept="audio/*,video/*,image/*,.pdf"
              onChange={handleDirectMediaFiles}
              className="hidden"
            />
          </label>
        </div>

        {uploadQueue.length > 0 && (
          <FileUploadProgress
            items={uploadQueue}
            onRetry={(id) => {
              const file = fileMapRef.current.get(id);
              if (file) void runFileUpload(id, file);
            }}
            onRemove={(id) => {
              fileMapRef.current.delete(id);
              setUploadQueue((prev) => prev.filter((r) => r.id !== id));
            }}
          />
        )}
      </div>

      {/* RAG Audio/Video Transcript Ingestion Studio */}
      <div className="surface-card rounded-[20px] p-5 sm:p-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-[#E6DFD5]/80 dark:border-[#2A2622] pb-3">
          <div className="flex items-center gap-2">
            <Database className="w-4 h-4 text-[#B85D36] dark:text-[#E08A63]" />
            <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100">
              {dict.admin_media_rag_title}
            </h3>
          </div>
          {ragStats && (
            <div className="flex items-center gap-3 text-[11px] font-mono text-zinc-500 font-num">
              <span className="flex items-center gap-1">
                <Database className="w-3.5 h-3.5 text-[#B85D36]" />
                {dict.admin_media_rag_total_chunks} {toLocale(ragStats.total_chunks)}
              </span>
              <span>•</span>
              <span>{dict.admin_media_rag_av_chunks} {toLocale(ragStats.audio_chunks + ragStats.video_chunks)}</span>
            </div>
          )}
        </div>

        {!aiEnabled ? (
          <div className="p-4 rounded-xl bg-[#FBF0EB] dark:bg-[#2A221E] border border-[#B85D36]/25 text-xs text-[#7C3E22] dark:text-[#E5B8A1] leading-relaxed">
            {dict.ai_coming_soon_admin_notice}
          </div>
        ) : (
        <form onSubmit={handleIngestTranscript} className="space-y-3">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                {dict.admin_media_field_course_title}
              </label>
              <input
                type="text"
                value={courseTitle}
                onChange={(e) => setCourseTitle(e.target.value)}
                className="w-full px-3 py-2 rounded-xl surface-inset border border-[#E6DFD5]/80 dark:border-[#2A2622] text-xs outline-none focus:border-[#B85D36]"
                required
              />
            </div>
            <div>
              <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                {dict.admin_media_field_session_name}
              </label>
              <input
                type="text"
                value={sessionName}
                onChange={(e) => setSessionName(e.target.value)}
                className="w-full px-3 py-2 rounded-xl surface-inset border border-[#E6DFD5]/80 dark:border-[#2A2622] text-xs outline-none focus:border-[#B85D36]"
                required
              />
            </div>
            <div>
              <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
                {dict.admin_media_field_media_type}
              </label>
              <ThemedSelect
                value={mediaType}
                onChange={(val) => setMediaType(val as 'audio' | 'video')}
                options={[
                  { value: 'audio', label: dict.admin_media_type_audio },
                  { value: 'video', label: dict.admin_media_type_video },
                ]}
              />
            </div>
          </div>

          <div>
            <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300 block mb-1">
              {dict.admin_media_field_transcript}
            </label>
            <textarea
              rows={4}
              placeholder={dict.admin_media_transcript_placeholder}
              value={transcriptText}
              onChange={(e) => setTranscriptText(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-zinc-50 dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 text-xs outline-none focus:border-[#B85D36]"
              required
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            {ingestSuccessMsg ? (
              <span className="text-xs font-bold text-[#B85D36] dark:text-[#E08A63] flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                <span>{ingestSuccessMsg}</span>
              </span>
            ) : (
              <span className="text-[11px] text-zinc-400">
                {dict.admin_media_rag_hint}
              </span>
            )}

            <button
              type="submit"
              disabled={isIngesting}
              className="px-5 py-2.5 rounded-xl bg-[#B85D36] hover:bg-[#9E4B28] disabled:opacity-60 text-white text-xs font-bold transition flex items-center gap-2 cursor-pointer"
            >
              {isIngesting ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <Database className="w-3.5 h-3.5" />
              )}
              <span>{dict.admin_media_btn_ingest}</span>
            </button>
          </div>
        </form>
        )}
      </div>

      {/* Real Background Processing Queue */}
      <div className="surface-card rounded-[20px] overflow-hidden">
        <div className="p-4 border-b border-[#E6DFD5]/80 dark:border-[#2A2622] flex justify-between items-center gap-3">
          <h3 className="text-xs font-bold text-[#6E655F] dark:text-[#A89F96]">{dict.admin_media_queue_title}</h3>
          <div className="flex items-center gap-3">
            <span className="text-xs text-[#6E655F] dark:text-[#A89F96]">پردازش خودکار صوت و تصویر</span>
            <button
              type="button"
              onClick={() => void loadJobs()}
              disabled={isLoadingJobs}
              className="p-1.5 rounded-lg hover:bg-black/5 dark:hover:bg-white/5 text-[#6E655F] dark:text-[#A89F96] transition cursor-pointer disabled:opacity-50"
              aria-label="به‌روزرسانی صف"
              title="به‌روزرسانی صف"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${isLoadingJobs ? 'animate-spin' : ''}`} />
            </button>
          </div>
        </div>

        <div className="divide-y divide-zinc-100 dark:divide-zinc-800/60">
          {isLoadingJobs && jobs.length === 0 ? (
            <div className="p-6 text-center text-xs text-zinc-500 flex items-center justify-center gap-2">
              <Loader2 className="w-4 h-4 animate-spin text-[#B85D36]" />
              <span>در حال دریافت وضعیت صف پردازش...</span>
            </div>
          ) : jobs.length === 0 ? (
            <div className="p-6 text-center text-xs text-[#6E655F] dark:text-[#A89F96]">
              در حال حاضر هیچ کاری در صف پردازش ثبت نشده است.
            </div>
          ) : (
            jobs.map((job) => {
              const statusLabel =
                job.status === 'completed'
                  ? dict.admin_media_status_completed
                  : job.status === 'running'
                  ? 'در حال پردازش'
                  : job.status === 'pending'
                  ? 'در انتظار'
                  : job.status === 'failed' || job.status === 'dlq'
                  ? 'ناموفق'
                  : job.status;
              return (
                <div
                  key={job.id}
                  className="p-4 flex items-center justify-between gap-4 text-xs hover:bg-zinc-50 dark:hover:bg-zinc-900/30 transition"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <FileAudio className="w-5 h-5 text-[#B85D36] shrink-0" />
                    <div className="min-w-0">
                      <h4 className="font-bold text-zinc-900 dark:text-zinc-100 truncate">{job.task_name}</h4>
                      <span className="font-mono text-[11px] text-zinc-400 block truncate">
                        {job.id} • {job.queue_name}
                      </span>
                      {job.last_error && (
                        <span className="text-[11px] text-rose-600 dark:text-rose-400 block truncate">
                          {job.last_error}
                        </span>
                      )}
                    </div>
                  </div>
                  <div className="flex items-center gap-3 shrink-0">
                    <span className="font-num text-[11px] text-zinc-500">
                      تلاش {toLocale(job.attempts)}/{toLocale(job.max_retries)}
                    </span>
                    <span
                      className={`px-2 py-0.5 rounded text-[11px] font-bold ${
                        job.status === 'failed' || job.status === 'dlq'
                          ? 'bg-rose-500/10 text-rose-600 dark:text-rose-400'
                          : 'bg-[#B85D36]/10 text-[#B85D36] dark:text-[#E08A63]'
                      }`}
                    >
                      {statusLabel}
                    </span>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
}
