import * as PIXI from 'pixi.js';
import { Live2DModel } from 'pixi-live2d-display/cubism4';
import type { Emotion } from '../../shared/protocol';
import { VOWEL_OPEN } from './kana';
import type { HitZone, MouthFrame, Stage, StageOptions, StageState } from './types';
import { resolveAvatarAsset } from './types';

type ParamMap = Record<string, number>;

const NEUTRAL: ParamMap = {
  ParamBrowLY: 0,
  ParamBrowRY: 0,
  ParamBrowLAngle: 0,
  ParamBrowRAngle: 0,
  ParamBrowLForm: 0,
  ParamBrowRForm: 0,
  ParamEyeLSmile: 0.15,
  ParamEyeRSmile: 0.15,
  ParamMouthForm: 0.1,
  ParamCheek: 0.05,
  ParamEyeBallX: 0,
  ParamEyeBallY: 0,
};

const MOODS: Record<Emotion, ParamMap> = {
  neutral: {},
  happy: { ParamEyeLSmile: 0.9, ParamEyeRSmile: 0.9, ParamMouthForm: 0.85, ParamBrowLY: 0.35, ParamBrowRY: 0.35, ParamBrowLAngle: 0.1, ParamBrowRAngle: 0.1, ParamCheek: 0.45, ParamEyeBallY: 0.05 },
  teasing: { ParamEyeLSmile: 0.55, ParamEyeRSmile: 0.8, ParamMouthForm: 0.6, ParamBrowLY: 0.25, ParamBrowRY: 0.05, ParamBrowLAngle: 0.4, ParamBrowRAngle: -0.1, ParamCheek: 0.3 },
  soft: { ParamEyeLSmile: 0.4, ParamEyeRSmile: 0.4, ParamMouthForm: 0.4, ParamBrowLY: 0.25, ParamBrowRY: 0.25, ParamBrowLAngle: 0.3, ParamBrowRAngle: 0.3, ParamCheek: 0.35 },
  annoyed: { ParamEyeLSmile: 0, ParamEyeRSmile: 0, ParamMouthForm: -0.55, ParamBrowLAngle: -0.7, ParamBrowRAngle: -0.7, ParamBrowLForm: 0.6, ParamBrowRForm: 0.6, ParamBrowLY: -0.25, ParamBrowRY: -0.25, ParamCheek: 0 },
  angry: { ParamEyeLSmile: 0, ParamEyeRSmile: 0, ParamMouthForm: -0.9, ParamBrowLAngle: -0.95, ParamBrowRAngle: -0.95, ParamBrowLForm: 0.9, ParamBrowRForm: 0.9, ParamBrowLY: -0.4, ParamBrowRY: -0.4, ParamCheek: 0.1 },
  sad: { ParamEyeLSmile: 0.05, ParamEyeRSmile: 0.05, ParamMouthForm: -0.55, ParamBrowLAngle: 0.65, ParamBrowRAngle: 0.65, ParamBrowLY: -0.5, ParamBrowRY: -0.5, ParamBrowLForm: 0.1, ParamBrowRForm: 0.1, ParamEyeBallY: -0.25, ParamCheek: 0 },
  surprised: { ParamEyeLSmile: 0.1, ParamEyeRSmile: 0.1, ParamMouthForm: 0.1, ParamBrowLY: 0.95, ParamBrowRY: 0.95, ParamBrowLAngle: 0.2, ParamBrowRAngle: 0.2, ParamCheek: 0.1 },
  shy: { ParamEyeLSmile: 0.2, ParamEyeRSmile: 0.2, ParamMouthForm: 0.15, ParamBrowLY: 0.1, ParamBrowRY: 0.1, ParamBrowLAngle: 0.35, ParamBrowRAngle: 0.35, ParamCheek: 0.95, ParamEyeBallX: -0.35, ParamEyeBallY: -0.2 },
  thinking: { ParamEyeLSmile: 0.05, ParamEyeRSmile: 0.15, ParamMouthForm: -0.2, ParamBrowLY: -0.15, ParamBrowRY: 0.25, ParamBrowLAngle: 0.3, ParamBrowRAngle: -0.2, ParamEyeBallX: 0.5, ParamEyeBallY: 0.45, ParamCheek: 0 },
  pout: { ParamEyeLSmile: 0, ParamEyeRSmile: 0, ParamMouthForm: -0.75, ParamBrowLAngle: -0.35, ParamBrowRAngle: -0.35, ParamBrowLY: -0.1, ParamBrowRY: -0.1, ParamCheek: 0.55, ParamEyeBallX: 0.15, ParamEyeBallY: -0.1 },
};

