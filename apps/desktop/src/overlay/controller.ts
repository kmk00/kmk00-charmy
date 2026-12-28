import { CoreClient, type ConnectionStatus } from '../shared/coreClient';
import type { Companion, CoreState, Emotion, Health, LinePayload, ServerEvent, Snapshot } from '../shared/protocol';
import { normalizeEmotion, normalizeMotion } from '../shared/protocol';
import { MicRecorder } from './audio/recorder';
import { VoicePlayer } from './audio/player';
import { arrayBufferToBase64, base64ToArrayBuffer } from './audio/wav';
import { textToVowels } from './stage/kana';
import { Live2DStage } from './stage/live2d';
import { VrmStage } from './stage/vrm';
import type { HitZone, Stage, StageOptions } from './stage/types';

export interface BubbleState {
  text: string;
  progress: number;
  kind: 'line' | 'notice';
}

export interface OverlayUi {
  onSnapshot(snapshot: Snapshot): void;
  onHealth(health: Health): void;
  onConn(status: ConnectionStatus): void;
  onState(state: CoreState): void;
  onBubble(bubble: BubbleState | null): void;
  onNotice(text: string | null): void;
  onStageLoading(loading: boolean): void;
  onLog(message: string): void;
}

interface StreamItem {
  sampleRate: number;
  /** Chunks that arrived before this line became the active playback. */
  chunks: ArrayBuffer[];
  chunksTotal: number;
  ended: boolean;
  audioSeconds?: number;
  playing: boolean;
}

interface QueueItem {
  turnId: string;
  companionId: string;
  lineId: string;
  line: LinePayload;
  audio?: ArrayBuffer;
  stream?: StreamItem;
}

const EMOTION_SET = new Set<string>([
  'neutral',
  'happy',
  'teasing',
  'soft',
  'annoyed',
  'angry',
  'sad',
  'surprised',
  'shy',
  'thinking',
  'pout',
]);

/** Owns WS state, avatar stage, playback queue, microphone PTT and interaction logic for the overlay. */
export class OverlayController {
  readonly client = new CoreClient();
  private ui: OverlayUi;
  private container: HTMLElement | null = null;
  private stage: Stage | null = null;
  private canvas: HTMLCanvasElement | null = null;
  private player = new VoicePlayer();
  private recorder = new MicRecorder();
  /** Short pre-rendered backchannel clip (aizuchi) played outside the reply queue. */
  private aizuchi: HTMLAudioElement | null = null;

  private snapshot: Snapshot | null = null;
  private active: Companion | null = null;
  private activeId = '';
  private stageKey = '';
  private stageGeneration = 0;
  private coreState: CoreState = 'idle';

  private queue: QueueItem[] = [];
  private pending = new Map<string, QueueItem>();
  private playing: QueueItem | null = null;
  private currentTurnId: string | null = null;
  private endedTurns = new Set<string>();
  private hideTimer: number | null = null;
  private noticeTimer: number | null = null;

  private pttActive = false;
  private recorderStarting = false;
  private hotkeyRegistered = '';
  private dragging = false;
  private disposed = false;

  constructor(ui: OverlayUi) {
    this.ui = ui;
  }

  start(): void {
    this.client.onEvent((ev) => this.handleEvent(ev));
    this.client.onStatus((status) => this.ui.onConn(status));
    this.client.start();
  }

  attachContainer(el: HTMLElement | null): void {
    this.container = el;
    if (el && this.active) {
      const key = this.stageKey;
      this.stageKey = '';
      if (key) void this.loadStage(this.active);
    }
  }

  dispose(): void {
    this.disposed = true;
    this.recorder.cancel();
    this.stopAizuchi();
    this.player.stop(false);
    this.disposeStage();
    this.client.stop();
  }

  // ------------------------------------------------------------------ public helpers
  getStage(): Stage | null {
    return this.stage;
  }

  getActiveCompanion(): Companion | null {
    return this.active;
  }

