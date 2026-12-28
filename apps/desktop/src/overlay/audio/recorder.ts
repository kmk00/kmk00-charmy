import { downsample, encodeWav } from './wav';

/** Records mono microphone audio into a 16 kHz PCM16 WAV for the Core ASR worker. */
export class MicRecorder {
  private stream: MediaStream | null = null;
  private ctx: AudioContext | null = null;
  private source: MediaStreamAudioSourceNode | null = null;
  private processor: ScriptProcessorNode | null = null;
  private gain: GainNode | null = null;
  private chunks: Float32Array[] = [];
  private capturing = false;
  private sampleRate = 16000;

  get active(): boolean {
    return this.capturing;
  }

  async start(): Promise<void> {
    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    });
    const Ctor: typeof AudioContext = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    this.ctx = new Ctor();
    this.sampleRate = this.ctx.sampleRate;
    await this.ctx.resume();
    this.source = this.ctx.createMediaStreamSource(this.stream);
    this.processor = this.ctx.createScriptProcessor(4096, 1, 1);
    this.gain = this.ctx.createGain();
    this.gain.gain.value = 0; // avoid feedback: process but stay silent
    this.chunks = [];
    this.processor.onaudioprocess = (event) => {
      if (!this.capturing) return;
      const data = event.inputBuffer.getChannelData(0);
      this.chunks.push(new Float32Array(data));
    };
    this.source.connect(this.processor);
    this.processor.connect(this.gain);
    this.gain.connect(this.ctx.destination);
    this.capturing = true;
  }

  /** Stops recording and returns a 16 kHz mono WAV, or null if nothing was captured. */
  stop(): { wav: ArrayBuffer; durationMs: number } | null {
    if (!this.capturing) return null;
    this.capturing = false;
    const total = this.chunks.reduce((acc, c) => acc + c.length, 0);
    const merged = new Float32Array(total);
    let offset = 0;
    for (const chunk of this.chunks) {
      merged.set(chunk, offset);
      offset += chunk.length;
    }
    const durationMs = Math.round((total / this.sampleRate) * 1000);
    const down = downsample(merged, this.sampleRate, 16000);
    this.cleanup();
    if (total === 0) return null;
    return { wav: encodeWav(down, 16000), durationMs };
  }

  cancel(): void {
    this.capturing = false;
    this.cleanup();
  }

  private cleanup(): void {
    try {
      this.processor?.disconnect();
      this.source?.disconnect();
      this.gain?.disconnect();
      this.stream?.getTracks().forEach((track) => track.stop());
      void this.ctx?.close();
    } catch {
      /* ignore */
    }
    this.processor = null;
    this.source = null;
    this.gain = null;
    this.stream = null;
    this.ctx = null;
    this.chunks = [];
  }
}