const VOWEL_FORM: Record<string, number> = { a: 0, i: 0.55, u: -0.6, e: 0.25, o: -0.35 };

const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v));
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

function moodTarget(emotion: Emotion, intensity: number): ParamMap {
  const factor = clamp(intensity, 0.15, 1);
  const mood = MOODS[emotion] ?? {};
  const out: ParamMap = {};
  const keys = new Set([...Object.keys(NEUTRAL), ...Object.keys(mood)]);
  for (const key of keys) {
    const base = NEUTRAL[key] ?? 0;
    const target = mood[key];
    out[key] = target === undefined ? base : base + (target - base) * factor;
  }
  return out;
}

/**
 * Live2D stage (Cubism 4 via pixi-live2d-display).
 * Expressions, lip sync, blinking, look-at and small procedural motions are
 * driven by overriding Cubism parameters right before the model update.
 */
export class Live2DStage implements Stage {
  readonly kind = 'live2d' as const;
  readonly model: string;
  private canvas: HTMLCanvasElement;
  private app: PIXI.Application | null = null;
  private l2d: Live2DModel | null = null;
  private core: any = null;
  private width: number;
  private height: number;
  private scalePref: number;
  private disposed = false;
  private loaded = false;
  private raf = 0;
  private lastTime = 0;
  private log: (msg: string) => void;

  // parameters
  private current = new Map<string, number>();
  private target = new Map<string, number>();
  private validParams = new Map<string, boolean>();
  private emotion: Emotion = 'neutral';
  private intensity = 0.5;

  // mouth / blink / look / motion
  private mouth: MouthFrame = { open: 0, vowel: null };
  private blink = 1;
  private nextBlinkAt = 0;
  private blinkStart = -1;
  private lookTarget = { x: 0, y: 0 };
  private look = { x: 0, y: 0 };
  private state: StageState = 'idle';
  private motion: { name: string; start: number; dur: number } | null = null;

  constructor(private options: StageOptions) {
    this.canvas = options.canvas;
    this.width = options.width;
    this.height = options.height;
    this.scalePref = options.scale || 1;
    this.log = options.onLog ?? (() => undefined);
    this.model = 'haru';
    this.applyMood('neutral', 0.4);
  }

  async load(): Promise<void> {
    if (!(window as unknown as { Live2DCubismCore?: unknown }).Live2DCubismCore) {
      throw new Error('Live2D Cubism Core nie został załadowany');
    }
    const app = new PIXI.Application({
      view: this.canvas,
      width: this.width,
      height: this.height,
      backgroundAlpha: 0,
      antialias: true,
      autoStart: false,
      autoDensity: true,
      resolution: Math.min(window.devicePixelRatio || 1, 2),
      preserveDrawingBuffer: true,
      powerPreference: 'high-performance',
    });
    this.app = app;

    const url = resolveAvatarAsset('live2d', this.model);
    const model = await Live2DModel.from(url, { autoUpdate: false, autoInteract: false });
    if (this.disposed) {
      model.destroy();
      return;
    }
    this.l2d = model as unknown as Live2DModel;
    const mm: any = {
      model: this.l2d,
      internal: (this.l2d as any).internalModel,
    };
    this.core = mm.internal.coreModel;

    const local = (this.l2d as any).getLocalBounds();
    const srcW = Math.max(1, local.width);
    const srcH = Math.max(1, local.height);
    const fit = Math.min((this.width - 16) / srcW, (this.height - 8) / srcH);
    const s = fit * this.scalePref;
    this.l2d.scale.set(s);
    (this.l2d as any).anchor.set(0.5, 1.0);
    (this.l2d as any).x = this.width / 2;
    (this.l2d as any).y = this.height - 2;
    app.stage.addChild(this.l2d as unknown as PIXI.DisplayObject);

    mm.internal.on('beforeModelUpdate', () => this.applyParams());

    // Idle motion is started automatically by pixi-live2d-display as soon as
    // the previous motion finishes; starting it manually as well makes two
    // motions fight over body-part opacities (ghost arms on Haru).

    this.current = new Map(Object.entries(moodTarget('neutral', 0.4)));
    this.nextBlinkAt = performance.now() / 1000 + 2 + Math.random() * 2;
    this.loaded = true;
    this.lastTime = performance.now();
    const loop = (t: number) => {
      if (this.disposed) return;
      try {
        this.tick(t);
      } catch (err) {
        this.log(`live2d tick error: ${String(err)}`);
      }
      this.raf = requestAnimationFrame(loop);
    };
    this.raf = requestAnimationFrame(loop);
    this.log(`live2d loaded (${Math.round(srcW)}x${Math.round(srcH)}, scale ${s.toFixed(3)})`);
  }