  isDragging(): boolean {
    return this.dragging;
  }

  setDragging(value: boolean): void {
    this.dragging = value;
  }

  isPttActive(): boolean {
    return this.pttActive;
  }

  /** Forwards desktop context (idle time, active app) to the Core autonomy loop. */
  sendContext(ctx: { idleSeconds: number; activeApp: string | null; activeTitle: string | null; music?: unknown }): void {
    this.client.send('context.update', {
      idleSeconds: Math.max(0, Math.round(ctx.idleSeconds || 0)),
      activeApp: ctx.activeApp ?? null,
      activeTitle: ctx.activeTitle ?? null,
      music: ctx.music ?? null,
    });
  }

  lookAt(x: number, y: number): void {
    this.stage?.lookAt(x, y);
  }

  clearLookAt(): void {
    this.stage?.clearLookAt();
  }

  // ------------------------------------------------------------------ sending
  sendText(raw: string): void {
    const text = raw.trim();
    if (!text) return;
    this.beginUserTurn();
    this.setCoreState('thinking');
    this.client.send('user.text', { text });
  }

  interaction(kind: 'poke' | 'pat' | 'drag_start' | 'drag_end', zone?: HitZone): void {
    if (!this.active) return;
    this.client.send('interaction', { companionId: this.active.id, kind, zone });
  }

  async startPtt(): Promise<void> {
    if (this.pttActive || this.recorderStarting) return;
    this.pttActive = true;
    this.recorderStarting = true;
    this.beginUserTurn();
    this.setCoreState('listening');
    try {
      await this.recorder.start();
      this.recorderStarting = false;
      if (this.disposed) {
        this.recorder.cancel();
        return;
      }
      if (!this.pttActive) {
        // Released before the microphone finished starting.
        this.finishPtt();
      }
    } catch (err) {
      this.recorderStarting = false;
      this.pttActive = false;
      this.setCoreState('idle');
      this.showNotice('Nie mam dostępu do mikrofonu. Sprawdź urządzenie wejściowe w ustawieniach.', 5000);
      this.ui.onLog(`microphone error: ${String(err)}`);
    }
  }

  stopPtt(): void {
    if (!this.pttActive) return;
    this.pttActive = false;
    if (this.recorderStarting) return; // startPtt will finalize once the mic is ready
    this.finishPtt();
  }

  private finishPtt(): void {
    const result = this.recorder.stop();
    if (!result || result.durationMs < 250) {
      this.setCoreState('idle');
      return;
    }
    this.setCoreState('transcribing');
    this.client.send('ptt.audio', { audioBase64: arrayBufferToBase64(result.wav), mime: 'audio/wav' });
  }

  // ------------------------------------------------------------------ state helpers
  private setCoreState(state: CoreState): void {
    this.coreState = state;
    this.ui.onState(state);
    this.stage?.setState(state);
  }

  private showNotice(text: string, ms = 4200): void {
    this.ui.onNotice(text);
    if (this.noticeTimer) window.clearTimeout(this.noticeTimer);
    this.noticeTimer = window.setTimeout(() => {
      this.ui.onNotice(null);
    }, ms);
  }

  private beginUserTurn(): void {
    // Barge-in: stop anything the companion is currently saying and clear pending lines.
    if (this.playing || this.queue.length || this.pending.size) {
      this.player.stop(false);
      this.stage?.setMouth({ open: 0, vowel: null });
    }
    this.playing = null;
    this.queue = [];
    this.pending.clear();
    this.currentTurnId = null;
    this.cancelHide();
    this.ui.onBubble(null);
  }

  private cancelHide(): void {
    if (this.hideTimer) {
      window.clearTimeout(this.hideTimer);
      this.hideTimer = null;
    }
  }

  private scheduleHide(ms: number): void {
    this.cancelHide();
    this.hideTimer = window.setTimeout(() => {
      if (!this.playing && this.queue.length === 0 && this.stateIsIdleish()) this.ui.onBubble(null);
    }, ms);
  }

