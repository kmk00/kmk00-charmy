// Shared protocol types — must match .docs/CONTRACT.md §3.

export type Emotion =
  | 'neutral'
  | 'happy'
  | 'teasing'
  | 'soft'
  | 'annoyed'
  | 'angry'
  | 'sad'
  | 'surprised'
  | 'shy'
  | 'thinking'
  | 'pout';

export const EMOTIONS: Emotion[] = [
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

export const EMOTION_LABELS: Record<Emotion, string> = {
  neutral: 'spokój',
  happy: 'radość',
  teasing: 'przekomarzanie',
  soft: 'czułość',
  annoyed: 'irytacja',
  angry: 'złość',
  sad: 'smutek',
  surprised: 'zaskoczenie',
  shy: 'zażenowanie',
  thinking: 'zamyślenie',
  pout: 'dąsy',
};

const MOTION_ALIASES: Record<string, string> = {
  greet: 'greet',
  greeting: 'greet',
  wave: 'greet',
  nod: 'nod',
  shake: 'shake',
  laugh: 'laugh',
  giggle: 'laugh',
  tease: 'tease',
  smirk: 'tease',
  turn_away: 'turn_away',
  turnaway: 'turn_away',
  look_away: 'turn_away',
  pout: 'pout',
  think: 'think',
  thinking: 'think',
};

export function normalizeEmotion(value: unknown): Emotion {
  return typeof value === 'string' && (EMOTIONS as string[]).includes(value) ? (value as Emotion) : 'neutral';
}

export function normalizeMotion(value: unknown): string | undefined {
  if (typeof value !== 'string' || !value.trim()) return undefined;
  const key = value.trim().toLowerCase();
  return MOTION_ALIASES[key] ?? key;
}

export type RendererKind = 'live2d' | 'vrm';
export type BubbleLanguage = 'en' | 'pl' | 'ja';
export type CoreState = 'idle' | 'listening' | 'transcribing' | 'thinking' | 'speaking';

export interface AvatarInfo {
  type: RendererKind;
  model: string;
  scale: number;
}

export interface VoiceInfo {
  profile: string;
  engine: string;
  mode: 'placeholder' | 'clone' | string;
  placeholderVoice: string;
  refAudio: string | null;
  refText: string | null;
}

export interface LlmInfo {
  provider: string;
  model: string;
}

export interface Companion {
  id: string;
  name: string;
  tagline: string;
  adult: boolean;
  relationship: { mode: string; canon: string };
  avatar: AvatarInfo;
  voice: VoiceInfo;
  llm: LlmInfo;
  bubble: { language: BubbleLanguage };
  autonomy: { level: string; triggers: string[]; apps?: string[] };
  active: boolean;
}

export interface Settings {
  bubbleLanguage: BubbleLanguage;
  pttHotkey: string;
  asrLanguage: 'auto' | 'pl' | 'en' | 'ja';
  llm: { fallbackEnabled: boolean };
  opencode: { hasKey: boolean; baseUrl: string; apiKeyMasked: string };
  autonomy: {
    master: boolean;
    dndMinutes: number;
    hourlyBudget?: number;
    dailyBudget?: number;
    idleProbability?: number;
    idleThresholdS?: number;
    returnThresholdS?: number;
    focusMode?: 'off' | 'work' | 'study' | 'relax';
    minGapS?: number;
  };
  privacy: { screenCapture: boolean };
  [key: string]: unknown;
}

export interface AutonomyDecision {
  companionId: string;
  trigger: string;
  speak: boolean;
  reason: string;
  at: string;
}

export interface AutonomyState {
  dndUntil: string | null;
  muted: boolean;
  focusMode?: string;
  history?: AutonomyDecision[];
}

export interface Snapshot {
  activeCompanionId: string;
  companions: Companion[];
  settings: Settings;
  autonomy: AutonomyState;
}

export interface DiagnosticsAppInfo {
  version: string;
  python: string;
  platform: string;
  uptimeSeconds: number | null;
}

export interface DiagnosticsStorage {
  dataBytes: number;
  ttsCacheBytes: number;
  logsBytes: number;
  voicesBytes: number;
  backupsBytes: number;
  exportsBytes: number;
}

export interface DiagnosticsGpu {
  available: boolean;
  name?: string;
  usedMb?: number;
  totalMb?: number;
}

export interface DiagnosticsCompanion {
  id: string;
  name: string;
  facts: number;
  activeFacts: number;
  episodes: number;
  openLoops: number;
  dbBytes: number;
  error?: string;
}

export interface DiagnosticsLogFile {
  name: string;
  sizeBytes: number;
  modified: string | null;
}

export interface DiagnosticsBackupCounts {
  facts: number;
  episodes: number;
  loops: number;
  turns: number;
}

export interface DiagnosticsBackup {
  file: string;
  name: string;
  sizeBytes: number;
  created: string | null;
  valid: boolean;
  exportedAt?: string | null;
  companions: Record<string, DiagnosticsBackupCounts>;
  error?: string;
}

export interface AvatarModelFileInfo {
  name: string;
  path: string;
  sizeBytes: number;
}

export interface AvatarModelsResult {
  ok: boolean;
  kind?: string;
  source?: string;
  detail?: string;
  code?: string;
  errors?: string[];
  models: AvatarModelInfo[];
}

export interface AvatarModelInfo {
  key: string;
  kind: string;
  model: string;
  label: string;
  asset: string;
  notes: string[];
  emotionFormula: string;
  neutral?: Record<string, number>;
  expressionKeys?: string[];
  emotions: Record<string, { description?: string; params?: Record<string, number>; weights?: Record<string, number> }>;
  motions: Record<string, { durationS: number; description: string; mapping: string }>;
  lipSync: {
    description: string;
    params?: string[];
    vowelForm?: Record<string, number>;
    visemes?: string[];
    vowelToPreset?: Record<string, string>;
  };
  lookAt: { description: string; params: Record<string, string> };
  hitZones: Record<string, { rule: string; description: string }>;
  available: boolean;
  files: AvatarModelFileInfo[];
  filesBytes: number;
  emotionsCount: number;
  motionsCount: number;
}

export interface AutostartInfo {
  ok?: boolean;
  enabled: boolean;
  path: string;
  exec: string;
  menuEntry: boolean;
  menuPath: string;
  detail?: string;
}

// --- Kreator głosu (M3-04) ---

export interface VoicePrepareResult {
  ok: boolean;
  kind?: string;
  detail?: string;
  code?: string;
  hint?: string;
  draftId?: string;
  sourceName?: string;
  durationS?: number;
  originalDurationS?: number | null;
  trimmedS?: number;
  sampleRate?: number;
  channels?: number;
  rmsDb?: number;
  peakDb?: number;
  sizeBytes?: number;
  warnings?: string[];
  refWavBase64?: string;
  transcript?: string;
  transcriptLang?: string;
  asrError?: string | null;
}

export interface VoiceTestResult {
  ok: boolean;
  kind?: string;
  detail?: string;
  hint?: string;
  code?: string;
  companionId?: string;
  draftId?: string;
  engine?: string;
  text?: string;
  latencyMs?: number;
  sampleRate?: number;
  audioSeconds?: number;
  sizeBytes?: number;
  wavBase64?: string;
}

export interface VoiceProfileInfo {
  schema?: number;
  id: string;
  name?: string;
  engine: string;
  language?: string;
  durationS?: number | null;
  sampleRate?: number;
  rmsDb?: number | null;
  transcript?: string;
  sourceName?: string | null;
  createdAt?: string;
  appVersion?: string;
  refAudio?: string;
  refAudioPath?: string;
  refText?: string;
  backup?: string | null;
  files?: string[];
}

export interface VoiceSaveResult {
  ok: boolean;
  kind?: string;
  detail?: string;
  code?: string;
  companionId?: string;
  profile?: VoiceProfileInfo;
  applied?: boolean;
  warnings?: string[];
}

export interface PersonaExampleLine {
  ja: string;
  gloss: string;
  emotion: string;
  intensity: number;
  motion: string | null;
}

export interface PersonaExample {
  user: string;
  lines: PersonaExampleLine[];
}

export interface PersonaLimits {
  maxPersonaChars: number;
  maxExamples: number;
  maxLines: number;
  maxNameChars?: number;
  maxTaglineChars?: number;
  emotions?: string[];
  motions?: string[];
}

export interface PersonaDraft {
  name: string;
  tagline: string;
  personaText: string;
  examples: PersonaExample[];
}

export interface PersonaData extends PersonaDraft {
  ok: boolean;
  kind?: string;
  companionId: string;
  limits: PersonaLimits;
}

export interface PersonaPreview {
  ok: boolean;
  kind?: string;
  detail?: string;
  problems?: string[];
  systemPrompt?: string;
  systemChars?: number;
  approxTokens?: number;
  personaChars?: number;
  personaIncludedChars?: number;
  personaTruncated?: boolean;
  examplesCount?: number;
  examplesIncluded?: number;
  examplesTruncated?: boolean;
  testText?: string;
}

export interface PersonaTestLine {
  ja: string;
  gloss: string;
  emotion: string;
  intensity: number;
  motion: string | null;
}

export interface PersonaTestResult {
  ok: boolean;
  kind?: string;
  detail?: string;
  problems?: string[];
  provider?: string;
  model?: string;
  userText?: string;
  lines?: PersonaTestLine[];
  jsonOk?: boolean;
  raw?: string;
  latencyMs?: number;
  systemChars?: number;
}

export interface PersonaAction {
  pending?: boolean;
  kind?: 'load' | 'preview' | 'test' | 'save';
  ok?: boolean;
  message?: string;
  problems?: string[];
}

export interface PackSummary {
  id: string;
  name: string;
  tagline: string;
  adult: boolean;
  relationship: { mode: string; canon: string };
  avatar: { type: string; model: string };
  voice: {
    profile: string;
    engine: string;
    mode: string;
    placeholderVoice: string;
    privateVoice: boolean;
  };
  llm: { provider: string; model: string };
  bubbleLanguage: string;
  personaChars: number;
  examplesCount: number;
  files: string[];
}

export interface PackInspectPreview {
  ok: boolean;
  kind?: string;
  detail?: string;
  code?: string;
  source?: string;
  id: string;
  name: string;
  tagline: string;
  adult: boolean;
  relationship: { mode: string; canon: string; boundaries?: string[] };
  avatar: { type: string; model: string; scale: number };
  voice: {
    profile: string;
    engine: string;
    mode: string;
    placeholderVoice: string;
    privateVoice: boolean;
  };
  llm: { provider: string; model: string };
  bubble: { language: string };
  autonomy: { level: string; triggers: string[] };
  hasGreeting: boolean;
  personaChars: number;
  examplesCount: number;
  reactionsCount: number;
  files: { name: string; sizeBytes: number }[];
  privateVoiceStripped: boolean;
  existing: boolean;
  warnings: string[];
  needsOverwrite: boolean;
}

export interface PackAction {
  pending: boolean;
  kind?: 'export' | 'inspect' | 'import';
  ok?: boolean;
  message?: string;
}

export interface PackCreateResult {
  ok: boolean;
  kind?: 'pack_create';
  id?: string;
  name?: string;
  tagline?: string;
  overwritten?: boolean;
  files?: string[];
  warnings?: string[];
  personaChars?: number;
  examplesCount?: number;
  avatar?: { type: string; model: string };
  voice?: { engine: string; profile: string; placeholderVoice: string };
  llm?: { provider: string; model: string };
  detail?: string;
  code?: string;
  needsOverwrite?: boolean;
  problems?: string[];
}

export interface DiagnosticsInfo {
  ok: boolean;
  at: string;
  app: DiagnosticsAppInfo;
  health: Health;
  storage: DiagnosticsStorage;
  gpu: DiagnosticsGpu;
  companions: DiagnosticsCompanion[];
  logs: DiagnosticsLogFile[];
  backups: DiagnosticsBackup[];
}

export interface Health {
  llm: { ok: boolean; provider?: string; model?: string; detail?: string };
  tts: { ok: boolean; detail?: string };
  asr: { ok: boolean; detail?: string };
}

export interface LinePayload {
  turnId: string;
  companionId: string;
  lineId: string;
  index: number;
  ja: string;
  gloss: string;
  emotion: Emotion;
  intensity: number;
  motion?: string | null;
}

export interface MemoryFact {
  id: number;
  subject: string;
  predicate: string;
  value: string;
  importance?: number;
  confidence?: number;
  valid_to?: string | null;
  created_at?: string;
  weight?: number;
  effectiveWeight?: number;
  access_count?: number;
  last_accessed?: string | null;
  superseded_by?: number | null;
  closed_reason?: string | null;
}

export interface MemoryEpisode {
  id: number;
  ts: string;
  summary: string;
  valence?: number | null;
  importance?: number;
  weight?: number;
  effectiveWeight?: number;
  access_count?: number;
  last_accessed?: string | null;
}

export interface MemoryLoop {
  id: number;
  text: string;
  due_at?: string | null;
  status?: string;
  last_mentioned_at?: string | null;
  mention_count?: number;
}

export interface MemoryConsolidationReport {
  at?: string;
  elapsedDays?: number;
  decayed?: { facts: number; episodes: number };
  pruned?: { facts: number; episodes: number; purgedFacts?: number; cappedEpisodes?: number };
  mergedEpisodes?: number;
  dedupedLoops?: number;
  expiredLoops?: number;
  remaining?: { factsActive?: number; factsTotal?: number; episodes?: number; loopsOpen?: number };
}

export interface MemoryConsolidationMeta {
  lastConsolidation?: string | null;
  lastDecayAt?: string | null;
  consolidationCount?: number;
  lastReport?: MemoryConsolidationReport | null;
}

export interface MemoryContradictionChain {
  subject: string;
  predicate: string;
  active: MemoryFact | null;
  previous: MemoryFact[];
  count: number;
}

export interface RelationState {
  affinity: number;
  trust: number;
  annoyance: number;
  energy: number;
  valence: number;
}

export interface MoodInfo {
  key: string;
  label: string;
  tone: string;
  maxLines: number;
  neutralEmotion: string | null;
  preferEmotions: string[];
  avoidEmotions: string[];
  intensityScale: number;
  motionHint: string;
}

export interface MemorySnapshot {
  companionId: string;
  facts: MemoryFact[];
  episodes: MemoryEpisode[];
  loops: MemoryLoop[];
  state: RelationState;
  mood?: MoodInfo;
  consolidation?: MemoryConsolidationMeta;
  contradictions?: MemoryContradictionChain[];
}

export interface ServerEvent {
  type: string;
  payload: any;
}

export function bubbleLanguageLabel(lang: string): string {
  switch (lang) {
    case 'pl':
      return 'Polski';
    case 'ja':
      return '日本語';
    case 'en':
    default:
      return 'English';
  }
}

export function providerLabel(provider: string): string {
  switch (provider) {
    case 'ollama':
      return 'Ollama';
    case 'opencode-go':
      return 'OpenCode Go';
    case 'opencode':
      return 'OpenCode';
    case 'mock':
      return 'Mock';
    default:
      return provider;
  }
}
