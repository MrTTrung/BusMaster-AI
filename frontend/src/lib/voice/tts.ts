/**
 * Text-to-speech provider abstraction (TASK 24 phase 3).
 *
 * Only the browser's speechSynthesis is implemented: it is free and needs no
 * backend. A server provider (paid TTS) can implement the same interface
 * later after approval. Whatever is spoken must already be on screen for the
 * same user, so speech never reveals more than the backend allowed to show.
 */

export type TtsLang = 'vi-VN' | 'en-US' | 'ko-KR';
export type TtsState = 'idle' | 'speaking' | 'paused';

export interface TtsVoice {
  id: string;
  name: string;
  lang: string;
  local: boolean;
}

export interface TtsOptions {
  lang: TtsLang;
  voiceId?: string | null;
  rate: number;
}

export interface TtsCallbacks {
  onState: (state: TtsState) => void;
  onError?: (message: string) => void;
}

export interface TextToSpeechProvider {
  readonly id: string;
  supported(): boolean;
  voices(): TtsVoice[];
  onVoicesChanged(cb: () => void): () => void;
  /** Stops anything playing, then reads `text`. */
  speak(text: string, opts: TtsOptions, cb: TtsCallbacks): void;
  pause(): void;
  resume(): void;
  stop(): void;
}

export const RATE_MIN = 0.5;
export const RATE_MAX = 2;
const MAX_CHUNK = 200;