  private stateIsIdleish(): boolean {
    return this.coreState === 'idle' || this.coreState === 'speaking';
  }

  // ------------------------------------------------------------------ aizuchi (M2-06)
  private stopAizuchi(): void {
    const audio = this.aizuchi;
    if (!audio) return;
    this.aizuchi = null;
    try {
      audio.onended = null;
      audio.onerror = null;
      audio.pause();
      audio.src = '';
    } catch {
      /* ignore */
    }
  }

  /**
   * Plays a short pre-rendered Japanese backchannel (うん / へえ / そうなの？) immediately
   * when the core announces a new user turn — no LLM/TTS wait. Skipped while the companion
   * is still speaking; stopped as soon as the real reply starts.
   */
  private playAizuchi(payload: any): void {
    if (!this.active || (payload?.companionId && payload.companionId !== this.active.id)) return;
    if (this.playing || this.queue.length > 0 || this.pending.size > 0) return;
    const b64 = typeof payload?.dataBase64 === 'string' ? payload.dataBase64 : '';
    if (!b64) return;
    const mime = typeof payload?.mime === 'string' && payload.mime ? payload.mime : 'audio/wav';
    this.stopAizuchi();
    const audio = new Audio(`data:${mime};base64,${b64}`);
    audio.volume = 0.9;
    this.aizuchi = audio;
    audio.onended = () => {
      if (this.aizuchi === audio) this.aizuchi = null;
    };
    audio.onerror = () => {
      if (this.aizuchi === audio) this.aizuchi = null;
      this.ui.onLog('aizuchi audio error');
    };
    void audio.play()
      .then(() => this.ui.onLog(`aizuchi play ${String(payload?.id ?? '?')} (${Number(payload?.durationMs ?? 0)} ms)`))
      .catch((err) => {
        if (this.aizuchi === audio) this.aizuchi = null;
        // The reply may start before the backchannel ends; stopAizuchi() pauses it on purpose.
        if (err && (err as { name?: string }).name === 'AbortError') return;
        this.ui.onLog(`aizuchi play failed: ${String(err)}`);
      });
  }