  isLoaded(): boolean {
    return this.loaded;
  }

  setEmotion(emotion: Emotion, intensity: number): void {
    this.applyMood(emotion, intensity);
  }

  private applyMood(emotion: Emotion, intensity: number): void {
    this.emotion = emotion;
    this.intensity = clamp(intensity || 0.5, 0.1, 1);
    const targets = moodTarget(emotion, this.intensity);
    this.target = new Map(Object.entries(targets));
  }

  setState(state: StageState): void {
    this.state = state;
    if (state === 'thinking' && this.emotion === 'neutral') {
      // subtle attentive pose while the model is thinking
    }
  }

  playMotion(motion: string | null | undefined): void {
    if (!motion) return;
    const durations: Record<string, number> = {
      greet: 1.2,
      nod: 0.9,
      shake: 0.85,
      laugh: 1.0,
      tease: 1.2,
      turn_away: 1.4,
      pout: 1.2,
      think: 1.5,
    };
    const dur = durations[motion];
    if (!dur) return;
    this.motion = { name: motion, start: performance.now() / 1000, dur };
  }

  setMouth(frame: MouthFrame): void {
    this.mouth = frame;
  }

  lookAt(x: number, y: number): void {
    this.lookTarget.x = clamp(x, -1, 1);
    this.lookTarget.y = clamp(y, -1, 1);
  }

  clearLookAt(): void {
    this.lookTarget.x = 0;
    this.lookTarget.y = 0;
  }

  private hasParam(id: string): boolean {
    let ok = this.validParams.get(id);
    if (ok === undefined) {
      try {
        ok = typeof this.core?.getParameterIndex === 'function' ? this.core.getParameterIndex(id) >= 0 : false;
      } catch {
        ok = false;
      }
      this.validParams.set(id, ok);
    }
    return ok;
  }

  private setParam(id: string, value: number): void {
    if (!this.hasParam(id)) return;
    try {
      this.core.setParameterValueById(id, value);
    } catch {
      /* ignore */
    }
  }

  private addParam(id: string, value: number): void {
    if (!this.hasParam(id)) return;
    try {
      this.core.addParameterValueById(id, value);
    } catch {
      /* ignore */
    }
  }

  private getParam(id: string): number {
    try {
      return this.hasParam(id) ? this.core.getParameterValueById(id) : 0;
    } catch {
      return 0;
    }
  }

