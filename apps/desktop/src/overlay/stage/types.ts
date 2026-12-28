import type { CoreState, Emotion, RendererKind } from '../../shared/protocol';

export type Vowel = 'a' | 'i' | 'u' | 'e' | 'o';
export type HitZone = 'head' | 'cheek' | 'body';
export type StageState = CoreState;

export interface MouthFrame {
  /** 0..1 mouth opening (amplitude) */
  open: number;
  /** current Japanese vowel, if known */
  vowel: Vowel | null;
}

export interface StageDebugInfo {
  kind: RendererKind;
  model: string;
  loaded: boolean;
  /** Live2D: identyfikatory parametrów Cubism; VRM: nazwy ekspresji/visemów. */
  parameters: string[];
  activeEmotion: Emotion;
  activeIntensity: number;
  /** Aktywne wartości docelowe (parametry Cubism lub wagi ekspresji VRM). */
  activeTargets: Record<string, number>;
  motion: string | null;
  notes: string[];
}

export interface Stage {
  readonly kind: RendererKind;
  readonly model: string;
  load(): Promise<void>;
  /** Podgląd aktualnego stanu mapowań (M3-03 — inspektor awatara). */
  getDebugInfo(): StageDebugInfo;
  setEmotion(emotion: Emotion, intensity: number): void;
  playMotion(motion: string | null | undefined): void;
  setMouth(frame: MouthFrame): void;
  lookAt(x: number, y: number): void;
  clearLookAt(): void;
  setState(state: StageState): void;
  hitTest(clientX: number, clientY: number): HitZone | null;
  isLoaded(): boolean;
  dispose(): void;
}

export interface StageOptions {
  canvas: HTMLCanvasElement;
  width: number;
  height: number;
  scale: number;
  onLog?: (msg: string) => void;
}

export interface ModelAsset {
  url: string;
}

/** Resolve a pack avatar model id to a bundled asset URL (relative to page). */
export function resolveAvatarAsset(kind: RendererKind, model: string): string {
  if (kind === 'live2d') {
    switch (model) {
      case 'haru':
      default:
        return './avatars/live2d/haru/haru_greeter_t03.model3.json';
    }
  }
  switch (model) {
    case 'vrm-sample':
    default:
      return './avatars/vrm/sample.vrm';
  }
}