  // ------------------------------------------------------------------ websocket events
  private handleEvent(ev: ServerEvent): void {
    const { type, payload } = ev;
    switch (type) {
      case 'init': {
        if (payload?.health) this.ui.onHealth(payload.health as Health);
        if (payload?.snapshot) this.applySnapshot(payload.snapshot as Snapshot);
        break;
      }
      case 'snapshot':
        this.applySnapshot(payload as Snapshot);
        break;
      case 'state': {
        if (this.active && payload?.companionId && payload.companionId !== this.active.id) break;
        const st = payload?.state as CoreState;
        if (['idle', 'listening', 'transcribing', 'thinking', 'speaking'].includes(st)) {
          this.setCoreState(st);
          if (st === 'idle' && !this.playing && this.queue.length === 0) {
            // Nothing pending: make sure the bubble does not linger forever.
            if (this.pending.size === 0) this.scheduleHide(1200);
          }
        }
        break;
      }
      case 'utterance.line': {
        const p = payload as LinePayload;
        if (this.active && p.companionId && p.companionId !== this.active.id) break;
        if (!this.currentTurnId || p.turnId !== this.currentTurnId) {
          // A new turn started without an explicit user input (greeting, reaction, autonomy).
          this.beginUserTurn();
          this.currentTurnId = p.turnId;
        }
        this.endedTurns.delete(p.turnId);
        const line: LinePayload = {
          ...p,
          emotion: normalizeEmotion(p.emotion) as Emotion,
          motion: normalizeMotion(p.motion) ?? undefined,
          intensity: typeof p.intensity === 'number' ? Math.max(0, Math.min(1, p.intensity)) : 0.5,
          gloss: typeof p.gloss === 'string' ? p.gloss : '',
          ja: typeof p.ja === 'string' ? p.ja : '',
        };
        this.pending.set(p.lineId, { turnId: p.turnId, companionId: p.companionId, lineId: p.lineId, line });
        break;
      }
      case 'audio.line': {
        const item = this.pending.get(payload?.lineId);
        if (!item) break;
        this.pending.delete(payload.lineId);
        try {
          item.audio = base64ToArrayBuffer(String(payload.dataBase64 || ''));
        } catch (err) {
          this.ui.onLog(`bad audio payload: ${String(err)}`);
        }
        this.enqueue(item);
        break;
      }
      case 'audio.none': {
        const item = this.pending.get(payload?.lineId);
        if (!item) break;
        this.pending.delete(payload.lineId);
        this.enqueue(item);
        break;
      }
      // Streaming TTS (VoxCPM2): the line starts playing on the first PCM chunk, so the
      // bubble + voice appear as soon as audio is synthesized instead of after the whole WAV.
      case 'audio.stream.start': {
        const item = this.pending.get(payload?.lineId);
        if (!item) break;
        const sr = Number(payload?.sampleRate);
        item.stream = {
          sampleRate: sr > 0 ? sr : 48000,
          chunks: [],
          chunksTotal: 0,
          ended: false,
          playing: false,
        };
        break;
      }
      case 'audio.stream.chunk': {
        const lineId = payload?.lineId as string;
        let item = this.pending.get(lineId);
        const fromPending = Boolean(item);
        if (!item) item = this.findQueued(lineId);
        if (!item || !item.stream) break;
        let buf: ArrayBuffer;
        try {
          buf = base64ToArrayBuffer(String(payload?.dataBase64 || ''));
        } catch (err) {
          this.ui.onLog(`bad stream chunk: ${String(err)}`);
          break;
        }
        if (buf.byteLength < 2) break;
        item.stream.chunksTotal += buf.byteLength;
        if (fromPending) {
          this.pending.delete(lineId);
          item.stream.chunks.push(buf);
          this.enqueue(item);
        } else if (item.stream.playing && this.playing === item) {
          this.player.pushStream(buf);
        } else {
          item.stream.chunks.push(buf);
        }
        break;
      }
      case 'audio.stream.end': {
        const lineId = payload?.lineId as string;
        const item = this.pending.get(lineId) ?? this.findQueued(lineId);
        if (!item || !item.stream) break;
        item.stream.ended = true;
        const seconds = Number(payload?.audioSeconds);
        if (seconds > 0) item.stream.audioSeconds = seconds;
        if (this.pending.get(lineId) === item) {
          // Stream finished without a single audio chunk: show the text bubble anyway.
          this.pending.delete(lineId);
          this.enqueue(item);
        } else if (item.stream.playing && this.playing === item) {
          this.player.endStream(item.stream.audioSeconds);
        }
        break;
      }
      case 'audio.stream.error': {
        const lineId = payload?.lineId as string;
        const item = this.pending.get(lineId) ?? this.findQueued(lineId);
        if (!item) break;
        if (item.stream) item.stream.ended = true;
        if (this.pending.get(lineId) === item) {
          this.pending.delete(lineId);
          this.enqueue(item);
        } else if (this.playing === item) {
          const text = (item.line.gloss || item.line.ja || '').trim();
          if (!item.stream || item.stream.chunksTotal === 0) {
            this.player.stop(false);
            this.stage?.setMouth({ open: 0, vowel: null });
            this.simulateLine(item, text);
          } else {
            this.player.endStream(item.stream.audioSeconds);
          }
        }
        break;
      }
      case 'utterance.end': {
        const turnId = payload?.turnId as string;
        if (!turnId) break;
        this.endedTurns.add(turnId);
        if (turnId === this.currentTurnId && this.pending.size === 0 && this.queue.length === 0 && !this.playing) {
          this.scheduleHide(1300);
        }
        break;
      }
      case 'aizuchi': {
        this.playAizuchi(payload);
        break;
      }
      case 'expression': {
        if (this.active && payload?.companionId && payload.companionId !== this.active.id) break;
        this.stage?.setEmotion(normalizeEmotion(payload?.emotion), Number(payload?.intensity ?? 0.5));
        if (payload?.motion) this.stage?.playMotion(normalizeMotion(payload.motion));
        break;
      }
      case 'error': {
        const message = String(payload?.message || 'Nieznany błąd');
        const hint = payload?.hint ? ` ${payload.hint}` : '';
        this.showNotice(`${message}${hint}`, 5500);
        this.ui.onLog(`core error: ${payload?.code} ${message}`);
        break;
      }
      case 'toast': {
        if (payload?.message) this.showNotice(String(payload.message), 3800);
        break;
      }
      case 'tts.test.result': {
        if (payload && payload.ok === false) this.showNotice(`Test głosu nie powiódł się: ${payload.detail || 'błąd TTS'}`, 5000);
        break;
      }
      case 'llm.test.result': {
        if (payload && payload.ok === false) this.showNotice(`Test mózgu nie powiódł się: ${payload.detail || 'błąd LLM'}`, 5000);
        break;
      }
      default:
        break;
    }
  }

