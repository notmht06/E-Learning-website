/**
 * Multilingual Synchronized Subtitles & Closed Captions (CC) helpers.
 * Real subtitle cues are loaded exclusively from the backend transcription pipeline.
 */

export interface SubtitleCue {
  id: number;
  start: number; // in seconds
  end: number;   // in seconds
  text: {
    fa: string;
    ar: string;
    en: string;
  };
}

export type SubtitleLang = 'off' | 'fa' | 'ar' | 'en';

export function formatVttTime(seconds: number): string {
  const safeSec = Math.max(0, Number.isFinite(seconds) ? seconds : 0);
  const h = Math.floor(safeSec / 3600);
  const m = Math.floor((safeSec % 3600) / 60);
  const s = Math.floor(safeSec % 60);
  const ms = Math.floor((safeSec % 1) * 1000);
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}.${String(ms).padStart(3, '0')}`;
}

/**
 * Generates WebVTT markup with explicit RTL markers to prevent reversed punctuation in Chromium.
 */
export function generateWebVTT(cues: SubtitleCue[], lang: 'fa' | 'ar' | 'en' = 'fa'): string {
  const isRtl = lang === 'fa' || lang === 'ar';
  let vtt = 'WEBVTT - درس‌گفتار استاد\n\n';
  vtt += 'STYLE\n';
  vtt += '::cue {\n';
  vtt += `  direction: ${isRtl ? 'rtl' : 'ltr'};\n`;
  vtt += '  unicode-bidi: plaintext;\n';
  vtt += '  font-family: Dana, Tahoma, sans-serif;\n';
  vtt += '  background-color: rgba(15, 23, 42, 0.85);\n';
  vtt += '  color: #ffffff;\n';
  vtt += '  font-size: 1rem;\n';
  vtt += '  line-height: 1.6;\n';
  vtt += '  border-radius: 8px;\n';
  vtt += '}\n\n';

  cues.forEach((cue, idx) => {
    const line = (cue.text[lang] || cue.text.fa || cue.text.ar || cue.text.en || '').trim();
    if (!line) return;
    vtt += `${cue.id ?? idx + 1}\n`;
    vtt += `${formatVttTime(cue.start)} --> ${formatVttTime(cue.end)}\n`;
    vtt += isRtl ? `\u202B${line}\u202C\n\n` : `${line}\n\n`;
  });
  return vtt;
}

/**
 * Backward-compatible stub. No fabricated/cyclic subtitles are returned;
 * real captions must be fetched from GET /api/v1/courses/{courseId}/chapters/{chapterId}/subtitles.
 */
export function getCourseSubtitles(_courseId: string, _chapterId: number, _durationSeconds = 1800): SubtitleCue[] {
  return [];
}

/**
 * Returns the currently active cue text for the given timestamp and subtitle language.
 */
export function getActiveSubtitleText(
  cues: SubtitleCue[],
  currentTime: number,
  subLang: SubtitleLang
): string | null {
  if (subLang === 'off') return null;
  const activeCue = cues.find((c) => currentTime >= c.start && currentTime < c.end);
  if (!activeCue) return null;
  return activeCue.text[subLang] || null;
}
