import type { MouthFrame, Vowel } from '../stage/types';
import { VOWEL_OPEN } from '../stage/kana';

export interface PlayCallbacks {
  onTick?: (progress: number, mouth: MouthFrame, level: number) => void;
  onEnd?: () => void;
}

interface WavPlayback {
  kind: 'wav';
  source: AudioBufferSourceNode;
  raf: number;
  onEnd?: () => void;
  finished: boolean;
}

interface StreamPlayback {
  kind: 'stream';
  sampleRate: number;
  sources: AudioBufferSourceNode[];
  /** Context time at which the next scheduled chunk should start. */
  nextTime: number;
  /** Context time when the first chunk was scheduled (null until first audio arrives). */
  startedAt: number | null;
  scheduledSec: number;
  chunks: number;
  inputEnded: boolean;
  finished: boolean;
  raf: number;
  vowels: Vowel[];
  estimateMs: number;
  onTick?: (progress: number, mouth: MouthFrame, level: number) => void;
  onEnd?: () => void;
}

type ActivePlayback = WavPlayback | StreamPlayback;

/** WebAudio voice playback with amplitude + vowel lip sync (full WAV or streamed PCM16 chunks). */
export class VoicePlayer {
  private ctx: AudioContext | null = null;
  private analyser: AnalyserNode | null = null;
  private active: ActivePlayback | null = null;

  private ensureContext(): AudioContext {
    if (!this.ctx) {
      const Ctor: typeof AudioContext = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      this.ctx = new Ctor();
      this.analyser = this.ctx.createAnalyser();
      this.analyser.fftSize = 512;
      this.analyser.smoothingTimeConstant = 0.3;
      this.analyser.connect(this.ctx.destination);
    }
    if (this.ctx.state === 'suspended') void this.ctx.resume();
    return this.ctx;
  }

  async decode(wav: ArrayBuffer): Promise<AudioBuffer> {
    const ctx = this.ensureContext();
    // decodeAudioData detaches the buffer; callers pass a fresh copy per line.
    return await ctx.decodeAudioData(wav.slice(0));
  }

  isPlaying(): boolean {
    return this.active !== null;
  }

  play(buffer: AudioBuffer, vowels: Vowel[], callbacks: PlayCallbacks = {}): void {
    this.stop(false);
    const ctx = this.ensureContext();
    const analyser = this.analyser!;
    const source = ctx.createBufferSource();
    source.buffer = buffer;
    source.connect(analyser);
    const startedAt = ctx.currentTime;
    const duration = Math.max(0.2, buffer.duration);
    const data = new Uint8Array(analyser.fftSize);

    const state: WavPlayback = { kind: 'wav', source, raf: 0, onEnd: callbacks.onEnd, finished: false };
    this.active = state;
    let smoothLevel = 0;

    const frame = () => {
      if (this.active !== state || state.finished) return;
      const elapsed = ctx.currentTime - startedAt;
      const progress = Math.max(0, Math.min(1, elapsed / duration));
      analyser.getByteTimeDomainData(data as Uint8Array<ArrayBuffer>);
      let sum = 0;
      for (let i = 0; i < data.length; i++) {
        const v = (data[i] - 128) / 128;
        sum += v * v;
      }
      const rms = Math.sqrt(sum / data.length);
      const level = Math.max(0, Math.min(1, rms * 7));
      smoothLevel = smoothLevel * 0.55 + level * 0.45;
      const vowel = vowels.length ? vowels[Math.min(vowels.length - 1, Math.floor(progress * vowels.length))] : null;
      const openness = vowel ? 0.7 + 0.35 * VOWEL_OPEN[vowel] : 0.9;
      const mouth: MouthFrame = { open: smoothLevel > 0.04 ? Math.min(1, smoothLevel * openness) : 0, vowel: smoothLevel > 0.04 ? vowel : null };
      callbacks.onTick?.(progress, mouth, smoothLevel);
      state.raf = requestAnimationFrame(frame);
    };
    state.raf = requestAnimationFrame(frame);
    source.onended = () => {
      if (state.finished) return;
      state.finished = true;
      if (this.active === state) this.active = null;
      cancelAnimationFrame(state.raf);
      callbacks.onTick?.(1, { open: 0, vowel: null }, 0);
      callbacks.onEnd?.();
    };
    source.start();
  }

