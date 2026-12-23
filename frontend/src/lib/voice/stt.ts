/**
 * Speech-to-text provider abstraction (TASK 24 phase 2).
 *
 * Two providers:
 * - `web-speech`: the browser's SpeechRecognition (Chrome, Edge, Safari).
 *   The browser vendor processes the audio (Google for Chrome, Microsoft for
 *   Edge, Apple for Safari); nothing goes through our backend.
 * - `server-wav`: records 16 kHz mono PCM WAV and sends it to
 *   POST /ai/voice/transcribe. Only offered when the backend reports
 *   `server_stt_enabled` (off by default because it costs tokens).
 *
 * Rules shared by both: the microphone opens only after the user presses the
 * mic button, closes on stop/abort/time limit, and results are only handed to
 * the caller (the text box). Nothing is ever sent as a message by itself.
 */

export type SttLang = 'vi-VN' | 'en-US' | 'ko-KR';
export type SttState = 'idle' | 'listening' | 'paused' | 'processing';
export type SttErrorCode =
  | 'not-supported'
  | 'permission-denied'
  | 'no-microphone'
  | 'no-speech'
  | 'network'
  | 'server'
  | 'unknown';

export interface SttCallbacks {
  /** Text recognised so far in the current phrase (may still change). */
  onInterim: (text: string) => void;
  /** A finished piece of text, to be appended to the text box. */
  onFinal: (text: string) => void;
  onState: (state: SttState) => void;
  onError: (code: SttErrorCode, message: string) => void;
  /** Seconds listened so far (paused time excluded). */
  onTick?: (seconds: number) => void;
  /** The time limit stopped the recording. */
  onLimit?: (maxSeconds: number) => void;
}

export interface SttStartOptions {
  lang: SttLang;
  maxSeconds: number;
}

export interface SpeechToTextProvider {
  readonly id: 'web-speech' | 'server-wav';
  readonly label: string;
  supported(): boolean;
  start(opts: SttStartOptions, cb: SttCallbacks): Promise<void>;
  pause(): void;
  resume(): void;
  /** Finish: keep what was recognised (server-wav transcribes now). */
  stop(): void;
  /** Cancel: close the microphone and drop pending audio. */
  abort(): void;
}

export const STT_MESSAGES: Record<SttErrorCode, string> = {
  'not-supported': 'Trình duyệt này không hỗ trợ nhận diện giọng nói. Vui lòng gõ nội dung.',
  'permission-denied':
    'Trình duyệt đang chặn micro. Mở biểu tượng ổ khoá cạnh thanh địa chỉ, cho phép Micro rồi thử lại.',
  'no-microphone': 'Không tìm thấy micro trên thiết bị này.',
  'no-speech': 'Không nghe thấy giọng nói. Vui lòng nói gần micro hơn và thử lại.',
  network: 'Mất kết nối tới dịch vụ nhận diện giọng nói của trình duyệt.',
  server: 'Máy chủ không chép lời được đoạn ghi âm.',
  unknown: 'Nhận diện giọng nói gặp lỗi. Vui lòng thử lại hoặc gõ nội dung.',
};

// --- Web Speech API ------------------------------------------------------

interface RecognitionAlternative { transcript: string }
interface RecognitionResult { isFinal: boolean; 0: RecognitionAlternative; length: number }
interface RecognitionEvent { resultIndex: number; results: ArrayLike<RecognitionResult> }
interface RecognitionErrorEvent { error: string }
interface Recognition {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  maxAlternatives: number;
  onresult: ((e: RecognitionEvent) => void) | null;
  onerror: ((e: RecognitionErrorEvent) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}
type RecognitionCtor = new () => Recognition;

const recognitionCtor = (): RecognitionCtor | null => {
  if (typeof window === 'undefined') return null;
  const w = window as unknown as { SpeechRecognition?: RecognitionCtor; webkitSpeechRecognition?: RecognitionCtor };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
};

const mapRecognitionError = (error: string): SttErrorCode | null => {
  switch (error) {
    case 'not-allowed':
    case 'service-not-allowed':
      return 'permission-denied';
    case 'audio-capture':
      return 'no-microphone';
    case 'no-speech':
      return 'no-speech';
    case 'network':
      return 'network';
    case 'aborted':
      return null; // our own stop/abort
    default:
      return 'unknown';
  }
};

/** Elapsed-time counter that skips paused periods. */
class ListenClock {
  private startedAt = 0;
  private accumulated = 0;
  private timer: ReturnType<typeof setInterval> | null = null;

