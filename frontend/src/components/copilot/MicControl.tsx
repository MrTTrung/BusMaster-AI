import React, { useEffect, useMemo, useState } from 'react';
import { Mic, MicOff, Pause, Play, Square } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';
import { STT_LANGS, STT_MESSAGES, type SttLang, type SttState, type Transcriber } from '@/lib/voice/stt';
import { useSpeechInput } from '@/lib/voice/use-speech';
import { copilotApi, type CopilotCapabilities } from '@/services/ai-copilot';

const LANG_KEY = 'aisb.stt.lang';

/**
 * Microphone button + controls. The microphone is opened only on click, and
 * recognised text is appended to the caller's text box: it is never sent.
 */
export const MicControl: React.FC<{
  caps: CopilotCapabilities;
  onText: (text: string) => void;
  onState?: (state: SttState) => void;
  stopSignal?: number;
  compact?: boolean;
}> = ({ caps, onText, onState, stopSignal, compact }) => {
  const transcriber = useMemo<Transcriber>(
    () => async (wav, lang) => (await copilotApi.transcribe(wav, lang)).text,
    [],
  );
  const [lang, setLang] = useState<SttLang>(() => (localStorage.getItem(LANG_KEY) as SttLang) || 'vi-VN');
  const mic = useSpeechInput({
    serverEnabled: caps.voice.server_stt_enabled,
    transcriber,
    maxSeconds: caps.voice.max_seconds,
    onText,
  });

  useEffect(() => { onState?.(mic.state); }, [mic.state, onState]);
  useEffect(() => {
    if (stopSignal) mic.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stopSignal]);

  const active = mic.state === 'listening' || mic.state === 'paused';
  const pickLang = (value: SttLang) => {
    setLang(value);
    localStorage.setItem(LANG_KEY, value);
  };

  // TASK 26 (ISSUE-07): no recogniser in this browser (and server STT off) ->
  // say so up front and keep the button inert. Nothing calls start(), so the
  // microphone permission is never requested. Typing and read-aloud are unaffected.
  if (!mic.supported) {
    return (
      <div className={cn('space-y-1.5', compact && 'text-xs')}>
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="gap-1.5"
          disabled
          aria-label="Micro không khả dụng trên trình duyệt này"
          aria-describedby="stt-unsupported"
        >
          <MicOff className="h-4 w-4" aria-hidden />Nói
        </Button>
        <p id="stt-unsupported" className="text-xs text-muted-foreground">{STT_MESSAGES['not-supported']}</p>
      </div>
    );
  }

  return (
    <div className={cn('space-y-1.5', compact && 'text-xs')}>
      <div className="flex flex-wrap items-center gap-2">
        {!active ? (
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="gap-1.5"
            onClick={() => void mic.start(lang)}
            disabled={mic.state === 'processing'}
            aria-label="Bật micro để nói"
          >
            <Mic className="h-4 w-4" aria-hidden />
            {mic.state === 'processing' ? 'Đang chép lời…' : 'Nói'}
          </Button>
        ) : (
          <>
            {mic.state === 'paused' ? (
              <Button type="button" variant="outline" size="sm" className="gap-1.5" onClick={mic.resume}><Play className="h-4 w-4" aria-hidden />Nghe tiếp</Button>
            ) : (
              <Button type="button" variant="outline" size="sm" className="gap-1.5" onClick={mic.pause}><Pause className="h-4 w-4" aria-hidden />Tạm dừng</Button>
            )}
            <Button type="button" variant="outline" size="sm" className="gap-1.5 border-rose-300 text-rose-700 dark:text-rose-300" onClick={mic.stop}>
              <Square className="h-4 w-4" aria-hidden />Dừng nghe
            </Button>
            <span className="text-xs tabular-nums text-muted-foreground" aria-label={`Đã nghe ${mic.seconds} giây`}>
              {mic.seconds}s / {caps.voice.max_seconds}s
            </span>
          </>
        )}
        <label className="sr-only" htmlFor="stt-lang">Ngôn ngữ nói</label>
        <select
          id="stt-lang"
          value={lang}
          onChange={(e) => pickLang(e.target.value as SttLang)}
          disabled={active}
          className="h-8 rounded-md border border-input bg-background px-2 text-xs"
        >
          {STT_LANGS.map((l) => <option key={l.value} value={l.value}>{l.label}</option>)}
        </select>
      </div>
      {mic.interim && <p className="text-xs italic text-muted-foreground" aria-live="polite">Đang nhận diện: {mic.interim}</p>}
      {mic.error && <p role="alert" className="text-xs text-rose-700 dark:text-rose-300">{mic.error.message}</p>}
      {mic.notice && <p className="text-xs text-amber-700 dark:text-amber-300">{mic.notice}</p>}
    </div>
  );
};