/** Remove what should never be read aloud: code, JSON, ids, links, markup. */
export const toSpeakableText = (input: string): string => {
  let text = input;
  text = text.replace(/```[\s\S]*?```/g, ' (nội dung kỹ thuật, xem trên màn hình) ');
  text = text.replace(/`[^`]*`/g, ' ');
  // JSON-looking objects or arrays.
  text = text.replace(/\{[^{}]*"[^"]*"\s*:[^{}]*\}/g, ' ');
  text = text.replace(/\[[^[\]]*\{[^[\]]*\][^[\]]*\]/g, ' ');
  text = text.replace(/\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b/gi, ' ');
  text = text.replace(/\bhttps?:\/\/\S+/gi, ' đường dẫn ');
  // Setting names and identifiers such as AI_PROVIDER or booking_id.
  text = text.replace(/\b[A-Za-z]+(?:_[A-Za-z0-9]+)+\b/g, ' ');
  text = text.replace(/\bHTTP\s*\d{3}\b/gi, ' ');
  text = text.replace(/(^|\s)=\S*/g, ' ').replace(/\(\s*\)|\[\s*\]/g, ' ');
  // Markdown markers, table pipes and bullets.
  text = text.replace(/^\s{0,3}#{1,6}\s+/gm, '');
  text = text.replace(/[*_~|>#]+/g, ' ');
  text = text.replace(/^\s*(?:[-•▪]|\d+[.)])\s+/gm, '');
  text = text.replace(/\n{2,}/g, '. ').replace(/\n/g, ', ');
  text = text.replace(/\s+([,.;:!?])/g, '$1').replace(/([,.;:])\1+/g, '$1');
  text = text.replace(/\s{2,}/g, ' ').trim();
  return text.replace(/^[,.;:\s]+/, '');
};

/** Split into pieces short enough for every engine (Chrome stops long utterances). */
export const chunkForSpeech = (text: string, max = MAX_CHUNK): string[] => {
  const sentences = text.match(/[^.!?。]+[.!?。]*\s*/g) ?? [text];
  const out: string[] = [];
  let current = '';
  const flush = () => {
    if (current.trim()) out.push(current.trim());
    current = '';
  };
  for (const sentence of sentences) {
    if (sentence.length > max) {
      flush();
      const words = sentence.split(/\s+/);
      for (const word of words) {
        if ((current + ' ' + word).length > max) flush();
        current = current ? `${current} ${word}` : word;
      }
      flush();
    } else if ((current + sentence).length > max) {
      flush();
      current = sentence;
    } else {
      current += sentence;
    }
  }
  flush();
  return out;
};

/** Guess the reading language from the script used. */
export const detectLang = (text: string): TtsLang => {
  if (/[\uac00-\ud7af]/.test(text)) return 'ko-KR';
  if (/[ăâđêôơưàảãáạằẳẵắặầẩẫấậèẻẽéẹềểễếệìỉĩíịòỏõóọồổỗốộờởỡớợùủũúụừửữứựỳỷỹýỵ]/i.test(text)) return 'vi-VN';
  return 'en-US';
};

export class BrowserSpeechProvider implements TextToSpeechProvider {
  readonly id = 'browser';
  private generation = 0;
  private state: TtsState = 'idle';
  private cb: TtsCallbacks | null = null;

  supported(): boolean {
    return typeof window !== 'undefined' && 'speechSynthesis' in window && typeof SpeechSynthesisUtterance !== 'undefined';
  }

  voices(): TtsVoice[] {
    if (!this.supported()) return [];
    return window.speechSynthesis.getVoices().map((v) => ({
      id: v.voiceURI,
      name: v.name,
      lang: v.lang,
      local: v.localService,
    }));
  }

  onVoicesChanged(cb: () => void): () => void {
    if (!this.supported()) return () => undefined;
    window.speechSynthesis.addEventListener('voiceschanged', cb);
    return () => window.speechSynthesis.removeEventListener('voiceschanged', cb);
  }

  private setState(state: TtsState): void {
    this.state = state;
    this.cb?.onState(state);
  }

  private pickVoice(opts: TtsOptions): SpeechSynthesisVoice | null {
    const all = window.speechSynthesis.getVoices();
    if (opts.voiceId) {
      const chosen = all.find((v) => v.voiceURI === opts.voiceId);
      if (chosen && chosen.lang.slice(0, 2).toLowerCase() === opts.lang.slice(0, 2)) return chosen;
    }
    const prefix = opts.lang.slice(0, 2).toLowerCase();
    return all.find((v) => v.lang.toLowerCase().startsWith(prefix)) ?? null;
  }

  speak(text: string, opts: TtsOptions, cb: TtsCallbacks): void {
    if (!this.supported()) {
      cb.onError?.('Trình duyệt này không hỗ trợ đọc thành tiếng.');
      return;
    }
    this.stop();
    const speakable = toSpeakableText(text);
    const chunks = chunkForSpeech(speakable);
    if (chunks.length === 0) {
      cb.onError?.('Không có nội dung phù hợp để đọc.');
      return;
    }
    this.cb = cb;
    const generation = ++this.generation;
    const voice = this.pickVoice(opts);
    if (!voice) {
      cb.onError?.('Máy này chưa có giọng đọc cho ngôn ngữ đã chọn; trình duyệt sẽ dùng giọng mặc định.');
    }
    const rate = Math.min(RATE_MAX, Math.max(RATE_MIN, opts.rate || 1));
    chunks.forEach((chunk, index) => {
      const utterance = new SpeechSynthesisUtterance(chunk);
      utterance.lang = opts.lang;
      utterance.rate = rate;
      if (voice) utterance.voice = voice;
      utterance.onstart = () => {
        if (generation === this.generation && this.state !== 'paused') this.setState('speaking');
      };
      utterance.onend = () => {
        if (generation === this.generation && index === chunks.length - 1) this.setState('idle');
      };
      utterance.onerror = (e) => {
        if (generation !== this.generation) return;
        if (e.error === 'canceled' || e.error === 'interrupted') return;
        this.cb?.onError?.('Không đọc được nội dung này.');
        this.setState('idle');
      };
      window.speechSynthesis.speak(utterance);
    });
    this.setState('speaking');
  }

  pause(): void {
    if (this.state !== 'speaking') return;
    window.speechSynthesis.pause();
    this.setState('paused');
  }

  resume(): void {
    if (this.state !== 'paused') return;
    window.speechSynthesis.resume();
    this.setState('speaking');
  }

  stop(): void {
    if (!this.supported()) return;
    this.generation += 1; // ignore events from the cancelled utterances
    window.speechSynthesis.cancel();
    if (this.state !== 'idle') this.setState('idle');
  }
}

export interface TtsSettings {
  lang: 'auto' | TtsLang;
  voiceId: string | null;
  rate: number;
}

const STORAGE_KEY = 'aisb.tts';
export const DEFAULT_TTS_SETTINGS: TtsSettings = { lang: 'auto', voiceId: null, rate: 1 };

/** Reading preferences only (no personal data); kept in this browser. */
export const loadTtsSettings = (): TtsSettings => {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return DEFAULT_TTS_SETTINGS;
    const parsed = JSON.parse(raw) as Partial<TtsSettings>;
    const rate = typeof parsed.rate === 'number' ? Math.min(RATE_MAX, Math.max(RATE_MIN, parsed.rate)) : 1;
    const lang = parsed.lang === 'vi-VN' || parsed.lang === 'en-US' || parsed.lang === 'ko-KR' ? parsed.lang : 'auto';
    return { lang, voiceId: typeof parsed.voiceId === 'string' ? parsed.voiceId : null, rate };
  } catch {
    return DEFAULT_TTS_SETTINGS;
  }
};

export const saveTtsSettings = (settings: TtsSettings): void => {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(settings));
  } catch {
    /* storage unavailable: preference not remembered */
  }
};