  private applyParams(): void {
    // 1. Mood parameters
    for (const [id, value] of this.current) this.setParam(id, value);

    // 2. Look-at & procedural motion offsets
    const now = performance.now() / 1000;
    let offX = 0;
    let offY = 0;
    let offZ = 0;
    let bodyX = 0;
    let extraEyeX = 0;
    if (this.motion) {
      const p = clamp((now - this.motion.start) / this.motion.dur, 0, 1);
      const env = Math.sin(Math.PI * p);
      switch (this.motion.name) {
        case 'greet':
          offY = -9 * Math.sin(Math.PI * 2 * p);
          offZ = 4 * env;
          break;
        case 'nod':
          offY = -11 * Math.sin(Math.PI * 2 * p);
          break;
        case 'shake':
          offX = 13 * Math.sin(Math.PI * 2 * p) * (1 - p * 0.25);
          break;
        case 'laugh':
          offY = -3 + 4 * Math.sin(Math.PI * 4 * p);
          offZ = 3 * Math.sin(Math.PI * 4 * p);
          break;
        case 'tease':
          offZ = 6 * env;
          offX = 4 * env;
          break;
        case 'turn_away':
          offX = -16 * env;
          bodyX = -8 * env;
          extraEyeX = -0.6 * env;
          break;
        case 'pout':
          offZ = 5 * env;
          offY = -3 * env;
          break;
        case 'think':
          offZ = 4 * env;
          offY = 4 * env;
          break;
      }
      if (p >= 1) this.motion = null;
    }
    this.addParam('ParamAngleX', this.look.x * 7 + offX);
    this.addParam('ParamAngleY', this.look.y * 5 + offY);
    this.addParam('ParamAngleZ', offZ);
    this.addParam('ParamBodyAngleX', bodyX + this.look.x * 2.5);
    this.addParam('ParamEyeBallX', this.look.x * 0.35 + extraEyeX);
    this.addParam('ParamEyeBallY', this.look.y * 0.3);

    // 3. Lip sync
    const open = clamp(this.mouth.open, 0, 1);
    this.setParam('ParamMouthOpenY', open);
    const baseForm = this.current.get('ParamMouthForm') ?? 0;
    const vf = this.mouth.vowel ? VOWEL_FORM[this.mouth.vowel] ?? 0 : 0;
    this.setParam('ParamMouthForm', clamp(baseForm * (1 - 0.3 * open) + vf * open * 0.8, -1.5, 1.5));

    // 4. Blink multiplies whatever eye openness motion/expressions produced
    if (this.blink < 0.999) {
      this.setParam('ParamEyeLOpen', this.getParam('ParamEyeLOpen') * this.blink);
      this.setParam('ParamEyeROpen', this.getParam('ParamEyeROpen') * this.blink);
    }
  }

  private tick(nowMs: number): void {
    const dt = Math.min(0.05, Math.max(0.001, (nowMs - this.lastTime) / 1000));
    this.lastTime = nowMs;
    const now = nowMs / 1000;
    if (!this.l2d) return;

    // Smooth mood parameters
    const k = 1 - Math.exp(-dt * 9);
    for (const [id, targetValue] of this.target) {
      const cur = this.current.get(id) ?? targetValue;
      this.current.set(id, lerp(cur, targetValue, k));
    }
    // Smooth look
    this.look.x = lerp(this.look.x, this.lookTarget.x, 1 - Math.exp(-dt * 6));
    this.look.y = lerp(this.look.y, this.lookTarget.y, 1 - Math.exp(-dt * 6));

    // Blink state machine
    if (this.blinkStart < 0 && now >= this.nextBlinkAt) {
      this.blinkStart = now;
      this.nextBlinkAt = now + 2.4 + Math.random() * 3.2;
    }
    if (this.blinkStart >= 0) {
      const t = (now - this.blinkStart) / 0.17;
      if (t >= 1) {
        this.blink = 1;
        this.blinkStart = -1;
        if (Math.random() < 0.2) this.nextBlinkAt = now + 0.26;
      } else if (t < 0.4) {
        this.blink = 1 - t / 0.4;
      } else if (t < 0.6) {
        this.blink = 0;
      } else {
        this.blink = (t - 0.6) / 0.4;
      }
    }

    this.l2d.update(dt * 1000);
    this.app?.renderer.render(this.app.stage);
  }

  hitTest(clientX: number, clientY: number): HitZone | null {
    if (!this.l2d) return null;
    const rect = this.canvas.getBoundingClientRect();
    const x = clientX - rect.left;
    const y = clientY - rect.top;
    const b = (this.l2d as any).getBounds();
    if (x < b.x || x > b.x + b.width || y < b.y || y > b.y + b.height) return null;
    const relY = (y - b.y) / b.height;
    const relX = (x - (b.x + b.width / 2)) / (b.width / 2);
    if (relY <= 0.34) {
      if (relY > 0.17 && Math.abs(relX) < 0.55) return 'cheek';
      return 'head';
    }
    return 'body';
  }

  dispose(): void {
    this.disposed = true;
    this.loaded = false;
    cancelAnimationFrame(this.raf);
    try {
      const mm = this.l2d as any;
      mm?.internalModel?.off?.('beforeModelUpdate');
      mm?.destroy?.();
    } catch {
      /* ignore */
    }
    try {
      this.app?.destroy(false, { children: true, texture: true, baseTexture: true } as any);
    } catch {
      /* ignore */
    }
    this.l2d = null;
    this.app = null;
    this.core = null;
  }
}