  run(onTick: (s: number) => void): void {
    this.startedAt = Date.now();
    this.timer = setInterval(() => onTick(this.seconds()), 250);
  }
  hold(): void {
    if (this.startedAt) this.accumulated += Date.now() - this.startedAt;
    this.startedAt = 0;
    if (this.timer) clearInterval(this.timer);
    this.timer = null;
  }
  seconds(): number {
    const running = this.startedAt ? Date.now() - this.startedAt : 0;
    return (this.accumulated + running) / 1000;
  }
  reset(): void {
    this.hold();
    this.accumulated = 0;
  }
}

export class WebSpeechProvider implements SpeechToTextProvider {
  readonly id = 'web-speech' as const;
  readonly label = 'Nhận diện của trình duyệt';
  private rec: Recognition | null = null;
  private cb: SttCallbacks | null = null;
  private opts: SttStartOptions | null = null;
  private state: SttState = 'idle';
  private clock = new ListenClock();

  supported(): boolean {
    return recognitionCtor() !== null;
  }

  private setState(state: SttState): void {
    this.state = state;
    this.cb?.onState(state);
  }

  private tick = (seconds: number): void => {
    this.cb?.onTick?.(seconds);
    if (this.opts && seconds >= this.opts.maxSeconds && this.state === 'listening') {
      this.cb?.onLimit?.(this.opts.maxSeconds);
      this.stop();
    }
  };

  private open(): void {
    const Ctor = recognitionCtor();
    if (!Ctor || !this.opts || !this.cb) return;
    const rec = new Ctor();
    rec.lang = this.opts.lang;
    rec.continuous = true;
    rec.interimResults = true;
    rec.maxAlternatives = 1;
    rec.onresult = (e) => {
      let interim = '';
      for (let i = e.resultIndex; i < e.results.length; i += 1) {
        const result = e.results[i];
        const text = result[0]?.transcript ?? '';
        if (result.isFinal) {
          if (text.trim()) this.cb?.onFinal(text.trim());
        } else {
          interim += text;
        }
      }
      this.cb?.onInterim(interim.trim());
    };
    rec.onerror = (e) => {
      const code = mapRecognitionError(e.error);
      if (!code) return;
      // "no-speech" ends one phrase; keep listening unless it was fatal.
      if (code === 'no-speech') {
        this.cb?.onError(code, STT_MESSAGES[code]);
        return;
      }
      this.cb?.onError(code, STT_MESSAGES[code]);
      this.close('idle');
    };
    rec.onend = () => {
      // Browsers end a session after silence or ~60 s; reopen while the user
      // is still listening and under the limit, so long sentences work.
      if (this.state === 'listening' && this.opts && this.clock.seconds() < this.opts.maxSeconds) {
        try {
          rec.start();
          return;
        } catch {
          /* fall through to idle */
        }
      }
      if (this.state === 'listening') this.close('idle');
    };
    this.rec = rec;
    rec.start();
  }

  private close(next: SttState): void {
    const rec = this.rec;
    this.rec = null;
    if (rec) {
      // onresult stays attached: the last phrase arrives after stop().
      rec.onend = null;
      try {
        rec.stop();
      } catch {
        /* already stopped */
      }
    }
    this.clock.hold();
    this.cb?.onInterim('');
    this.setState(next);
  }

