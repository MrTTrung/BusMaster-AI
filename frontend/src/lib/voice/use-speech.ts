import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  pickSttProvider,
  STT_MESSAGES,
  type SpeechToTextProvider,
  type SttErrorCode,
  type SttLang,
  type SttState,
  type Transcriber,
} from '@/lib/voice/stt';
import {
  BrowserSpeechProvider,
  detectLang,
  loadTtsSettings,
  saveTtsSettings,
  type TtsSettings,
  type TtsState,
  type TtsVoice,
} from '@/lib/voice/tts';

/**
 * Microphone input. The provider is chosen once per mount; recognised text
 * is only handed to `onText` (the caller appends it to a text box). The
 * microphone is released on unmount.
 */
export function useSpeechInput(opts: {
  serverEnabled: boolean;
  transcriber: Transcriber;
  maxSeconds: number;
  onText: (text: string) => void;
}) {
  const { serverEnabled, transcriber, maxSeconds, onText } = opts;
  const provider = useMemo<SpeechToTextProvider | null>(
    () => pickSttProvider(serverEnabled, transcriber),
    // The transcriber is stable for the page; only the server flag matters.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [serverEnabled],
  );
  const [state, setState] = useState<SttState>('idle');
  const [interim, setInterim] = useState('');
  const [seconds, setSeconds] = useState(0);
  const [error, setError] = useState<{ code: SttErrorCode; message: string } | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const onTextRef = useRef(onText);
  onTextRef.current = onText;

  useEffect(() => () => provider?.abort(), [provider]);

  const start = useCallback(
    async (lang: SttLang) => {
      setError(null);
      setNotice(null);
      setSeconds(0);
      if (!provider) {
        setError({ code: 'not-supported', message: STT_MESSAGES['not-supported'] });
        return;
      }
      await provider.start(
        { lang, maxSeconds },
        {
          onInterim: setInterim,
          onFinal: (text) => onTextRef.current(text),
          onState: setState,
          onError: (code, message) => setError({ code, message }),
          onTick: setSeconds,
          onLimit: (max) => setNotice(`Đã đạt giới hạn ${max} giây nên micro đã tự tắt. Bạn có thể bật lại để nói tiếp.`),
        },
      );
    },
    [provider, maxSeconds],
  );

  return {
    supported: !!provider,
    providerLabel: provider?.label ?? null,
    providerId: provider?.id ?? null,
    state,
    interim,
    seconds,
    error,
    notice,
    clearMessages: () => {
      setError(null);
      setNotice(null);
    },
    start,
    pause: () => provider?.pause(),
    resume: () => provider?.resume(),
    stop: () => provider?.stop(),
    abort: () => {
      provider?.abort();
      setInterim('');
    },
  };
}

/** Reading answers aloud with the browser voice; one utterance at a time. */
export function useSpeechOutput() {
  const provider = useMemo(() => new BrowserSpeechProvider(), []);
  const [state, setState] = useState<TtsState>('idle');
  const [speakingId, setSpeakingId] = useState<string | null>(null);
  const [voices, setVoices] = useState<TtsVoice[]>([]);
  const [settings, setSettingsState] = useState<TtsSettings>(() => loadTtsSettings());
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!provider.supported()) return undefined;
    const refresh = () => setVoices(provider.voices());
    refresh();
    const off = provider.onVoicesChanged(refresh);
    return () => {
      off();
      provider.stop();
    };
  }, [provider]);

  const setSettings = useCallback((next: TtsSettings) => {
    setSettingsState(next);
    saveTtsSettings(next);
  }, []);

  const speak = useCallback(
    (id: string, text: string) => {
      setError(null);
      const lang = settings.lang === 'auto' ? detectLang(text) : settings.lang;
      setSpeakingId(id);
      provider.speak(text, { lang, voiceId: settings.voiceId, rate: settings.rate }, {
        onState: (s) => {
          setState(s);
          if (s === 'idle') setSpeakingId((current) => (current === id ? null : current));
        },
        onError: (message) => setError(message),
      });
    },
    [provider, settings],
  );

  return {
    supported: provider.supported(),
    state,
    speakingId,
    voices,
    settings,
    setSettings,
    error,
    speak,
    pause: () => provider.pause(),
    resume: () => provider.resume(),
    stop: () => {
      provider.stop();
      setSpeakingId(null);
    },
  };
}

export type SpeechInput = ReturnType<typeof useSpeechInput>;
export type SpeechOutput = ReturnType<typeof useSpeechOutput>;