  // ------------------------------------------------------------------ streaming
  /**
   * Starts a streaming line. Chunks are appended with pushStream() as they arrive from the
   * Core and scheduled back-to-back on the WebAudio timeline; endStream() marks the input
   * as complete. Nothing plays (and progress stays at 0) until the first chunk arrives.
   */
  startStream(sampleRate: number, vowels: Vowel[], estimateMs: number, callbacks: PlayCallbacks = {}): void {
    this.stop(false);
    const ctx = this.ensureContext();
    const analyser = this.analyser!;
    const data = new Uint8Array(analyser.fftSize);
    const state: StreamPlayback = {
      kind: 'stream',
      sampleRate: sampleRate > 0 ? sampleRate : 48000,
      sources: [],
      nextTime: 0,
      startedAt: null,
      scheduledSec: 0,
      chunks: 0,
      inputEnded: false,
      finished: false,
      raf: 0,
      vowels,
      estimateMs: Math.max(400, estimateMs),
      onTick: callbacks.onTick,
      onEnd: callbacks.onEnd,
    };
    this.active = state;
    let smoothLevel = 0;

    const finish = () => {
      if (state.finished) return;
      state.finished = true;
      if (this.active === state) this.active = null;
      cancelAnimationFrame(state.raf);
      for (const src of state.sources) {
        try {
          src.onended = null;
          src.disconnect();
        } catch {
          /* ignore */
        }
      }
      state.sources = [];
    };
    this.finishStream = finish;

    const frame = () => {
      if (this.active !== state || state.finished) return;
      const now = ctx.currentTime;
      const elapsedMs = state.startedAt !== null ? Math.max(0, (now - state.startedAt) * 1000) : 0;
      const totalMs = Math.max(state.estimateMs, state.scheduledSec * 1000);
      const progress = state.startedAt === null ? 0 : Math.max(0, Math.min(1, elapsedMs / totalMs));
      // Finish once the input is closed and every scheduled chunk has played out.
      if (state.inputEnded && now >= state.nextTime - 0.02) {
        smoothLevel = 0;
        state.onTick?.(1, { open: 0, vowel: null }, 0);
        finish();
        state.onEnd?.();
        return;
      }
      analyser.getByteTimeDomainData(data as Uint8Array<ArrayBuffer>);
      let sum = 0;
      for (let i = 0; i < data.length; i++) {
        const v = (data[i] - 128) / 128;
        sum += v * v;
      }
      const rms = Math.sqrt(sum / data.length);
      const level = Math.max(0, Math.min(1, rms * 7));
      smoothLevel = smoothLevel * 0.55 + level * 0.45;
      const vowel = state.vowels.length ? state.vowels[Math.min(state.vowels.length - 1, Math.floor(progress * state.vowels.length))] : null;
      const openness = vowel ? 0.7 + 0.35 * VOWEL_OPEN[vowel] : 0.9;
      const mouth: MouthFrame = { open: smoothLevel > 0.04 ? Math.min(1, smoothLevel * openness) : 0, vowel: smoothLevel > 0.04 ? vowel : null };
      state.onTick?.(progress, mouth, smoothLevel);
      state.raf = requestAnimationFrame(frame);
    };
    state.raf = requestAnimationFrame(frame);
  }

  private finishStream: (() => void) | null = null;

  /** Appends one PCM16 LE mono chunk to the active stream (no-op for other playback). */
  pushStream(pcm: ArrayBuffer): void {
    const state = this.active;
    if (!state || state.kind !== 'stream' || state.finished || state.inputEnded) return;
    if (pcm.byteLength < 2) return;
    const ctx = this.ensureContext();
    const analyser = this.analyser!;
    const samples = Math.floor(pcm.byteLength / 2);
    const view = new DataView(pcm);
    const buffer = ctx.createBuffer(1, samples, state.sampleRate);
    const channel = buffer.getChannelData(0);
    for (let i = 0; i < samples; i++) channel[i] = view.getInt16(i * 2, true) / 32768;
    const source = ctx.createBufferSource();
    source.buffer = buffer;
    source.connect(analyser);
    const now = ctx.currentTime;
    // Small lead so consecutive chunks join without clicks even if the network hiccups.
    let when = state.nextTime;
    if (when < now + 0.05) when = now + 0.05;
    if (state.startedAt === null) state.startedAt = when;
    state.nextTime = when + buffer.duration;
    state.scheduledSec += buffer.duration;
    state.chunks += 1;
    source.start(when);
    state.sources.push(source);
    // Drop references to already finished sources to keep memory bounded on long lines.
    if (state.sources.length > 24) state.sources = state.sources.slice(-16);
  }

  /** Signals end of the stream. `audioSeconds` (if known) sets the real timeline length for progress. */
  endStream(audioSeconds?: number): void {
    const state = this.active;
    if (!state || state.kind !== 'stream' || state.finished) return;
    if (typeof audioSeconds === 'number' && audioSeconds > 0) state.estimateMs = Math.max(200, audioSeconds * 1000);
    state.inputEnded = true;
    if (state.startedAt === null) {
      // No audio ever arrived: finish now so the controller can fall back to a timed bubble.
      const finish = this.finishStream;
      state.finished = true;
      if (this.active === state) this.active = null;
      cancelAnimationFrame(state.raf);
      finish?.();
      state.onEnd?.();
    }
  }

  stop(notify = false): void {
    const state = this.active;
    if (!state) return;
    state.finished = true;
    this.active = null;
    cancelAnimationFrame(state.raf);
    if (state.kind === 'wav') {
      try {
        state.source.onended = null;
        state.source.stop();
      } catch {
        /* already stopped */
      }
    } else {
      for (const src of state.sources) {
        try {
          src.onended = null;
          src.stop();
          src.disconnect();
        } catch {
          /* already stopped */
        }
      }
      state.sources = [];
    }
    if (notify) state.onEnd?.();
  }
}