  async start(opts: SttStartOptions, cb: SttCallbacks): Promise<void> {
    if (!this.supported()) {
      cb.onError('not-supported', STT_MESSAGES['not-supported']);
      return;
    }
    this.abort();
    this.opts = opts;
    this.cb = cb;
    this.clock.reset();
    this.setState('listening');
    this.clock.run(this.tick);
    try {
      this.open();
    } catch {
      cb.onError('unknown', STT_MESSAGES.unknown);
      this.close('idle');
    }
  }

  pause(): void {
    if (this.state === 'listening') this.close('paused');
  }

  resume(): void {
    if (this.state !== 'paused') return;
    this.setState('listening');
    this.clock.run(this.tick);
    try {
      this.open();
    } catch {
      this.close('idle');
    }
  }

  stop(): void {
    if (this.state === 'listening' || this.state === 'paused') this.close('idle');
  }

  abort(): void {
    const rec = this.rec;
    this.rec = null;
    if (rec) {
      rec.onend = null;
      rec.onresult = null;
      rec.onerror = null;
      try {
        rec.abort();
      } catch {
        /* ignore */
      }
    }
    this.clock.reset();
    if (this.state !== 'idle') this.setState('idle');
  }
}

// --- Server WAV recorder -------------------------------------------------

const TARGET_RATE = 16000;

export const encodeWav = (samples: Float32Array, rate: number): Blob => {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);
  const writeStr = (offset: number, s: string) => {
    for (let i = 0; i < s.length; i += 1) view.setUint8(offset + i, s.charCodeAt(i));
  };
  writeStr(0, 'RIFF');
  view.setUint32(4, 36 + samples.length * 2, true);
  writeStr(8, 'WAVE');
  writeStr(12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // PCM
  view.setUint16(22, 1, true); // mono
  view.setUint32(24, rate, true);
  view.setUint32(28, rate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, 'data');
  view.setUint32(40, samples.length * 2, true);
  let offset = 44;
  for (let i = 0; i < samples.length; i += 1, offset += 2) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  return new Blob([buffer], { type: 'audio/wav' });
};

export const downsample = (input: Float32Array, fromRate: number, toRate = TARGET_RATE): Float32Array => {
  if (fromRate === toRate) return input;
  const ratio = fromRate / toRate;
  const length = Math.floor(input.length / ratio);
  const out = new Float32Array(length);
  for (let i = 0; i < length; i += 1) {
    const start = Math.floor(i * ratio);
    const end = Math.min(input.length, Math.floor((i + 1) * ratio));
    let sum = 0;
    for (let j = start; j < end; j += 1) sum += input[j];
    out[i] = end > start ? sum / (end - start) : 0;
  }
  return out;
};

export type Transcriber = (wav: Blob, lang: SttLang) => Promise<string>;

export class ServerWavProvider implements SpeechToTextProvider {
  readonly id = 'server-wav' as const;
  readonly label = 'Ghi âm và chép lời trên máy chủ';
  private stream: MediaStream | null = null;
  private ctx: AudioContext | null = null;
  private node: ScriptProcessorNode | null = null;
  private chunks: Float32Array[] = [];
  private state: SttState = 'idle';
  private cb: SttCallbacks | null = null;
  private opts: SttStartOptions | null = null;
  private clock = new ListenClock();

  constructor(private readonly transcriber: Transcriber, private readonly enabled: boolean) {}

  supported(): boolean {
    return (
      this.enabled &&
      typeof window !== 'undefined' &&
      !!navigator.mediaDevices?.getUserMedia &&
      typeof AudioContext !== 'undefined'
    );
  }

  private setState(state: SttState): void {
    this.state = state;
    this.cb?.onState(state);
  }

  private tick = (seconds: number): void => {
    this.cb?.onTick?.(seconds);
    if (this.opts && seconds >= this.opts.maxSeconds && this.state === 'listening') {
      this.cb?.onLimit?.(this.opts.maxSeconds);
      this.stop();
    }
  };

  private release(): void {
    this.node?.disconnect();
    this.node = null;
    this.stream?.getTracks().forEach((t) => t.stop());
    this.stream = null;
    void this.ctx?.close().catch(() => undefined);
    this.ctx = null;
    this.clock.hold();
  }

