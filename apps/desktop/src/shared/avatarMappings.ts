// Typed access to avatar-mappings.json — the single source of truth shared by the
// renderer stages (live2d.ts / vrm.ts), the Avatar Mapping Inspector (M3-03) and
// (via the same JSON file) the Core `avatar.models` endpoint.

import raw from './avatar-mappings.json';
import type { Emotion, RendererKind } from './protocol';

export interface AvatarMotionMapping {
  durationS: number;
  description: string;
  mapping: string;
}

export interface AvatarEmotionMapping {
  description: string;
  /** Live2D: docelowe wartości parametrów Cubism. */
  params?: Record<string, number>;
  /** VRM: wagi ekspresji (happy/relaxed/angry/sad/surprised). */
  weights?: Record<string, number>;
}

export interface AvatarHitZoneMapping {
  rule: string;
  description: string;
}

export interface AvatarLipSyncMapping {
  description: string;
  params?: string[];
  vowelForm?: Record<string, number>;
  visemes?: string[];
  vowelToPreset?: Record<string, string>;
}

export interface AvatarMappingModel {
  kind: RendererKind;
  model: string;
  label: string;
  asset: string;
  notes: string[];
  emotionFormula: string;
  neutral?: Record<string, number>;
  expressionKeys?: string[];
  emotions: Record<Emotion, AvatarEmotionMapping>;
  motions: Record<string, AvatarMotionMapping>;
  lipSync: AvatarLipSyncMapping;
  lookAt: { description: string; params: Record<string, string> };
  hitZones: Record<string, AvatarHitZoneMapping>;
}

export interface AvatarMappingCatalogue {
  schema: number;
  description?: string;
  models: Record<string, AvatarMappingModel>;
}

const CATALOGUE = raw as unknown as AvatarMappingCatalogue;

export const AVATAR_MAPPINGS: Record<string, AvatarMappingModel> = CATALOGUE.models;
export const EMOTION_ORDER: Emotion[] = [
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
];

export function avatarKey(kind: string, model: string): string {
  return `${kind}/${model}`;
}

export function getAvatarMapping(kind: RendererKind, model: string): AvatarMappingModel | undefined {
  return AVATAR_MAPPINGS[avatarKey(kind, model)];
}

export function moodParams(mapping: AvatarMappingModel, emotion: Emotion): Record<string, number> {
  return mapping.emotions[emotion]?.params ?? {};
}

export function emotionWeights(mapping: AvatarMappingModel, emotion: Emotion): Record<string, number> {
  return mapping.emotions[emotion]?.weights ?? {};
}
