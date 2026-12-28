import type { MouthFrame, Vowel } from '../stage/types';
import { VOWEL_OPEN } from '../stage/kana';

export interface PlayCallbacks {
  onTick?: (progress: number, mouth: MouthFrame, level: number) => void;
  onEnd?: () => void;
}

interface ActivePlayback {
  source: AudioBufferSourceNode;
  raf: number;
  onEnd?: () => void;
  finished: boolean;
}

/** WebAudio voice playback with amplitude + vowel lip sync. */
export class VoicePlayer {
  private ctx: AudioContext | null = null;
  private analyser: AnalyserNode | null = null;
  private active: ActivePlayback | null = null;
  private data: Uint8Array<ArrayBuffer> | null = null;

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
    this.data = data;

    const state: ActivePlayback = { source, raf: 0, onEnd: callbacks.onEnd, finished: false };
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

  stop(notify = false): void {
    const state = this.active;
    if (!state) return;
    state.finished = true;
    this.active = null;
    cancelAnimationFrame(state.raf);
    try {
      state.source.onended = null;
      state.source.stop();
    } catch {
      /* already stopped */
    }
    if (notify) state.onEnd?.();
  }
}