  async start(opts: SttStartOptions, cb: SttCallbacks): Promise<void> {
    this.abort();
    this.cb = cb;
    this.opts = opts;
    if (!this.supported()) {
      cb.onError('not-supported', STT_MESSAGES['not-supported']);
      return;
    }
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true },
      });
    } catch (err) {
      const name = err instanceof DOMException ? err.name : '';
      const code: SttErrorCode =
        name === 'NotAllowedError' || name === 'SecurityError'
          ? 'permission-denied'
          : name === 'NotFoundError' || name === 'OverconstrainedError'
            ? 'no-microphone'
            : 'unknown';
      cb.onError(code, STT_MESSAGES[code]);
      this.setState('idle');
      return;
    }
    this.ctx = new AudioContext();
    const source = this.ctx.createMediaStreamSource(this.stream);
    // ScriptProcessorNode is deprecated but supported everywhere and needs no
    // separate worklet file; the recording is short and capped.
    this.node = this.ctx.createScriptProcessor(4096, 1, 1);
    this.node.onaudioprocess = (e) => {
      if (this.state === 'listening') this.chunks.push(new Float32Array(e.inputBuffer.getChannelData(0)));
    };
    source.connect(this.node);
    this.node.connect(this.ctx.destination);
    this.chunks = [];
    this.clock.reset();
    this.setState('listening');
    this.clock.run(this.tick);
  }

  pause(): void {
    if (this.state !== 'listening') return;
    this.clock.hold();
    this.setState('paused');
  }

  resume(): void {
    if (this.state !== 'paused') return;
    this.setState('listening');
    this.clock.run(this.tick);
  }

  stop(): void {
    if (this.state !== 'listening' && this.state !== 'paused') return;
    const rate = this.ctx?.sampleRate ?? TARGET_RATE;
    const total = this.chunks.reduce((n, c) => n + c.length, 0);
    const merged = new Float32Array(total);
    let offset = 0;
    for (const c of this.chunks) {
      merged.set(c, offset);
      offset += c.length;
    }
    this.chunks = [];
    this.release();
    const lang = this.opts?.lang ?? 'vi-VN';
    const maxSamples = Math.floor((this.opts?.maxSeconds ?? 60) * TARGET_RATE);
    const samples = downsample(merged, rate).subarray(0, maxSamples);
    if (samples.length < TARGET_RATE * 0.3) {
      this.cb?.onError('no-speech', STT_MESSAGES['no-speech']);
      this.setState('idle');
      return;
    }
    this.setState('processing');
    const cb = this.cb;
    this.transcriber(encodeWav(samples, TARGET_RATE), lang)
      .then((text) => {
        if (this.state !== 'processing') return; // aborted meanwhile
        if (text.trim()) cb?.onFinal(text.trim());
        else cb?.onError('no-speech', STT_MESSAGES['no-speech']);
      })
      .catch((err: unknown) => {
        if (this.state !== 'processing') return;
        cb?.onError('server', err instanceof Error && err.message ? err.message : STT_MESSAGES.server);
      })
      .finally(() => {
        if (this.state === 'processing') this.setState('idle');
      });
  }

  abort(): void {
    this.chunks = [];
    this.release();
    this.clock.reset();
    if (this.state !== 'idle') this.setState('idle');
  }
}

/** Browser recognition first; the server recorder only when the backend enabled it. */
export const pickSttProvider = (serverEnabled: boolean, transcriber: Transcriber): SpeechToTextProvider | null => {
  const web = new WebSpeechProvider();
  if (web.supported()) return web;
  const server = new ServerWavProvider(transcriber, serverEnabled);
  return server.supported() ? server : null;
};

export const STT_LANGS: { value: SttLang; label: string }[] = [
  { value: 'vi-VN', label: 'Tiếng Việt' },
  { value: 'en-US', label: 'English' },
  { value: 'ko-KR', label: '한국어' },
];