  private applySnapshot(snap: Snapshot): void {
    if (!snap || !Array.isArray(snap.companions)) return;
    this.snapshot = snap;
    this.ui.onSnapshot(snap);

    const hotkey = snap.settings?.pttHotkey || 'F9';
    if (hotkey !== this.hotkeyRegistered) {
      this.hotkeyRegistered = hotkey;
      window.charmy.registerPtt(hotkey);
    }

    const active = snap.companions.find((c) => c.id === snap.activeCompanionId) ?? snap.companions[0] ?? null;
    if (!active) return;
    const key = `${active.id}|${active.avatar.type}|${active.avatar.model}`;
    this.active = active;
    this.activeId = active.id;
    if (key !== this.stageKey) {
      this.stageKey = key;
      void this.loadStage(active);
    }
  }

  // ------------------------------------------------------------------ stage lifecycle
  private disposeStage(): void {
    if (this.stage) {
      try {
        this.stage.dispose();
      } catch {
        /* ignore */
      }
      this.stage = null;
    }
    if (this.canvas) {
      this.canvas.remove();
      this.canvas = null;
    }
  }

  private async loadStage(companion: Companion): Promise<void> {
    const generation = ++this.stageGeneration;
    this.cancelHide();
    this.stopAizuchi();
    this.player.stop(false);
    this.playing = null;
    this.queue = [];
    this.pending.clear();
    this.currentTurnId = null;
    this.endedTurns.clear();
    this.ui.onBubble(null);
    this.setCoreState('idle');
    this.disposeStage();

    const container = this.container;
    if (!container) return;

    this.ui.onStageLoading(true);
    const canvas = document.createElement('canvas');
    canvas.className = 'stage-canvas';
    canvas.style.width = '100%';
    canvas.style.height = '100%';
    canvas.style.display = 'block';
    container.appendChild(canvas);
    this.canvas = canvas;

    const options: StageOptions = {
      canvas,
      width: container.clientWidth || 560,
      height: container.clientHeight || 760,
      scale: companion.avatar?.scale || 1,
      onLog: (msg) => this.ui.onLog(`[${companion.avatar.type}] ${msg}`),
    };
    const stage: Stage = companion.avatar.type === 'vrm' ? new VrmStage(options) : new Live2DStage(options);
    this.stage = stage;
    try {
      await stage.load();
      if (generation !== this.stageGeneration || this.disposed) {
        stage.dispose();
        canvas.remove();
        if (this.canvas === canvas) this.canvas = null;
        return;
      }
      stage.setState(this.coreState);
      this.ui.onStageLoading(false);
      this.client.send('stage.ready', {
        companionId: companion.id,
        renderer: companion.avatar.type,
        model: companion.avatar.model,
      });
    } catch (err) {
      if (generation !== this.stageGeneration) return;
      this.ui.onStageLoading(false);
      this.ui.onLog(`stage load failed: ${String(err)}`);
      this.showNotice(`Nie udało się wczytać awatara (${companion.avatar.type}/${companion.avatar.model}).`, 5500);
    }
  }

  // ------------------------------------------------------------------ playback queue
  private findQueued(lineId: string): QueueItem | undefined {
    if (this.playing && this.playing.lineId === lineId) return this.playing;
    return this.queue.find((q) => q.lineId === lineId);
  }

  private enqueue(item: QueueItem): void {
    if (item.turnId !== this.currentTurnId) return;
    this.queue.push(item);
    if (!this.playing) this.playNext();
  }

  private playNext(): void {
    const item = this.queue.shift();
    if (!item) return;
    if (item.turnId !== this.currentTurnId) {
      this.playNext();
      return;
    }
    this.cancelHide();
    this.playing = item;
    this.stopAizuchi();
    const line = item.line;
    this.stage?.setEmotion(line.emotion, line.intensity);
    if (line.motion) this.stage?.playMotion(line.motion);
    const text = (line.gloss || line.ja || '').trim();
    if (!text) {
      this.finishLine(item);
      return;
    }
    this.ui.onBubble({ text, progress: 0, kind: 'line' });

    if (item.stream) {
      const st = item.stream;
      if (st.chunksTotal === 0 && st.ended) {
        this.simulateLine(item, text);
        return;
      }
      const vowels = textToVowels(line.ja || '');
      const estimateMs = st.audioSeconds ? st.audioSeconds * 1000 : Math.max(1200, text.length * 180);
      st.playing = true;
      this.player.startStream(st.sampleRate, vowels, estimateMs, {
        onTick: (progress, mouth) => {
          if (this.playing !== item) return;
          this.stage?.setMouth(mouth);
          this.ui.onBubble({ text, progress, kind: 'line' });
        },
        onEnd: () => {
          if (this.playing === item) {
            st.playing = false;
            this.finishLine(item);
          }
        },
      });
      for (const chunk of st.chunks.splice(0)) this.player.pushStream(chunk);
      if (st.ended) this.player.endStream(st.audioSeconds);
      return;
    }

    if (item.audio && item.audio.byteLength > 44) {
      this.player
        .decode(item.audio)
        .then((buffer) => {
          if (this.playing !== item) return;
          const vowels = textToVowels(line.ja || '');
          this.player.play(buffer, vowels, {
            onTick: (progress, mouth) => {
              if (this.playing !== item) return;
              this.stage?.setMouth(mouth);
              this.ui.onBubble({ text, progress, kind: 'line' });
            },
            onEnd: () => {
              if (this.playing === item) this.finishLine(item);
            },
          });
        })
        .catch((err) => {
          this.ui.onLog(`audio decode failed: ${String(err)}`);
          if (this.playing === item) this.simulateLine(item, text);
        });
    } else {
      this.simulateLine(item, text);
    }
  }

  /** Shown when TTS is unavailable: reveal the bubble text over an estimated reading time. */
  private simulateLine(item: QueueItem, text: string): void {
    const duration = Math.max(1700, Math.min(5200, text.length * 48));
    const started = performance.now();
    const tick = () => {
      if (this.playing !== item) return;
      const progress = Math.min(1, (performance.now() - started) / duration);
      this.ui.onBubble({ text, progress, kind: 'line' });
      if (progress < 1) requestAnimationFrame(tick);
      else this.finishLine(item);
    };
    requestAnimationFrame(tick);
  }

  private finishLine(item: QueueItem): void {
    if (this.playing !== item) return;
    this.stage?.setMouth({ open: 0, vowel: null });
    this.playing = null;
    if (this.queue.length > 0) {
      this.playNext();
      return;
    }
    if (this.endedTurns.has(item.turnId) && this.pending.size === 0) {
      this.scheduleHide(1600);
    }
  }
}
