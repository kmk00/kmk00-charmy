import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { CoreClient, type ConnectionStatus } from '../shared/coreClient';
import type {
  AutonomyDecision,
  AutostartInfo,
  AvatarModelsResult,
  Companion,
  DiagnosticsInfo,
  Health,
  MemorySnapshot,
  PackAction,
  PackInspectPreview,
  PackSummary,
  PersonaAction,
  PersonaData,
  PersonaDraft,
  PersonaExampleLine,
  PersonaPreview,
  PersonaTestResult,
  ServerEvent,
  Settings,
  Snapshot,
  VoicePrepareResult,
  VoiceSaveResult,
  VoiceTestResult,
} from '../shared/protocol';
import { EMOTIONS, bubbleLanguageLabel, providerLabel } from '../shared/protocol';
import { AvatarInspector } from './AvatarInspector';
import { CharacterCreatorModal, type CreatorStatus } from './CharacterCreator';
import { VoiceWizard } from './VoiceWizard';

// ---------------------------------------------------------------------------
// Small UI primitives
// ---------------------------------------------------------------------------

function Toggle({
  checked,
  onChange,
  label,
  disabled,
}: {
  checked: boolean;
  onChange: (next: boolean) => void;
  label?: string;
  disabled?: boolean;
}) {
  return (
    <label className={`toggle ${disabled ? 'disabled' : ''}`}>
      <input type="checkbox" checked={checked} disabled={disabled} onChange={(e) => onChange(e.target.checked)} />
      <span className="track" aria-hidden="true" />
      {label && <span className="toggle-label">{label}</span>}
    </label>
  );
}

function DraftInput({
  value,
  onCommit,
  placeholder,
  type = 'text',
  className,
}: {
  value: string;
  onCommit: (next: string) => void;
  placeholder?: string;
  type?: 'text' | 'password';
  className?: string;
}) {
  const [draft, setDraft] = useState(value);
  useEffect(() => setDraft(value), [value]);
  const commit = () => {
    if (draft !== value) onCommit(draft.trim());
  };
  return (
    <input
      type={type}
      className={className}
      value={draft}
      placeholder={placeholder}
      spellCheck={false}
      onChange={(e) => setDraft(e.target.value)}
      onBlur={commit}
      onKeyDown={(e) => {
        if (e.key === 'Enter') (e.target as HTMLInputElement).blur();
        if (e.key === 'Escape') setDraft(value);
      }}
    />
  );
}

function DraftTextarea({
  value,
  onCommit,
  placeholder,
}: {
  value: string;
  onCommit: (next: string) => void;
  placeholder?: string;
}) {
  const [draft, setDraft] = useState(value);
  useEffect(() => setDraft(value), [value]);
  return (
    <textarea
      value={draft}
      placeholder={placeholder}
      spellCheck={false}
      onChange={(e) => setDraft(e.target.value)}
      onBlur={() => {
        if (draft !== value) onCommit(draft.trim());
      }}
    />
  );
}

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

type ToastLevel = 'info' | 'ok' | 'warn' | 'error';
interface Toast {
  id: number;
  level: ToastLevel;
  message: string;
}

type GlobalTab = 'general' | 'api' | 'autonomy' | 'engines' | 'privacy' | 'diagnostics' | 'packs';
type CompanionTab = 'persona' | 'avatar' | 'bubble' | 'voice' | 'llm' | 'autonomy' | 'memory';

type ModalState =
  | { kind: 'global'; tab: GlobalTab }
  | { kind: 'companion'; companionId: string; tab: CompanionTab }
  | null;

interface TestResult {
  pending: boolean;
  ok?: boolean;
  detail?: string;
  latencyMs?: number;
}

interface ModelListState {
  provider: string;
  pending: boolean;
  ok?: boolean;
  models: string[];
  detail?: string;
}

const OPENCODE_MODEL_FALLBACKS = ['deepseek-v4.1-flash', 'deepseek-v4.1-flash-fast', 'glm-5.3-flash', 'kimi-k3.2-flash', 'claude-haiku-5-5'];
const HOTKEYS = ['F8', 'F9', 'F10', 'F11', 'RightCtrl', 'Space'];
const ALL_TRIGGERS: { id: string; label: string }[] = [
  { id: 'startup', label: 'Powitanie na starcie' },
  { id: 'return', label: 'Powrót po przerwie' },
  { id: 'idle', label: 'Długa bezczynność' },
  { id: 'late_night', label: 'Późna noc' },
  { id: 'active_app', label: 'Wybrane aplikacje' },
  { id: 'music', label: 'Muzyka (MPRIS)' },
  { id: 'open_loop', label: 'Zaległe wątki z pamięci' },
];
const FALLBACK_MOTIONS = ['greet', 'nod', 'shake', 'laugh', 'tease', 'turn_away', 'pout', 'think'];
const RELATION_LABELS: Record<string, string> = {
  friend: 'przyjaźń / kompania',
  mentor: 'mentor / uczeń',
  romance: 'romans (tylko dorosłe, oryginalne postacie)',
};
const FOCUS_LABELS: Record<string, string> = {
  off: 'wyłączony',
  work: 'praca',
  study: 'nauka',
  relax: 'relaks',
};
const STATE_LABELS: Record<string, string> = {
  affinity: 'Sympatia',
  trust: 'Zaufanie',
  annoyance: 'Irytacja',
  energy: 'Energia',
  valence: 'Nastrój',
};

function clamp01(v: unknown): number {
  const n = typeof v === 'number' ? v : Number(v);
  if (!Number.isFinite(n)) return 0;
  return Math.max(0, Math.min(1, n));
}

interface DiagAction {
  pending: boolean;
  kind?: 'logs' | 'backup' | 'import';
  ok?: boolean;
  message?: string;
}

function formatBytes(bytes: number | undefined | null): string {
  const n = Number(bytes) || 0;
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  if (n < 1024 * 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(1)} MB`;
  return `${(n / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

function bytesToBase64(bytes: Uint8Array): string {
  let binary = '';
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunk));
  }
  return btoa(binary);
}

function formatUptime(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined) return '—';
  const total = Math.max(0, Math.floor(seconds));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const sec = total % 60;
  if (h > 0) return `${h} h ${m} min`;
  if (m > 0) return `${m} min ${sec} s`;
  return `${sec} s`;
}

// ---------------------------------------------------------------------------
// App
// ---------------------------------------------------------------------------

export function App() {
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [health, setHealth] = useState<Health | null>(null);
  const [conn, setConn] = useState<ConnectionStatus>('connecting');
  const [modal, setModal] = useState<ModalState>(null);
  const [toasts, setToasts] = useState<Toast[]>([]);
  const [memory, setMemory] = useState<MemorySnapshot | null>(null);
  const [autonomyLog, setAutonomyLog] = useState<AutonomyDecision[]>([]);
  const [llmTest, setLlmTest] = useState<TestResult | null>(null);
  const [llmModels, setLlmModels] = useState<ModelListState | null>(null);
  const [ttsTest, setTtsTest] = useState<TestResult | null>(null);
  const [diagnostics, setDiagnostics] = useState<DiagnosticsInfo | null>(null);
  const [diagAction, setDiagAction] = useState<DiagAction | null>(null);
  const [packList, setPackList] = useState<PackSummary[] | null>(null);
  const [packAction, setPackAction] = useState<PackAction | null>(null);
  const [packPreview, setPackPreview] = useState<PackInspectPreview | null>(null);
  const packFileRef = useRef<{ fileName: string; dataBase64: string } | null>(null);
  const [personaData, setPersonaData] = useState<PersonaData | null>(null);
  const [personaDraft, setPersonaDraft] = useState<PersonaDraft | null>(null);
  const [personaPreview, setPersonaPreview] = useState<PersonaPreview | null>(null);
  const [personaTest, setPersonaTest] = useState<PersonaTestResult | null>(null);
  const [personaAction, setPersonaAction] = useState<PersonaAction | null>(null);
  const [avatarModels, setAvatarModels] = useState<AvatarModelsResult | null>(null);
  const [voicePrep, setVoicePrep] = useState<VoicePrepareResult | null>(null);
  const [voiceSample, setVoiceSample] = useState<VoiceTestResult | null>(null);
  const [voiceSaveResult, setVoiceSaveResult] = useState<VoiceSaveResult | null>(null);
  const [creatorOpen, setCreatorOpen] = useState(false);
  const [creatorStatus, setCreatorStatus] = useState<CreatorStatus | null>(null);
  const creatorActivateRef = useRef(false);
  const resetVoiceWizard = useCallback(() => {
    setVoicePrep(null);
    setVoiceSample(null);
    setVoiceSaveResult(null);
  }, []);
  const personaCompanionRef = useRef<string>('');
  const personaDraftRef = useRef<PersonaDraft | null>(null);
  personaDraftRef.current = personaDraft;

  const clientRef = useRef<CoreClient | null>(null);
  const toastSeq = useRef(1);
  const modalRef = useRef<ModalState>(null);
  modalRef.current = modal;

  const pushToast = useCallback((message: string, level: ToastLevel = 'info') => {
    const id = toastSeq.current++;
    setToasts((prev) => [...prev.slice(-3), { id, level, message }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 5200);
  }, []);

  const send = useCallback((type: string, payload: Record<string, unknown> = {}) => {
    const ok = clientRef.current?.send(type, payload) ?? false;
    if (!ok) pushToast('Brak połączenia z rdzeniem.', 'error');
    return ok;
  }, [pushToast]);

  const requestDiagnostics = useCallback(() => {
    send('diagnostics.get');
  }, [send]);

  const requestExportLogs = useCallback(() => {
    setDiagAction({ pending: true, kind: 'logs', message: 'Pakuję logi (z redakcją kluczy)…' });
    if (!send('diagnostics.exportLogs')) {
      setDiagAction({ pending: false, kind: 'logs', ok: false, message: 'Brak połączenia z rdzeniem.' });
    }
  }, [send]);

  const requestMemoryBackup = useCallback(() => {
    setDiagAction({ pending: true, kind: 'backup', message: 'Zapisuję backup pamięci wszystkich postaci…' });
    if (!send('memory.backup')) {
      setDiagAction({ pending: false, kind: 'backup', ok: false, message: 'Brak połączenia z rdzeniem.' });
    }
  }, [send]);

  const requestMemoryImport = useCallback(
    (file: string) => {
      setDiagAction({ pending: true, kind: 'import', message: `Importuję ${file}…` });
      if (!send('memory.import', { file })) {
        setDiagAction({ pending: false, kind: 'import', ok: false, message: 'Brak połączenia z rdzeniem.' });
      }
    },
    [send],
  );

  const requestPacksList = useCallback(() => {
    send('packs.list');
  }, [send]);

  const requestPackExport = useCallback(
    (companionId: string) => {
      setPackAction({ pending: true, kind: 'export', message: `Eksportuję paczkę ${companionId}…` });
      if (!send('pack.export', { companionId })) {
        setPackAction({ pending: false, kind: 'export', ok: false, message: 'Brak połączenia z rdzeniem.' });
      }
    },
    [send],
  );

  const requestPackInspect = useCallback(
    (fileName: string, dataBase64: string) => {
      packFileRef.current = { fileName, dataBase64 };
      setPackPreview(null);
      setPackAction({ pending: true, kind: 'inspect', message: `Sprawdzam paczkę ${fileName}…` });
      if (!send('pack.inspect', { fileName, dataBase64 })) {
        packFileRef.current = null;
        setPackAction({ pending: false, kind: 'inspect', ok: false, message: 'Brak połączenia z rdzeniem.' });
      }
    },
    [send],
  );

  const requestPackImport = useCallback(
    (overwrite: boolean) => {
      const file = packFileRef.current;
      if (!file) {
        setPackAction({ pending: false, kind: 'import', ok: false, message: 'Najpierw wybierz plik paczki (ZIP).' });
        return;
      }
      setPackAction({ pending: true, kind: 'import', message: `Instaluję paczkę ${file.fileName}…` });
      if (!send('pack.import', { fileName: file.fileName, dataBase64: file.dataBase64, overwrite })) {
        setPackAction({ pending: false, kind: 'import', ok: false, message: 'Brak połączenia z rdzeniem.' });
      }
    },
    [send],
  );

  const cancelPackPreview = useCallback(() => {
    packFileRef.current = null;
    setPackPreview(null);
    setPackAction(null);
  }, []);

  const loadPersona = useCallback(
    (companionId: string) => {
      personaCompanionRef.current = companionId;
      setPersonaPreview(null);
      setPersonaTest(null);
      setPersonaAction({ pending: true, kind: 'load', message: 'Wczytuję personę z paczki…' });
      if (!send('persona.get', { companionId })) {
        setPersonaAction({ pending: false, kind: 'load', ok: false, message: 'Brak połączenia z rdzeniem.' });
      }
    },
    [send],
  );

  const patchPersonaDraft = useCallback((patch: Partial<PersonaDraft>) => {
    setPersonaDraft((prev) => (prev ? { ...prev, ...patch } : prev));
  }, []);

  const sendPersona = useCallback(
    (type: string, extra: Record<string, unknown>, kind: PersonaAction['kind'], pendingMessage: string): void => {
      const draft = personaDraftRef.current;
      const cid = personaCompanionRef.current;
      if (!draft || !cid) {
        setPersonaAction({ pending: false, kind, ok: false, message: 'Najpierw wczytaj personę z paczki.' });
        return;
      }
      setPersonaAction({ pending: true, kind, message: pendingMessage });
      if (!send(type, { companionId: cid, ...draft, ...extra })) {
        setPersonaAction({ pending: false, kind, ok: false, message: 'Brak połączenia z rdzeniem.' });
      }
    },
    [send],
  );

  const requestPersonaPreview = useCallback(
    (testText: string) => {
      setPersonaPreview(null);
      sendPersona('persona.preview', { testText }, 'preview', 'Buduję podgląd promptu…');
    },
    [sendPersona],
  );
  const requestPersonaTest = useCallback(
    (testText: string) => {
      setPersonaTest(null);
      sendPersona('persona.test', { testText }, 'test', 'Testuję prompt na skonfigurowanym mózgu…');
    },
    [sendPersona],
  );
  const requestPersonaSave = useCallback(() => {
    sendPersona('persona.save', {}, 'save', 'Zapisuję personę do paczki…');
  }, [sendPersona]);

  const requestAvatarModels = useCallback(() => {
    send('avatar.models');
  }, [send]);

  useEffect(() => {
    const client = new CoreClient();
    clientRef.current = client;
    const handle = (ev: ServerEvent) => {
      const { type, payload } = ev;
      switch (type) {
        case 'init': {
          const initSnap = payload.snapshot as Snapshot;
          setSnapshot(initSnap);
          if (payload.health) setHealth(payload.health as Health);
          // M2-08: dyrektor z historią decyzji — panel startuje z ostatnimi decyzjami z autonomii (nowsze pierwsze)
          const hist = initSnap?.autonomy?.history;
          if (Array.isArray(hist)) setAutonomyLog(hist as AutonomyDecision[]);
          break;
        }
        case 'snapshot': {
          setSnapshot(payload as Snapshot);
          const m = modalRef.current;
          if (m?.kind === 'companion') client.send('memory.query', { companionId: m.companionId });
          break;
        }
        case 'memory.snapshot': {
          const m = payload as MemorySnapshot;
          setMemory(m);
          break;
        }
        case 'llm.test.result': {
          setLlmTest({ pending: false, ok: !!payload.ok, detail: String(payload.detail ?? ''), latencyMs: payload.latencyMs });
          pushToast(payload.ok ? `Mózg odpowiada (${payload.latencyMs ?? '?'} ms).` : `Błąd mózgu: ${payload.detail ?? 'nieznany'}`, payload.ok ? 'ok' : 'error');
          break;
        }
        case 'llm.models.result': {
          const models = Array.isArray(payload?.models)
            ? payload.models.filter((m: unknown): m is string => typeof m === 'string')
            : [];
          setLlmModels({
            provider: String(payload?.provider ?? ''),
            pending: false,
            ok: !!payload?.ok,
            models,
            detail: payload?.detail ? String(payload.detail) : '',
          });
          break;
        }
        case 'tts.test.result': {
          setTtsTest({ pending: false, ok: !!payload.ok, detail: String(payload.detail ?? ''), latencyMs: payload.latencyMs });
          pushToast(payload.ok ? 'Test głosu zlecony — posłuchaj na pulpicie.' : `Błąd głosu: ${payload.detail ?? 'nieznany'}`, payload.ok ? 'ok' : 'error');
          break;
        }
        case 'avatar.models.result': {
          setAvatarModels(payload as AvatarModelsResult);
          break;
        }
        case 'voice.prepare.result': {
          setVoicePrep(payload as VoicePrepareResult);
          if (payload?.ok) {
            pushToast(
              `Kreator głosu: klip gotowy (${Number(payload.durationS ?? 0).toFixed(1)} s, transkrypt ${String(payload.transcript ?? '').length} znaków).`,
              'ok',
            );
          } else {
            pushToast(`Kreator głosu: ${payload?.detail ?? 'nie udało się przetworzyć klipu'}`, 'error');
          }
          break;
        }
        case 'voice.test.result': {
          setVoiceSample(payload as VoiceTestResult);
          if (payload?.ok) {
            pushToast(`Próbka głosu gotowa (${payload.latencyMs ?? '?'} ms, ${Number(payload.audioSeconds ?? 0).toFixed(2)} s audio).`, 'ok');
          } else {
            pushToast(`Test głosu: ${payload?.detail ?? 'błąd syntezy'}`, 'error');
          }
          break;
        }
        case 'memory.consolidated.result': {
          const rep = payload?.report || {};
          if (payload?.ok) {
            pushToast(
              `Konsolidacja pamięci (${payload.companionId}): scalono epizody ${rep.mergedEpisodes ?? 0}, wątki ${rep.dedupedLoops ?? 0}; wygasłe wątki ${rep.expiredLoops ?? 0}; zostało ${rep.remaining?.episodes ?? '?'} epizodów, ${rep.remaining?.loopsOpen ?? '?'} otwartych wątków.`,
              'ok',
            );
          } else {
            pushToast(`Konsolidacja pamięci: ${payload?.detail ?? 'błąd'}`, 'error');
          }
          break;
        }
        case 'voice.save.result': {
          setVoiceSaveResult(payload as VoiceSaveResult);
          if (payload?.ok) {
            pushToast(`Profil głosu zapisany: ${payload?.profile?.id ?? ''} (${payload?.profile?.engine ?? ''}).`, 'ok');
          } else {
            pushToast(`Zapis profilu głosu: ${payload?.detail ?? 'błąd'}`, 'error');
          }
          break;
        }
        case 'persona.result': {
          if (payload?.ok) {
            const data = payload as PersonaData;
            setPersonaData(data);
            setPersonaDraft({
              name: data.name,
              tagline: data.tagline,
              personaText: data.personaText,
              examples: Array.isArray(data.examples) ? data.examples : [],
            });
            setPersonaAction({ pending: false, kind: 'load', ok: true, message: `Wczytano personę z paczki: ${data.personaText.length} znaków, ${(data.examples || []).length} przykładów.` });
          } else {
            const detail = String(payload?.detail ?? 'Nie udało się wczytać persony.');
            setPersonaAction({ pending: false, kind: 'load', ok: false, message: detail });
            pushToast(`Persona: ${detail}`, 'error');
          }
          break;
        }
        case 'persona.preview.result': {
          if (payload?.ok) {
            const pv = payload as PersonaPreview;
            setPersonaPreview(pv);
            const extra = `${pv.personaTruncated ? ' — persona ucięta do limitu' : ''}${pv.examplesTruncated ? ' — nadmiarowe przykłady pominięte' : ''}`;
            setPersonaAction({ pending: false, kind: 'preview', ok: true, message: `Podgląd promptu: ${pv.systemChars} znaków (~${pv.approxTokens} tok.)${extra}.` });
          } else {
            setPersonaPreview(null);
            setPersonaAction({ pending: false, kind: 'preview', ok: false, message: String(payload?.detail ?? 'Nie udało się zbudować promptu.'), problems: payload?.problems });
          }
          break;
        }
        case 'persona.test.result': {
          if (payload?.ok) {
            const tr = payload as PersonaTestResult;
            setPersonaTest(tr);
            setPersonaAction({ pending: false, kind: 'test', ok: true, message: `Test promptu: ${(tr.lines || []).length} linii, JSON ${tr.jsonOk ? 'OK' : 'fallback'}, ${tr.latencyMs} ms (${tr.provider} · ${tr.model}).` });
          } else {
            setPersonaTest(null);
            setPersonaAction({ pending: false, kind: 'test', ok: false, message: String(payload?.detail ?? 'Test promptu nieudany.'), problems: payload?.problems });
          }
          break;
        }
        case 'persona.save.result': {
          if (payload?.ok) {
            setPersonaData((prev) => (prev ? { ...prev, name: payload.name, tagline: payload.tagline } : prev));
            setPersonaAction({ pending: false, kind: 'save', ok: true, message: `Zapisano personę: ${payload.personaChars} znaków, ${payload.examplesCount} przykładów; kopia zapasowa: data/${payload.backup}` });
            pushToast(`Persona zapisana: ${payload.name}`, 'ok');
          } else {
            setPersonaAction({ pending: false, kind: 'save', ok: false, message: String(payload?.detail ?? 'Nie udało się zapisać persony.'), problems: payload?.problems });
            pushToast(`Zapis persony: ${payload?.detail ?? 'błąd'}`, 'error');
          }
          break;
        }
        case 'packs.list.result': {
          setPackList(Array.isArray(payload?.packs) ? (payload.packs as PackSummary[]) : []);
          break;
        }
        case 'pack.export.result': {
          if (payload?.ok) {
            const message =
              `Zapisano data/${payload.file} (${formatBytes(Number(payload?.sizeBytes) || 0)})` +
              (payload?.privateVoiceStripped ? ' — usunięto prywatne refy głosu (placeholder)' : '');
            setPackAction({ pending: false, kind: 'export', ok: true, message });
            pushToast(`Paczka wyeksportowana: data/${payload.file}`, 'ok');
          } else {
            const detail = String(payload?.detail ?? 'Nie udało się wyeksportować paczki.');
            setPackAction({ pending: false, kind: 'export', ok: false, message: detail });
            pushToast(`Eksport paczki: ${detail}`, 'error');
          }
          break;
        }
        case 'pack.inspect.result': {
          if (payload?.ok) {
            setPackPreview(payload as PackInspectPreview);
            setPackAction({
              pending: false,
              kind: 'inspect',
              ok: true,
              message: `Podgląd gotowy: ${payload.name} (${payload.id})${payload.existing ? ' — paczka o tym id już istnieje' : ''}.`,
            });
          } else {
            packFileRef.current = null;
            setPackPreview(null);
            const detail = String(payload?.detail ?? 'Paczka nie przeszła walidacji.');
            setPackAction({ pending: false, kind: 'inspect', ok: false, message: detail });
            pushToast(`Import paczki: ${detail}`, 'error');
          }
          client.send('packs.list', {});
          break;
        }
        case 'pack.import.result': {
          if (payload?.ok) {
            const message =
              `Zainstalowano paczkę ${payload.id} (${payload.name})` +
              (payload?.overwritten ? ' — nadpisano pliki paczki' : '') +
              (payload?.privateVoiceStripped ? '; głos: placeholder (usunięte refy prywatne)' : '');
            setPackAction({ pending: false, kind: 'import', ok: true, message });
            pushToast(`Paczka zainstalowana: ${payload.name}`, 'ok');
            packFileRef.current = null;
            setPackPreview(null);
          } else {
            const detail = String(payload?.detail ?? 'Nie udało się zaimportować paczki.');
            setPackAction({ pending: false, kind: 'import', ok: false, message: detail });
            pushToast(`Import paczki: ${detail}`, 'error');
          }
          client.send('packs.list', {});
          break;
        }
        case 'pack.create.result': {
          if (payload?.ok) {
            const detail =
              `Utworzono postać ${payload.name} (${payload.id})` +
              (payload?.overwritten ? ' — nadpisano istniejącą paczkę' : '') +
              ` · persona ${payload.personaChars ?? '?'} znaków, ${payload.examplesCount ?? '?'} przykładów.`;
            setCreatorStatus({
              pending: false,
              ok: true,
              detail,
              createdId: String(payload.id ?? ''),
              createdName: String(payload.name ?? ''),
              warnings: Array.isArray(payload?.warnings) ? payload.warnings.map(String) : [],
            });
            pushToast(`Nowa postać gotowa: ${payload.name}`, 'ok');
            client.send('packs.list', {});
            setCreatorOpen(false);
            if (creatorActivateRef.current && payload.id) {
              client.send('companion.activate', { companionId: String(payload.id) });
            }
          } else {
            const detail = String(payload?.detail ?? 'Nie udało się utworzyć postaci.');
            setCreatorStatus({
              pending: false,
              ok: false,
              detail,
              code: payload?.code ? String(payload.code) : undefined,
              problems: Array.isArray(payload?.problems) ? payload.problems.map(String) : [],
              needsOverwrite: Boolean(payload?.needsOverwrite),
            });
            pushToast(`Kreator postaci: ${detail}`, 'error');
          }
          break;
        }
        case 'diagnostics.result': {
          setDiagnostics(payload as DiagnosticsInfo);
          break;
        }
        case 'diagnostics.export.result': {
          if (payload?.ok) {
            const file = payload?.file ? `data/${payload.file}` : '';
            const message = `Zapisano ${file} (${formatBytes(Number(payload?.sizeBytes) || 0)}, redakcje: ${payload?.redactions ?? 0})`;
            setDiagAction({ pending: false, kind: 'logs', ok: true, message });
            pushToast(`Logi wyeksportowane: ${file}`, 'ok');
          } else {
            const detail = String(payload?.detail ?? 'Nie udało się wyeksportować logów.');
            setDiagAction({ pending: false, kind: 'logs', ok: false, message: detail });
            pushToast(`Eksport logów: ${detail}`, 'error');
          }
          break;
        }
        case 'backup.result': {
          if (payload?.ok) {
            const message = `Backup pamięci: data/${payload.file} (${formatBytes(Number(payload?.sizeBytes) || 0)})`;
            setDiagAction({ pending: false, kind: 'backup', ok: true, message });
            pushToast(`Backup pamięci zapisany: data/${payload.file}`, 'ok');
          } else {
            const detail = String(payload?.detail ?? 'Nie udało się zapisać backupu pamięci.');
            setDiagAction({ pending: false, kind: 'backup', ok: false, message: detail });
            pushToast(`Backup pamięci: ${detail}`, 'error');
          }
          client.send('diagnostics.get', {});
          break;
        }
        case 'backup.import.result': {
          if (payload?.ok) {
            const importedIds = Object.keys(payload?.imported ?? {}).join(', ') || '—';
            const message = `Zaimportowano pamięć: ${importedIds} z data/${payload.file}`;
            setDiagAction({ pending: false, kind: 'import', ok: true, message });
            pushToast(`Pamięć przywrócona z backupu (${importedIds}).`, 'ok');
          } else {
            const detail = String(payload?.detail ?? 'Nie udało się zaimportować pamięci.');
            setDiagAction({ pending: false, kind: 'import', ok: false, message: detail });
            pushToast(`Import pamięci: ${detail}`, 'error');
          }
          client.send('diagnostics.get', {});
          break;
        }
        case 'autonomy.decision': {
          const d = payload as AutonomyDecision;
          setAutonomyLog((prev) => [d, ...prev].slice(0, 12));
          break;
        }
        case 'toast': {
          pushToast(String(payload?.message ?? ''), (payload?.level as ToastLevel) ?? 'info');
          break;
        }
        case 'error': {
          pushToast(`${payload?.message ?? 'Błąd'}${payload?.hint ? ` — ${payload.hint}` : ''}`, 'error');
          break;
        }
        default:
          break;
      }
    };
    client.onEvent(handle);
    client.onStatus((status) => {
      setConn(status);
      if (status === 'offline') {
        setLlmTest((t) => (t?.pending ? { pending: false, ok: false, detail: 'brak połączenia z rdzeniem' } : t));
        setLlmModels((m) =>
          m?.pending ? { ...m, pending: false, ok: false, detail: 'brak połączenia z rdzeniem' } : m,
        );
      }
    });
    client.start();
    window.charmy.ready('panel');

    const offAutomation = window.charmy.onAutomation((msg) => {
      const action = String(msg.action || '');
      if (action === 'ui.global') {
        setModal({ kind: 'global', tab: (msg.tab as GlobalTab) || 'general' });
      } else if (action === 'ui.companion') {
        const companionId = String(msg.companionId || '');
        setModal({ kind: 'companion', companionId, tab: (msg.tab as CompanionTab) || 'persona' });
        if (companionId) client.send('memory.query', { companionId });
      } else if (action === 'ui.close') {
        setModal(null);
      }
    });

    return () => {
      offAutomation();
      client.stop();
      clientRef.current = null;
    };
  }, [pushToast]);

  // ---- derived ----
  const activeCompanion = useMemo(() => {
    if (!snapshot) return null;
    return snapshot.companions.find((c) => c.id === snapshot.activeCompanionId) ?? snapshot.companions[0] ?? null;
  }, [snapshot]);

  const openGlobal = (tab: GlobalTab = 'general') => setModal({ kind: 'global', tab });
  const openCreator = () => {
    setCreatorStatus(null);
    creatorActivateRef.current = true;
    setCreatorOpen(true);
  };
  const submitCreator = (payload: Record<string, unknown>, activate: boolean) => {
    creatorActivateRef.current = activate;
    setCreatorStatus({ pending: true });
    if (!send('pack.create', payload)) {
      setCreatorStatus({ pending: false, ok: false, detail: 'Brak połączenia z rdzeniem.' });
    }
  };
  const openCompanion = (companionId: string, tab: CompanionTab = 'persona') => {
    setMemory(null);
    setLlmTest(null);
    setLlmModels(null);
    setTtsTest(null);
    setModal({ kind: 'companion', companionId, tab });
    send('memory.query', { companionId });
  };

  const updateGlobal = useCallback((patch: Record<string, unknown>) => send('settings.update', { scope: 'global', patch }), [send]);
  const updateCompanion = useCallback(
    (companionId: string, patch: Record<string, unknown>) => send('settings.update', { scope: 'companion', companionId, patch }),
    [send],
  );

  const activate = (id: string) => {
    send('companion.activate', { companionId: id });
  };

  const settings = snapshot?.settings;
  const autonomy = snapshot?.autonomy;

  const llmHealthy = health?.llm?.ok === true;
  const showKeyHint = settings && !settings.opencode?.hasKey && activeCompanion?.llm.provider === 'opencode-go';

  return (
    <div className="app ww-app">
      <div className="ww-bg" aria-hidden="true">
        <span className="ww-orbit ww-orbit-1" />
        <span className="ww-orbit ww-orbit-2" />
        <span className="ww-starfield" />
        <span className="ww-scanline" />
      </div>
      <header className="topbar">
        <div className="brand">
          <div className="logo" aria-hidden="true">
            <span className="logo-glyph">C</span>
          </div>
          <div className="brand-text">
            <h1>Charmy</h1>
            <p>Resonance terminal</p>
          </div>
        </div>
        <nav className="ww-nav" aria-label="Główna nawigacja">
          <button
            type="button"
            className="ww-nav-item active"
            onClick={() => document.querySelector('.main')?.scrollTo({ top: 0, behavior: 'smooth' })}
          >
            Terminal
          </button>
          <button type="button" className="ww-nav-item" onClick={() => openGlobal('packs')}>
            Postacie
          </button>
          <button type="button" className="ww-nav-item" onClick={() => openGlobal('diagnostics')}>
            Diagnostyka
          </button>
          <button type="button" className="ww-nav-item" onClick={() => openGlobal('general')}>
            Ustawienia
          </button>
        </nav>
        <div className="top-actions">
          {activeCompanion && (
            <div className="active-chip" title="Aktywna postać na pulpicie">
              <span className="active-dot" />
              {activeCompanion.name}
            </div>
          )}
          <span className={`status-pill ${conn === 'online' ? 'ok' : conn === 'connecting' ? 'wait' : 'off'}`}>
            <span className="dot" />
            {conn === 'online' ? 'Core online' : conn === 'connecting' ? 'Łączenie…' : 'Core offline'}
          </span>
          <button className="btn ww-admin-btn" onClick={() => openGlobal('general')}>
            <span aria-hidden="true">⚙</span> Panel admina
          </button>
          <button className="btn ghost" onClick={() => window.charmy.hidePanel()} title="Ukryj panel (zostaje w tray)">
            Ukryj
          </button>
        </div>
      </header>

      <main className="main">
        {conn !== 'online' && (
          <div className="banner warn">
            <span className="banner-icon">…</span>
            <div>
              <strong>Łączenie z rdzeniem Charmy…</strong>
              <div className="muted">Rdzeń (Python) startuje razem z aplikacją. Pierwsze uruchomienie może potrwać kilka sekund.</div>
            </div>
          </div>
        )}

        {showKeyHint && (
          <div className="banner">
            <span className="banner-icon">!</span>
            <div>
              <strong>{activeCompanion?.name} ma ustawiony mózg OpenCode Go, ale brakuje klucza API.</strong>
              <div className="muted">Dodaj klucz w ustawieniach globalnych albo przełącz postać na lokalną Ollamę w ustawieniach postaci.</div>
            </div>
            <button className="btn small primary" onClick={() => openGlobal('api')}>
              Dodaj klucz
            </button>
          </div>
        )}

        {snapshot && snapshot.companions.length === 0 && conn === 'online' && (
          <div className="banner warn">
            <span className="banner-icon">!</span>
            <div>
              <strong>Nie znaleziono żadnych paczek postaci.</strong>
              <div className="muted">Użyj kreatora „Nowa postać” albo zaimportuj paczkę ZIP w panelu administracyjnym.</div>
            </div>
            <button className="btn small primary" onClick={openCreator}>
              + Nowa postać
            </button>
          </div>
        )}

        <section className="ww-hero">
          <div className="ww-hero-copy">
            <div className="ww-kicker">
              <span className="ww-kicker-mark">◆</span> TERMINAL // PUNKTY REZONANSU
            </div>
            <h2>Obudź nowy rezonans</h2>
            <p>
              Każda postać to osobny rdzeń: awatar, osobowość, głos, pamięć i mózg. Wybierz aktywną towarzyszkę albo stwórz nową
              i dodaj ją do terminala.
            </p>
            <div className="ww-hero-actions">
              <button type="button" className="btn primary ww-primary" onClick={openCreator} data-open-creator="hero">
                ✦ Nowa postać
              </button>
              <button type="button" className="btn ghost" onClick={() => openGlobal('packs')}>
                Centrum paczek
              </button>
              <button type="button" className="btn ghost" onClick={() => openGlobal('diagnostics')}>
                Diagnostyka
              </button>
            </div>
          </div>
          <div className="ww-hero-metrics">
            <div className="ww-metric">
              <span className="ww-metric-label">AKTYWNY REZONANS</span>
              <strong>{activeCompanion?.name ?? '—'}</strong>
              <small>{activeCompanion ? `${providerLabel(activeCompanion.llm.provider)} · ${activeCompanion.voice.engine}` : 'brak aktywnej postaci'}</small>
            </div>
            <div className="ww-metric">
              <span className="ww-metric-label">REZONATORY</span>
              <strong>{snapshot?.companions.length ?? '—'}</strong>
              <small>paczki w terminalu</small>
            </div>
            <div className="ww-metric">
              <span className="ww-metric-label">MÓZG</span>
              <strong>{health?.llm?.ok ? 'GOTOWY' : health?.llm ? 'OFFLINE' : '…'}</strong>
              <small>{health?.llm?.model || 'sprawdzanie silnika'}</small>
            </div>
            <div className="ww-metric">
              <span className="ww-metric-label">GŁOS / SŁUCH</span>
              <strong>{health?.tts?.ok && health?.asr?.ok ? 'GOTOWE' : health?.tts?.ok || health?.asr?.ok ? 'CZĘŚCIOWO' : '…'}</strong>
              <small>Qwen3-TTS · VoxCPM2 · whisper</small>
            </div>
          </div>
        </section>

        <section className="ww-section">
          <div className="section-head">
            <div>
              <div className="ww-section-kicker">01 // REZONATORY</div>
              <h2>Postacie</h2>
              <span>Wybierz, kto ma być teraz na pulpicie. Każda ma własną osobowość, głos, pamięć i mózg.</span>
            </div>
            <div className="ww-section-tools">
              <span className="ww-count">{snapshot?.companions.length ?? 0} na pokładzie</span>
              <button type="button" className="btn small primary ww-primary" onClick={openCreator} data-open-creator="section">
                + Nowa postać
              </button>
            </div>
          </div>
          <div className="cards ww-cards">
            {snapshot?.companions.map((c) => (
              <CharacterCard
                key={c.id}
                companion={c}
                onActivate={() => activate(c.id)}
                onSettings={() => openCompanion(c.id, 'persona')}
              />
            ))}
            <button type="button" className="char-card ww-resonator ww-add-card" onClick={openCreator} data-open-creator="card" title="Utwórz nową postać">
              <div className="ww-add-art">
                <span className="ww-add-plus">+</span>
                <span className="type-badge">NOWY SLOT</span>
              </div>
              <div className="char-body">
                <div className="ww-card-id">CONVENE // KREATOR</div>
                <h3>Nowa postać</h3>
                <p className="tagline">
                  Zdefiniuj imię, awatar, archetyp, głos i mózg. Charmy wygeneruje paczkę, personę, przykłady i reakcje na dotyk.
                </p>
                <div className="ww-add-points">
                  <span>01 Tożsamość</span>
                  <span>02 Awatar</span>
                  <span>03 Osobowość</span>
                  <span>04 Głos i mózg</span>
                </div>
                <div className="char-actions">
                  <span className="btn small primary ww-primary">✦ Otwórz kreator</span>
                </div>
              </div>
            </button>
          </div>
        </section>

        <section className="lower">
          <div className="panel-card ww-panel">
            <div className="card-head">
              <div>
                <div className="ww-section-kicker">02 // DIAGNOSTYKA SILNIKÓW</div>
                <h3>Silniki rezonansu</h3>
              </div>
              <button className="btn small ghost" onClick={() => openGlobal('engines')}>
                Szczegóły
              </button>
            </div>
            <div className="engine-list">
              <EngineRow
                name="Mózg (LLM)"
                ok={health?.llm?.ok}
                detail={
                  health?.llm
                    ? `${providerLabel(health.llm.provider ?? '')}${health.llm.model ? ` · ${health.llm.model}` : ''}${health.llm.detail ? ` — ${health.llm.detail}` : ''}`
                    : 'sprawdzanie…'
                }
              />
              <EngineRow name="Głos (TTS)" ok={health?.tts?.ok} detail={health?.tts?.detail ?? 'ładowany na żądanie'} />
              <EngineRow name="Słuch (ASR)" ok={health?.asr?.ok} detail={health?.asr?.detail ?? 'faster-whisper (opcjonalny)'} />
            </div>
          </div>

          <div className="panel-card ww-panel" data-autonomy="card">
            <div className="card-head">
              <div>
                <div className="ww-section-kicker">03 // AUTONOMIA</div>
                <h3>Rytm obecności</h3>
              </div>
              <div className="btn-row">
                {autonomy?.focusMode && autonomy.focusMode !== 'off' && (
                  <span className="mini-badge warn" data-autonomy="focus-badge">
                    tryb: {FOCUS_LABELS[autonomy.focusMode] ?? autonomy.focusMode}
                  </span>
                )}
                {settings?.autonomy?.master === false ? (
                  <span className="mini-badge off">wyłączona</span>
                ) : autonomy?.dndUntil ? (
                  <span className="mini-badge warn">DND do {new Date(autonomy.dndUntil).toLocaleTimeString('pl-PL', { hour: '2-digit', minute: '2-digit' })}</span>
                ) : autonomy?.muted ? (
                  <span className="mini-badge warn">wyciszona</span>
                ) : (
                  <span className="mini-badge ok">czuwa</span>
                )}
              </div>
            </div>
            <div className="dnd-row">
              <span className="muted">Nie przeszkadzać:</span>
              {[15, 30, 60].map((m) => (
                <button key={m} className="btn small ghost" onClick={() => send('autonomy.dnd', { minutes: m })}>
                  {m} min
                </button>
              ))}
              {autonomy?.dndUntil && (
                <button className="btn small ghost" onClick={() => send('autonomy.dnd', { minutes: 0 })}>
                  Wyłącz DND
                </button>
              )}
            </div>
            {autonomyLog.length === 0 ? (
              <div className="muted small-note">Brak zapisanych decyzji. Gdy postać sama zdecyduje się odezwać (albo przemilczeć), zobaczysz to tutaj — także po restarcie (historia z <span className="mono">autonomy.jsonl</span>).</div>
            ) : (
              <ul className="decision-list" data-autonomy="history">
                {autonomyLog.slice(0, 6).map((d, i) => (
                  <li key={`${d.at}-${i}`} data-autonomy-decision={i}>
                    <span className={`decision-badge ${d.speak ? 'speak' : 'silent'}`}>{d.speak ? 'odezwała się' : 'milczy'}</span>
                    <span className="decision-trigger">{d.trigger}</span>
                    <span className="decision-reason">{d.reason}</span>
                    {d.at ? <span className="decision-time">{String(d.at).slice(11, 16)}</span> : null}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>
      </main>

      {modal?.kind === 'global' && settings && (
        <GlobalSettingsModal
          snapshot={snapshot!}
          settings={settings}
          health={health}
          tab={modal.tab}
          onTab={(tab) => setModal({ kind: 'global', tab })}
          onClose={() => setModal(null)}
          updateGlobal={updateGlobal}
          send={send}
          pushToast={pushToast}
          diagnostics={diagnostics}
          diagAction={diagAction}
          onDiagnosticsRefresh={requestDiagnostics}
          onExportLogs={requestExportLogs}
          onMemoryBackup={requestMemoryBackup}
          onMemoryImport={requestMemoryImport}
          packList={packList}
          packAction={packAction}
          packPreview={packPreview}
          onPacksRefresh={requestPacksList}
          onPackExport={requestPackExport}
          onPackFileSelected={requestPackInspect}
          onPackImport={requestPackImport}
          onPackCancelPreview={cancelPackPreview}
          onOpenCreator={() => {
            setModal(null);
            openCreator();
          }}
        />
      )}

      {modal?.kind === 'companion' && snapshot && (
        <CompanionSettingsModal
          companion={snapshot.companions.find((c) => c.id === modal.companionId) ?? snapshot.companions[0]}
          settings={snapshot.settings}
          memory={memory && memory.companionId === modal.companionId ? memory : null}
          tab={modal.tab}
          onTab={(tab) => {
            setModal({ kind: 'companion', companionId: modal.companionId, tab });
            if (tab === 'memory') send('memory.query', { companionId: modal.companionId });
          }}
          onClose={() => setModal(null)}
          updateCompanion={updateCompanion}
          updateGlobal={updateGlobal}
          send={send}
          llmTest={llmTest}
          llmModels={llmModels}
          ttsTest={ttsTest}
          setLlmTest={setLlmTest}
          setLlmModels={setLlmModels}
          setTtsTest={setTtsTest}
          personaData={personaData}
          personaDraft={personaDraft}
          personaPreview={personaPreview}
          personaTest={personaTest}
          personaAction={personaAction}
          onPersonaLoad={loadPersona}
          onPersonaDraftChange={patchPersonaDraft}
          onPersonaPreview={requestPersonaPreview}
          onPersonaTest={requestPersonaTest}
          onPersonaSave={requestPersonaSave}
          avatarModels={avatarModels}
          onAvatarModelsRefresh={requestAvatarModels}
          voicePrep={voicePrep}
          voiceSample={voiceSample}
          voiceSaveResult={voiceSaveResult}
          onVoiceWizardReset={resetVoiceWizard}
        />
      )}

      {creatorOpen && (
        <CharacterCreatorModal
          existingIds={(snapshot?.companions ?? []).map((c) => c.id)}
          status={creatorStatus}
          onClose={() => {
            if (creatorStatus?.pending) return;
            setCreatorOpen(false);
            setCreatorStatus(null);
          }}
          onSubmit={submitCreator}
        />
      )}

      <div className="toasts" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} className={`toast ${t.level}`}>
            <span className="toast-icon">{t.level === 'ok' ? '✓' : t.level === 'error' ? '✕' : t.level === 'warn' ? '!' : 'i'}</span>
            <span>{t.message}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Cards & rows
// ---------------------------------------------------------------------------

function CharacterCard({ companion, onActivate, onSettings }: { companion: Companion; onActivate: () => void; onSettings: () => void }) {
  const initial = companion.name.trim().charAt(0).toUpperCase() || '?';
  const typeLabel = companion.avatar.type === 'vrm' ? 'VRM 3D' : 'Live2D';
  const engineShort = companion.voice.engine === 'voxcpm2' ? 'VoxCPM2' : 'Qwen3-TTS';
  return (
    <article className={`char-card ww-resonator ${companion.active ? 'active' : ''}`}>
      <div className={`char-art type-${companion.avatar.type}`}>
        <span className="art-halo" aria-hidden="true" />
        <span className="ww-card-stars" aria-hidden="true">
          ✦ ✦ ✦ ✦ ✦
        </span>
        <span className="monogram" aria-hidden="true">
          {initial}
        </span>
        <span className="type-badge">{typeLabel}</span>
        {companion.active && <span className="active-ribbon">na pulpicie</span>}
        <span className="ww-art-wave" aria-hidden="true" />
      </div>
      <div className="char-body">
        <div className="ww-card-id">
          RESONATOR // {companion.id.toUpperCase()}
          {companion.active && <span className="ww-card-live">● LIVE</span>}
        </div>
        <div className="char-title">
          <h3>{companion.name}</h3>
          {!companion.adult && <span className="tag-soft">canon</span>}
        </div>
        <p className="tagline">{companion.tagline}</p>
        <div className="ww-card-stats">
          <div title="Mózg">
            <span className="ww-stat-k">MÓZG</span>
            <span className="ww-stat-v">✦ {providerLabel(companion.llm.provider)}</span>
            <small>{companion.llm.model}</small>
          </div>
          <div title="Głos">
            <span className="ww-stat-k">GŁOS</span>
            <span className="ww-stat-v">♪ {engineShort}</span>
            <small>{companion.voice.mode === 'clone' ? 'klon zero-shot' : 'placeholder'}</small>
          </div>
        </div>
        <div className="chips">
          <span className="chip" title="Język dymka">
            💬 {bubbleLanguageLabel(companion.bubble.language)}
          </span>
          <span className="chip" title="Relacja">
            ♡ {RELATION_LABELS[companion.relationship.mode] ?? companion.relationship.mode}
          </span>
        </div>
        <div className="char-actions">
          <button className={`btn ${companion.active ? 'active' : 'primary ww-primary'}`} onClick={onActivate} disabled={companion.active}>
            {companion.active ? '● Aktywna' : 'Uruchom'}
          </button>
          <button className="btn ghost" onClick={onSettings}>
            Ustawienia postaci
          </button>
        </div>
      </div>
    </article>
  );
}

function EngineRow({ name, ok, detail }: { name: string; ok?: boolean; detail: string }) {
  return (
    <div className="engine-row">
      <span className={`dot ${ok === true ? 'ok' : ok === false ? 'off' : 'idle'}`} />
      <div className="engine-text">
        <div className="engine-name">{name}</div>
        <div className="engine-detail" title={detail}>
          {detail}
        </div>
      </div>
      <span className={`engine-state ${ok === true ? 'ok' : ok === false ? 'off' : 'idle'}`}>{ok === true ? 'gotowe' : ok === false ? 'niedostępne' : '—'}</span>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Global settings modal
// ---------------------------------------------------------------------------

function ModalShell({
  title,
  subtitle,
  tabs,
  activeTab,
  onTab,
  onClose,
  children,
}: {
  title: string;
  subtitle?: string;
  tabs: { id: string; label: string }[];
  activeTab: string;
  onTab: (id: string) => void;
  onClose: () => void;
  children: React.ReactNode;
}) {
  return (
    <div
      className="modal-backdrop"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="modal ww-modal" role="dialog" aria-modal="true">
        <div className="ww-modal-topline" aria-hidden="true">
          <span>CHARMYS // SYSTEM TERMINAL</span>
          <span>RESONANCE INTERFACE</span>
        </div>
        <div className="modal-header">
          <div>
            <div className="ww-modal-kicker">TERMINAL // KONFIGURACJA</div>
            <h2>{title}</h2>
            {subtitle && <div className="modal-sub">{subtitle}</div>}
          </div>
          <button className="modal-close" onClick={onClose} aria-label="Zamknij">
            ✕
          </button>
        </div>
        <div className="tabs ww-tabs">
          {tabs.map((t, i) => (
            <button key={t.id} className={`tab ${activeTab === t.id ? 'active' : ''}`} onClick={() => onTab(t.id)}>
              <span className="ww-tab-num">{String(i + 1).padStart(2, '0')}</span>
              {t.label}
            </button>
          ))}
        </div>
        <div className="modal-body">{children}</div>
      </div>
    </div>
  );
}

function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <div className="field">
      <label>{label}</label>
      {children}
      {hint && <div className="field-hint">{hint}</div>}
    </div>
  );
}

function GlobalSettingsModal({
  snapshot,
  settings,
  health,
  tab,
  onTab,
  onClose,
  updateGlobal,
  send,
  pushToast,
  diagnostics,
  diagAction,
  onDiagnosticsRefresh,
  onExportLogs,
  onMemoryBackup,
  onMemoryImport,
  packList,
  packAction,
  packPreview,
  onPacksRefresh,
  onPackExport,
  onPackFileSelected,
  onPackImport,
  onPackCancelPreview,
  onOpenCreator,
}: {
  snapshot: Snapshot;
  settings: Settings;
  health: Health | null;
  tab: GlobalTab;
  onTab: (tab: GlobalTab) => void;
  onClose: () => void;
  updateGlobal: (patch: Record<string, unknown>) => void;
  send: (type: string, payload?: Record<string, unknown>) => boolean;
  pushToast: (message: string, level?: ToastLevel) => void;
  diagnostics: DiagnosticsInfo | null;
  diagAction: DiagAction | null;
  onDiagnosticsRefresh: () => void;
  onExportLogs: () => void;
  onMemoryBackup: () => void;
  onMemoryImport: (file: string) => void;
  packList: PackSummary[] | null;
  packAction: PackAction | null;
  packPreview: PackInspectPreview | null;
  onPacksRefresh: () => void;
  onPackExport: (companionId: string) => void;
  onPackFileSelected: (fileName: string, dataBase64: string) => void;
  onPackImport: (overwrite: boolean) => void;
  onPackCancelPreview: () => void;
  onOpenCreator: () => void;
}) {
  const [apiKey, setApiKey] = useState('');
  const [confirming, setConfirming] = useState(false);
  const [hourly, setHourly] = useState(String(settings.autonomy?.hourlyBudget ?? 3));
  const [daily, setDaily] = useState(String(settings.autonomy?.dailyBudget ?? 12));
  const [pendingImport, setPendingImport] = useState<string | null>(null);
  const [overwriteOk, setOverwriteOk] = useState(false);
  const [fileError, setFileError] = useState<string | null>(null);
  const [autostart, setAutostart] = useState<AutostartInfo | null>(null);
  const [autostartBusy, setAutostartBusy] = useState(false);
  useEffect(() => {
    if (tab !== 'general') return;
    let cancelled = false;
    window.charmy
      .getAutostart?.()
      .then((info) => {
        if (!cancelled) setAutostart(info);
      })
      .catch(() => {
        if (!cancelled) setAutostart({ enabled: false, path: '', exec: '', menuEntry: false, menuPath: '', detail: 'brak IPC' });
      });
    return () => {
      cancelled = true;
    };
  }, [tab]);
  const toggleAutostart = async (enabled: boolean) => {
    setAutostartBusy(true);
    try {
      const info = await window.charmy.setAutostart?.(enabled);
      if (info) {
        setAutostart(info);
        if (info.ok === false) pushToast(`Autostart: ${info.detail ?? 'błąd zapisu'}`, 'error');
        else pushToast(info.enabled ? 'Autostart włączony — Charmy wystartuje przy następnym logowaniu.' : 'Autostart wyłączony.', 'ok');
      }
    } catch {
      pushToast('Nie udało się zmienić autostartu.', 'error');
    } finally {
      setAutostartBusy(false);
    }
  };
  useEffect(() => {
    setHourly(String(settings.autonomy?.hourlyBudget ?? 3));
    setDaily(String(settings.autonomy?.dailyBudget ?? 12));
  }, [settings.autonomy?.hourlyBudget, settings.autonomy?.dailyBudget]);
  useEffect(() => {
    if (tab === 'diagnostics') onDiagnosticsRefresh();
    if (tab === 'packs') onPacksRefresh();
  }, [tab, onDiagnosticsRefresh, onPacksRefresh]);
  useEffect(() => {
    setOverwriteOk(false);
    setFileError(null);
  }, [packPreview?.id, packPreview?.source, packPreview?.name]);

  const onPickPackFile = async (input: HTMLInputElement): Promise<void> => {
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    if (!file.name.toLowerCase().endsWith('.zip')) {
      setFileError('Wybierz plik ZIP z paczką companiona (.zip).');
      return;
    }
    if (file.size > 2_000_000) {
      setFileError(`Plik paczki jest za duży (${formatBytes(file.size)}; limit 2 MB).`);
      return;
    }
    setFileError(null);
    try {
      const buf = new Uint8Array(await file.arrayBuffer());
      onPackFileSelected(file.name, bytesToBase64(buf));
    } catch (err) {
      setFileError(`Nie udało się odczytać pliku: ${String(err)}`);
    }
  };

  const tabs: { id: GlobalTab; label: string }[] = [
    { id: 'general', label: 'Ogólne' },
    { id: 'api', label: 'Mózg i API' },
    { id: 'autonomy', label: 'Autonomia' },
    { id: 'engines', label: 'Silniki' },
    { id: 'privacy', label: 'Prywatność' },
    { id: 'diagnostics', label: 'Diagnostyka' },
    { id: 'packs', label: 'Paczki' },
  ];
  const diagBusy = !!diagAction?.pending;

  const saveKey = () => {
    const key = apiKey.trim();
    if (!key) {
      pushToast('Wklej klucz API OpenCode.', 'warn');
      return;
    }
    send('apikey.set', { provider: 'opencode', key });
    setApiKey('');
    pushToast('Klucz OpenCode zapisany lokalnie (data/secrets.json).', 'ok');
  };

  const dndActive = snapshot.autonomy?.dndUntil && new Date(snapshot.autonomy.dndUntil).getTime() > Date.now();

  return (
    <ModalShell title="Panel administracyjny" subtitle="Centrum sterowania Charmy — ustawienia globalne, silniki, autonomia, paczki i diagnostyka." tabs={tabs} activeTab={tab} onTab={(t) => onTab(t as GlobalTab)} onClose={onClose}>
      {tab === 'general' && (
        <>
          <div className="field-row">
            <Field label="Domyślny język dymka" hint="Postać zawsze mówi po japońsku — to ustawia tylko język tekstu w dymku (i pole gloss z LLM).">
              <select value={settings.bubbleLanguage} onChange={(e) => updateGlobal({ bubbleLanguage: e.target.value })}>
                <option value="en">English</option>
                <option value="pl">Polski</option>
                <option value="ja">日本語 (dymek pokazuje japoński tekst)</option>
              </select>
            </Field>
            <Field label="Język rozmowy (ASR)" hint="Auto wykrywa polski, angielski i japoński. Możesz też wymusić jeden język.">
              <select value={settings.asrLanguage} onChange={(e) => updateGlobal({ asrLanguage: e.target.value })}>
                <option value="auto">Auto (PL / EN / JA)</option>
                <option value="pl">Polski</option>
                <option value="en">English</option>
                <option value="ja">日本語</option>
              </select>
            </Field>
          </div>
          <div className="field-row">
            <Field label="Klawisz push-to-talk" hint="Przytrzymaj, mów, puść. Działa globalnie, gdy overlay nie ma fokusa. Zmiana działa od razu.">
              <select value={settings.pttHotkey} onChange={(e) => updateGlobal({ pttHotkey: e.target.value })}>
                {HOTKEYS.map((k) => (
                  <option key={k} value={k}>
                    {k === 'RightCtrl' ? 'Prawy Ctrl' : k === 'Space' ? 'Spacja' : k}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Zachowanie przy starcie">
              <div className="static-value">Panel otwiera się na starcie · zamknięcie chowa go do zasobnika (tray)</div>
            </Field>
          </div>
          <div className="field-row" data-autostart="card">
            <Field
              label="Autostart przy logowaniu (XDG)"
              hint={
                autostart
                  ? `Wpis: ${autostart.path || '—'} — tworzony i usuwany przez aplikację (XDG_CONFIG_HOME/autostart/charmy.desktop).`
                  : 'Sprawdzam stan…'
              }
            >
              <Toggle
                checked={!!autostart?.enabled}
                onChange={(v) => void toggleAutostart(v)}
                label={autostart?.enabled ? 'Włączony' : 'Wyłączony'}
                disabled={!autostart || autostartBusy}
              />
            </Field>
            <Field label="Wpis w menu aplikacji (.desktop)" hint="Menu systemowe i ikonę instaluje scripts/install-desktop.sh (--uninstall usuwa). Wpis autostartu można też przełączać z terminala.">
              <div className="static-value" data-autostart="menu">
                {autostart
                  ? autostart.menuEntry
                    ? `zainstalowany (${autostart.menuPath})`
                    : 'niezainstalowany — uruchom scripts/install-desktop.sh'
                  : 'sprawdzam…'}
              </div>
            </Field>
          </div>
          {autostart && (
            <div className="info-box" data-autostart="exec">
              <strong>Polecenie autostartu:</strong> <span className="mono">{autostart.exec}</span>
              {autostart.ok === false && autostart.detail ? (
                <span className="voice-error"> — błąd zapisu: {autostart.detail}</span>
              ) : null}
              <div className="field-hint">
                Przy logowaniu Charmy wystartuje z panelem (można go zamknąć do zasobnika). Terminal:{' '}
                <span className="mono">scripts/install-desktop.sh --autostart | --no-autostart | --uninstall</span>.
              </div>
            </div>
          )}
          <div className="info-box">
            <strong>Jak to działa:</strong> wpisz tekst w pasku na overlayu (ikona 💬) albo przytrzymaj <span className="kbd">{settings.pttHotkey}</span>, żeby mówić. Głos odpowiedzi jest zawsze japoński.
          </div>
        </>
      )}

      {tab === 'api' && (
        <>
          <div className="info-box">
            <strong>OpenCode Go</strong> — mózg w chmurze dla wybranych postaci. Klucz personalny utwórz w{' '}
            <a href="https://opencode.ai/console" onClick={(e) => { e.preventDefault(); window.charmy.openExternal('https://opencode.ai/console'); }}>
              OpenCode Console
            </a>
            . Subskrypcja Go jest zaprojektowana pod agentów kodujących — jeśli dostaniesz limit, przełącz postać na Ollamę.
          </div>
          <Field label="Klucz API OpenCode (personal API key)" hint={settings.opencode?.hasKey ? `Zapisany klucz: ${settings.opencode.apiKeyMasked || '••••••••'}` : 'Brak zapisanego klucza. Wpisz go i zapisz — trafi do data/secrets.json z uprawnieniami 0600.'}>
            <div className="inline-row">
              <input
                type="password"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder={settings.opencode?.hasKey ? 'Wklej nowy klucz, aby zastąpić…' : 'sk-…'}
                autoComplete="off"
                spellCheck={false}
              />
              <button className="btn primary" onClick={saveKey}>
                Zapisz klucz
              </button>
            </div>
          </Field>
          <div className="field-row">
            <Field label="Endpoint OpenCode Go">
              <div className="static-value mono">{settings.opencode?.baseUrl || 'https://opencode.ai/inference/go'}</div>
            </Field>
            <Field label="Status klucza">
              <div className="static-value">
                {settings.opencode?.hasKey ? <span className="mini-badge ok">klucz zapisany</span> : <span className="mini-badge off">brak klucza</span>}
              </div>
            </Field>
          </div>
          <div className="info-box">
            <strong>Ollama (lokalnie):</strong> zawsze dostępna jako alternatywa — bez klucza i bez kosztów. Wybór providera i modelu dla każdej postaci znajdziesz w „Ustawienia postaci → Mózg”. Test połączenia również tam.
          </div>
        </>
      )}

      {tab === 'autonomy' && (
        <>
          <div className="setting-line">
            <div>
              <div className="setting-title">Autonomia włączona</div>
              <div className="field-hint">Master switch dla samodzielnego odzywania się (powitania, komentarze, powroty). Wyłączenie nie blokuje odpowiedzi na Twoje wiadomości.</div>
            </div>
            <Toggle checked={settings.autonomy?.master !== false} onChange={(v) => updateGlobal({ autonomy: { master: v } })} />
          </div>
          <div className="setting-line">
            <div>
              <div className="setting-title">Wycisz mowę autonomiczną</div>
              <div className="field-hint">Postać nadal może reagować wyrazem twarzy, ale nie odezwie się sama z siebie.</div>
            </div>
            <Toggle checked={!!snapshot.autonomy?.muted} onChange={(v) => send('autonomy.mute', { muted: v })} />
          </div>
          <div className="setting-line">
            <div>
              <div className="setting-title">Nie przeszkadzać (DND)</div>
              <div className="field-hint">{dndActive ? `Aktywne do ${new Date(snapshot.autonomy.dndUntil!).toLocaleTimeString('pl-PL', { hour: '2-digit', minute: '2-digit' })}.` : 'Tymczasowo wycisza autonomię.'}</div>
            </div>
            <div className="btn-row">
              {[15, 30, 60].map((m) => (
                <button key={m} className="btn small ghost" onClick={() => send('autonomy.dnd', { minutes: m })}>
                  {m} min
                </button>
              ))}
              {dndActive && (
                <button className="btn small ghost" onClick={() => send('autonomy.dnd', { minutes: 0 })}>
                  Wyłącz
                </button>
              )}
            </div>
          </div>
          <div className="setting-line" data-autonomy="focus-setting">
            <div>
              <div className="setting-title">Tryb skupienia</div>
              <div className="field-hint">
                <strong>Praca</strong> i <strong>nauka</strong> wyciszają start, bezczynność, późną noc i aplikacje (zostają zaległe wątki i powrót po długiej przerwie; nauka dopuszcza też późną noc); <strong>relaks</strong> zwiększa szansę odezwania się z bezczynności (+15%) i pozwala na cieplejszy ton. Dyrektor dostaje instrukcję trybu w prompcie.
              </div>
            </div>
            <div className="btn-row focus-modes">
              {(['off', 'work', 'study', 'relax'] as const).map((mode) => {
                const active = (settings.autonomy?.focusMode ?? 'off') === mode;
                return (
                  <button
                    key={mode}
                    data-autonomy-focus={mode}
                    className={`btn small ${active ? 'primary' : 'ghost'}`}
                    aria-pressed={active}
                    onClick={() => updateGlobal({ autonomy: { focusMode: mode } })}
                  >
                    {FOCUS_LABELS[mode]}
                  </button>
                );
              })}
            </div>
          </div>
          <div className="field-row">
            <Field label="Budżet odzywek na godzinę">
              <DraftInput
                value={hourly}
                onCommit={(v) => {
                  const n = Math.max(0, Math.min(20, Number(v) || 0));
                  setHourly(String(n));
                  updateGlobal({ autonomy: { hourlyBudget: n } });
                }}
              />
            </Field>
            <Field label="Budżet odzywek na dzień">
              <DraftInput
                value={daily}
                onCommit={(v) => {
                  const n = Math.max(0, Math.min(100, Number(v) || 0));
                  setDaily(String(n));
                  updateGlobal({ autonomy: { dailyBudget: n } });
                }}
              />
            </Field>
          </div>
          <div className="field-row">
            <Field label="Minimalny odstęp między odzywkami (s)" hint="Po każdej autonomicznej wypowiedzi kolejna nie nastąpi wcześniej niż po tym czasie — bez względu na trigger (domyślnie 900 s = 15 min).">
              <div data-autonomy="min-gap">
                <DraftInput
                  value={String(settings.autonomy?.minGapS ?? 900)}
                  onCommit={(v) => {
                    const n = Math.max(0, Math.min(86400, Number(v) || 0));
                    updateGlobal({ autonomy: { minGapS: n } });
                  }}
                />
              </div>
            </Field>
            <Field label="Próg bezczynności (s)" hint="Po ilu sekundach bezczynności może zadziałać trigger idle (domyślnie 900 s).">
              <DraftInput
                value={String(settings.autonomy?.idleThresholdS ?? 900)}
                onCommit={(v) => {
                  const n = Math.max(60, Math.min(86400, Number(v) || 900));
                  updateGlobal({ autonomy: { idleThresholdS: n } });
                }}
              />
            </Field>
          </div>
          <div className="info-box">Domyślnie postać milczy, chyba że ma coś sensownego do powiedzenia. Dyrektor widzi ostatnie decyzje (z <span className="mono">data/logs/autonomy.jsonl</span>), żeby się nie powtarzać; trigger <span className="mono">idle</span> nie odzywa się w ciągu 7 minut po Twojej wiadomości. Każda decyzja (również „milczę”) jest logowana w panelu „Autonomia” i w <span className="mono">data/logs/autonomy.jsonl</span>.</div>
        </>
      )}

      {tab === 'engines' && (
        <>
          <div className="engine-list big">
            <EngineRow
              name="Mózg (LLM)"
              ok={health?.llm?.ok}
              detail={health?.llm ? `${providerLabel(health.llm.provider ?? '')} · ${health.llm.model ?? ''} ${health.llm.detail ? `— ${health.llm.detail}` : ''}` : 'sprawdzanie…'}
            />
            <EngineRow name="Głos (TTS · Qwen3-TTS)" ok={health?.tts?.ok} detail={health?.tts?.detail ?? 'worker ładowany na żądanie; pierwsza synteza może potrwać dłużej'} />
            <EngineRow name="Słuch (ASR · faster-whisper)" ok={health?.asr?.ok} detail={health?.asr?.detail ?? 'opcjonalny — zainstaluj faster-whisper w środowisku core, aby włączyć PTT'} />
          </div>
          <div className="info-box">
            <strong>Głos</strong> działa w osobnym procesie (<span className="mono">services/tts-qwen</span>), uruchamianym przez rdzeń przy pierwszej syntezie. Klipy referencyjne i próbki zostają w <span className="mono">data/voices/</span> i nigdy nie trafiają do repozytorium.
          </div>
        </>
      )}

      {tab === 'privacy' && (
        <>
          <div className="privacy-grid">
            <div className="info-box ok">
              <strong>Zostaje na Twoim komputerze</strong>
              <ul>
                <li>dźwięk mikrofonu i nagrania PTT (przetwarzane lokalnie przez ASR),</li>
                <li>klipy referencyjne głosu i model TTS,</li>
                <li>pamięć (SQLite), embeddingi, stan relacji,</li>
                <li>historia rozmów i logi,</li>
                <li>klucz API w <span className="mono">data/secrets.json</span> (0600).</li>
              </ul>
            </div>
            <div className="info-box warn">
              <strong>Wychodzi do chmury tylko w trybie OpenCode</strong>
              <ul>
                <li>tekst promptu: persona, wybrane wspomnienia, ostatnie tury, Twoja wiadomość,</li>
                <li>kontekst: pora dnia, klasa aktywnej aplikacji (gdy autonomia włączona).</li>
              </ul>
              <div className="field-hint">Audio, klipy głosu i embeddingi nigdy nie są wysyłane. W trybie Ollama wszystko zostaje lokalnie.</div>
            </div>
          </div>
          <div className="setting-line">
            <div>
              <div className="setting-title">Podgląd ekranu (M2, domyślnie wyłączony)</div>
              <div className="field-hint">Zrzuty ekranu dla modelu wizyjnego będą wymagać wyraźnej zgody — na razie funkcja nie jest aktywna. Ustawienie możesz już teraz zostawić wyłączone.</div>
            </div>
            <Toggle checked={!!settings.privacy?.screenCapture} onChange={(v) => updateGlobal({ privacy: { screenCapture: v } })} />
          </div>
          <div className="setting-line danger-zone">
            <div>
              <div className="setting-title">Dane aplikacji</div>
              <div className="field-hint">Pamięć każdej postaci czyścisz osobno w „Ustawienia postaci → Pamięć”. Katalog danych: <span className="mono">data/</span> (poza repozytorium).</div>
            </div>
            <button
              className="btn small danger"
              onClick={() => {
                if (!confirming) {
                  setConfirming(true);
                  window.setTimeout(() => setConfirming(false), 3500);
                  return;
                }
                setConfirming(false);
                pushToast('Czyszczenie pamięci wszystkich postaci wykonaj w ustawieniach postaci.', 'info');
              }}
            >
              {confirming ? 'Potwierdź ponownie' : 'Jak czyścić dane?'}
            </button>
          </div>
        </>
      )}

      {tab === 'diagnostics' && (
        <>
          <div className="diag-toolbar">
            <button className="btn small" onClick={onDiagnosticsRefresh}>
              Odśwież
            </button>
            <button className="btn small" onClick={onExportLogs} disabled={diagBusy}>
              Eksportuj logi (ZIP)
            </button>
            <button className="btn small primary" onClick={onMemoryBackup} disabled={diagBusy}>
              Backup pamięci
            </button>
            <span className="field-hint">Backupy i eksporty zapisują się lokalnie w <span className="mono">data/</span> (poza repozytorium).</span>
          </div>
          {diagAction?.message && (
            <div className={`info-box ${diagAction.ok === false ? 'warn' : diagAction.ok ? 'ok' : ''}`}>
              {diagAction.pending ? '⏳ ' : diagAction.ok === false ? '⚠ ' : '✓ '}
              {diagAction.message}
            </div>
          )}
          {!diagnostics ? (
            <div className="info-box">Wczytywanie diagnostyki… kliknij „Odśwież”, jeśli dane nie pojawią się same.</div>
          ) : (
            <>
              <div className="diag-grid">
                <div className="diag-card">
                  <h4>System</h4>
                  <div className="diag-kv">
                    <span>Wersja</span>
                    <span className="mono">{diagnostics.app.version}</span>
                  </div>
                  <div className="diag-kv">
                    <span>Python</span>
                    <span className="mono">{diagnostics.app.python}</span>
                  </div>
                  <div className="diag-kv">
                    <span>Platforma</span>
                    <span className="mono">{diagnostics.app.platform}</span>
                  </div>
                  <div className="diag-kv">
                    <span>Rdzeń działa od</span>
                    <span className="mono">{formatUptime(diagnostics.app.uptimeSeconds)}</span>
                  </div>
                  <div className="diag-kv">
                    <span>GPU</span>
                    <span className="mono">
                      {diagnostics.gpu?.available
                        ? `${diagnostics.gpu.name} · ${diagnostics.gpu.usedMb} / ${diagnostics.gpu.totalMb} MB`
                        : 'n/d (brak nvidia-smi)'}
                    </span>
                  </div>
                </div>
                <div className="diag-card">
                  <h4>Dysk (data/)</h4>
                  <div className="diag-kv">
                    <span>Razem</span>
                    <span className="mono">{formatBytes(diagnostics.storage.dataBytes)}</span>
                  </div>
                  <div className="diag-kv">
                    <span>Cache TTS</span>
                    <span className="mono">{formatBytes(diagnostics.storage.ttsCacheBytes)}</span>
                  </div>
                  <div className="diag-kv">
                    <span>Logi</span>
                    <span className="mono">{formatBytes(diagnostics.storage.logsBytes)}</span>
                  </div>
                  <div className="diag-kv">
                    <span>Głosy (refy, próbki)</span>
                    <span className="mono">{formatBytes(diagnostics.storage.voicesBytes)}</span>
                  </div>
                  <div className="diag-kv">
                    <span>Backupy + eksporty</span>
                    <span className="mono">
                      {formatBytes(diagnostics.storage.backupsBytes)} + {formatBytes(diagnostics.storage.exportsBytes)}
                    </span>
                  </div>
                </div>
              </div>

              <div className="engine-list big">
                <EngineRow
                  name="Mózg (LLM)"
                  ok={diagnostics.health.llm?.ok}
                  detail={
                    diagnostics.health.llm
                      ? `${providerLabel(diagnostics.health.llm.provider ?? '')} · ${diagnostics.health.llm.model ?? ''} ${diagnostics.health.llm.detail ? `— ${diagnostics.health.llm.detail}` : ''}`
                      : 'brak danych'
                  }
                />
                <EngineRow name="Głos (TTS)" ok={diagnostics.health.tts?.ok} detail={diagnostics.health.tts?.detail ?? 'brak danych'} />
                <EngineRow name="Słuch (ASR)" ok={diagnostics.health.asr?.ok} detail={diagnostics.health.asr?.detail ?? 'brak danych'} />
              </div>

              <div>
                <h4 className="diag-h">Postacie</h4>
                <table className="diag-table">
                  <thead>
                    <tr>
                      <th>Postać</th>
                      <th>Fakty (aktywne)</th>
                      <th>Epizody</th>
                      <th>Otwarte wątki</th>
                      <th>Baza pamięci</th>
                    </tr>
                  </thead>
                  <tbody>
                    {diagnostics.companions.map((c) => (
                      <tr key={c.id}>
                        <td>
                          <strong>{c.name}</strong> <span className="mono diag-muted">{c.id}</span>
                        </td>
                        <td>
                          {c.facts} ({c.activeFacts})
                        </td>
                        <td>{c.episodes}</td>
                        <td>{c.openLoops}</td>
                        <td>{formatBytes(c.dbBytes)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div>
                <h4 className="diag-h">Logi w data/logs</h4>
                {diagnostics.logs.length === 0 ? (
                  <div className="field-hint">Brak plików logów.</div>
                ) : (
                  <table className="diag-table">
                    <thead>
                      <tr>
                        <th>Plik</th>
                        <th>Rozmiar</th>
                        <th>Ostatnia zmiana (UTC)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {diagnostics.logs.map((log) => (
                        <tr key={log.name}>
                          <td className="mono">{log.name}</td>
                          <td>{formatBytes(log.sizeBytes)}</td>
                          <td className="mono diag-muted">{(log.modified ?? '—').replace('T', ' ').slice(0, 19)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>

              <div>
                <h4 className="diag-h">Backupy pamięci (data/backups)</h4>
                {diagnostics.backups.length === 0 ? (
                  <div className="field-hint">
                    Brak backupów — kliknij „Backup pamięci”, żeby zapisać plik <span className="mono">memory-*.json</span> z pamięcią wszystkich postaci.
                  </div>
                ) : (
                  <div className="diag-backups">
                    {diagnostics.backups.map((b) => {
                      const totals = Object.values(b.companions).reduce(
                        (acc, c) => ({
                          facts: acc.facts + (c.facts || 0),
                          episodes: acc.episodes + (c.episodes || 0),
                          loops: acc.loops + (c.loops || 0),
                          turns: acc.turns + (c.turns || 0),
                        }),
                        { facts: 0, episodes: 0, loops: 0, turns: 0 },
                      );
                      return (
                        <div key={b.file} className="diag-backup-row">
                          <div className="diag-backup-info">
                            <div className="mono">{b.name}</div>
                            <div className="field-hint">
                              {b.valid
                                ? `${formatBytes(b.sizeBytes)} · ${Object.keys(b.companions).join(', ') || 'brak postaci'} · fakty ${totals.facts}, epizody ${totals.episodes}, wątki ${totals.loops}, tury ${totals.turns}`
                                : `Nieprawidłowy backup: ${b.error ?? 'błąd'}`}
                            </div>
                          </div>
                          {b.valid && (
                            <button
                              className={`btn small ${pendingImport === b.name ? 'danger' : ''}`}
                              disabled={diagBusy}
                              onClick={() => {
                                if (pendingImport === b.name) {
                                  setPendingImport(null);
                                  onMemoryImport(b.name);
                                } else {
                                  setPendingImport(b.name);
                                  window.setTimeout(() => setPendingImport((cur) => (cur === b.name ? null : cur)), 4000);
                                }
                              }}
                            >
                              {pendingImport === b.name ? 'Potwierdź import (zastąpi pamięć)' : 'Importuj'}
                            </button>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>

              <div className="info-box">
                <strong>Eksport logów</strong> pakuje pliki z <span className="mono">data/logs/</span> do ZIP w <span className="mono">data/exports/</span> i redaguje klucze API (<span className="mono">oc_…</span>, <span className="mono">sk-…</span>, Bearer, <span className="mono">opencodeApiKey</span>) do <span className="mono">[REDACTED]</span>; <span className="mono">secrets.json</span> nigdy nie trafia do paczki. <strong>Backup pamięci</strong> zapisuje fakty, epizody, otwarte wątki, stan relacji i historię rozmów wszystkich postaci.
              </div>
            </>
          )}
        </>
      )}

      {tab === 'packs' && (
        <>
          <div className="diag-toolbar">
            <button className="btn small" onClick={onPacksRefresh}>
              Odśwież
            </button>
            <button className="btn small primary" onClick={onOpenCreator} data-open-creator="packs">
              + Nowa postać
            </button>
            <span className="field-hint">
              Kreator postaci tworzy nową paczkę od zera; eksport zapisuje ZIP w <span className="mono">data/exports/packs/</span>, import przyjmuje ZIP z manifestem Charmy.
            </span>
          </div>
          {packAction?.message && (
            <div className={`info-box ${packAction.ok === false ? 'warn' : packAction.ok ? 'ok' : ''}`}>
              {packAction.pending ? '⏳ ' : packAction.ok === false ? '⚠ ' : '✓ '}
              {packAction.message}
            </div>
          )}
          <div>
            <h4 className="diag-h">Twoje paczki ({packList?.length ?? 0})</h4>
            {!packList ? (
              <div className="info-box">Wczytywanie listy paczek…</div>
            ) : (
              <div className="packs-grid">
                {packList.map((p) => (
                  <div key={p.id} className="pack-card">
                    <div className="pack-head">
                      <div>
                        <strong>{p.name}</strong> <span className="mono diag-muted">{p.id}</span>
                      </div>
                      <button className="btn small" disabled={diagBusy} onClick={() => onPackExport(p.id)}>
                        Eksportuj (ZIP)
                      </button>
                    </div>
                    <div className="field-hint">{p.tagline}</div>
                    <div className="pack-meta">
                      <span className="pack-chip">
                        {p.avatar.type === 'live2d' ? 'Live2D' : 'VRM 3D'} · {p.avatar.model}
                      </span>
                      <span className="pack-chip">
                        {p.voice.engine}
                        {p.voice.privateVoice ? ' · prywatny głos' : ''}
                      </span>
                      <span className="pack-chip">{RELATION_LABELS[p.relationship.mode] ?? p.relationship.mode}</span>
                      <span className="pack-chip">{bubbleLanguageLabel(p.bubbleLanguage)}</span>
                      <span className="pack-chip">persona {p.personaChars} znaków</span>
                      <span className="pack-chip">{p.examplesCount} przykładów</span>
                      {p.adult && <span className="pack-chip">18+</span>}
                    </div>
                    {p.voice.privateVoice && (
                      <div className="field-hint pack-private">
                        ⚠ Prywatny głos (klon z klipu) — eksport usunie <span className="mono">ref_audio</span>/<span className="mono">ref_text</span> z pack.yaml; klipy głosu nie są dołączane.
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
          <div>
            <h4 className="diag-h">Import paczki (ZIP + manifest)</h4>
            <div className="pack-import-row">
              <label className="btn small primary pack-file-label">
                Wybierz paczkę (ZIP)…
                <input type="file" accept=".zip,application/zip" onChange={(e) => void onPickPackFile(e.currentTarget)} />
              </label>
              <span className="field-hint">Limit 2 MB · dozwolone tylko pliki tekstowe paczki (pack.yaml, persona, examples, events) + manifest.json.</span>
            </div>
            {fileError && <div className="info-box warn">⚠ {fileError}</div>}
            {packPreview && packPreview.ok && (
              <div className="pack-preview">
                <div className="pack-preview-head">
                  <div>
                    <strong>{packPreview.name}</strong> <span className="mono diag-muted">{packPreview.id}</span>
                    {packPreview.source ? <span className="mono diag-muted"> · {packPreview.source}</span> : null}
                  </div>
                  <button className="btn small ghost" disabled={diagBusy} onClick={onPackCancelPreview}>
                    Anuluj
                  </button>
                </div>
                <div className="field-hint">{packPreview.tagline}</div>
                <div className="pack-meta">
                  <span className="pack-chip">
                    {packPreview.avatar.type === 'live2d' ? 'Live2D' : 'VRM 3D'} · {packPreview.avatar.model}
                  </span>
                  <span className="pack-chip">
                    {packPreview.voice.engine} · {packPreview.voice.placeholderVoice}
                  </span>
                  <span className="pack-chip">
                    {RELATION_LABELS[packPreview.relationship.mode] ?? packPreview.relationship.mode} · {packPreview.relationship.canon}
                  </span>
                  <span className="pack-chip">{bubbleLanguageLabel(packPreview.bubble.language)}</span>
                  <span className="pack-chip">autonomia: {packPreview.autonomy.level}</span>
                  <span className="pack-chip">persona {packPreview.personaChars} znaków</span>
                  <span className="pack-chip">{packPreview.examplesCount} przykładów</span>
                  <span className="pack-chip">{packPreview.reactionsCount} reakcji</span>
                  <span className="pack-chip">{packPreview.hasGreeting ? 'z powitaniem' : 'bez powitania'}</span>
                  <span className="pack-chip">{packPreview.adult ? '18+' : 'bez 18+'}</span>
                </div>
                <div className="field-hint">
                  Mózg: {providerLabel(packPreview.llm.provider)} · <span className="mono">{packPreview.llm.model}</span> · pliki:{' '}
                  {packPreview.files.map((f) => `${f.name} (${formatBytes(f.sizeBytes)})`).join(', ')}
                </div>
                {packPreview.warnings.length > 0 && (
                  <div className="info-box warn">
                    {packPreview.warnings.map((w, i) => (
                      <div key={i}>⚠ {w}</div>
                    ))}
                  </div>
                )}
                {packPreview.needsOverwrite && (
                  <label className="pack-overwrite">
                    <input type="checkbox" checked={overwriteOk} onChange={(e) => setOverwriteOk(e.target.checked)} />
                    <span>
                      Nadpisz istniejącą paczkę <span className="mono">{packPreview.id}</span> (pliki paczki zostaną zastąpione; ustawienia postaci i pamięć zostaną zachowane)
                    </span>
                  </label>
                )}
                <div className="btn-row">
                  <button
                    className="btn small primary"
                    disabled={diagBusy || (packPreview.needsOverwrite && !overwriteOk)}
                    onClick={() => onPackImport(packPreview.needsOverwrite && overwriteOk)}
                  >
                    Zainstaluj paczkę
                  </button>
                </div>
              </div>
            )}
          </div>
          <div className="info-box">
            <strong>Bezpieczeństwo:</strong> eksport pomija klipy głosu i dane z <span className="mono">data/</span>; jeśli postać ma prywatny głos (klon), <span className="mono">voice.ref_audio</span>/<span className="mono">ref_text</span> są usuwane z <span className="mono">pack.yaml</span> i oznaczane w manifeście. Import odrzuca paczki z plikami audio lub niepustymi refami głosu, sprawdza sumy SHA-256 plików, waliduje paczkę jak przy starcie rdzenia i wymaga potwierdzenia nadpisania istniejącego id. Ustawienia per postać i pamięć nie są częścią paczki.
          </div>
        </>
      )}
    </ModalShell>
  );
}

// ---------------------------------------------------------------------------
// Companion settings modal
// ---------------------------------------------------------------------------

function CompanionSettingsModal({
  companion,
  settings,
  memory,
  tab,
  onTab,
  onClose,
  updateCompanion,
  updateGlobal,
  send,
  llmTest,
  llmModels,
  ttsTest,
  setLlmTest,
  setLlmModels,
  setTtsTest,
  personaData,
  personaDraft,
  personaPreview,
  personaTest,
  personaAction,
  onPersonaLoad,
  onPersonaDraftChange,
  onPersonaPreview,
  onPersonaTest,
  onPersonaSave,
  avatarModels,
  onAvatarModelsRefresh,
  voicePrep,
  voiceSample,
  voiceSaveResult,
  onVoiceWizardReset,
}: {
  companion: Companion;
  settings: Settings;
  memory: MemorySnapshot | null;
  tab: CompanionTab;
  onTab: (tab: CompanionTab) => void;
  onClose: () => void;
  updateCompanion: (companionId: string, patch: Record<string, unknown>) => void;
  updateGlobal: (patch: Record<string, unknown>) => void;
  send: (type: string, payload?: Record<string, unknown>) => boolean;
  llmTest: TestResult | null;
  llmModels: ModelListState | null;
  ttsTest: TestResult | null;
  setLlmTest: (t: TestResult | null) => void;
  setLlmModels: (next: ModelListState | null | ((prev: ModelListState | null) => ModelListState | null)) => void;
  setTtsTest: (t: TestResult | null) => void;
  personaData: PersonaData | null;
  personaDraft: PersonaDraft | null;
  personaPreview: PersonaPreview | null;
  personaTest: PersonaTestResult | null;
  personaAction: PersonaAction | null;
  onPersonaLoad: (companionId: string) => void;
  onPersonaDraftChange: (patch: Partial<PersonaDraft>) => void;
  onPersonaPreview: (testText: string) => void;
  onPersonaTest: (testText: string) => void;
  onPersonaSave: () => void;
  avatarModels: AvatarModelsResult | null;
  onAvatarModelsRefresh: () => void;
  voicePrep: VoicePrepareResult | null;
  voiceSample: VoiceTestResult | null;
  voiceSaveResult: VoiceSaveResult | null;
  onVoiceWizardReset: () => void;
}) {
  const [confirm, setConfirm] = useState<string | null>(null);
  const [consolidating, setConsolidating] = useState(false);
  const [personaTestText, setPersonaTestText] = useState('Hej, co tam? Opowiedz mi coś krótko.');
  const consolidationCount = memory?.consolidation?.consolidationCount ?? 0;
  useEffect(() => {
    // wynik konsolidacji przychodzi jako broadcast memory.snapshot (nowy licznik) lub błąd → zdejmij pending
    setConsolidating(false);
  }, [consolidationCount, companion.id]);
  useEffect(() => {
    if (tab === 'persona' && companion.id !== personaData?.companionId) onPersonaLoad(companion.id);
  }, [tab, companion.id, personaData?.companionId, onPersonaLoad]);
  useEffect(() => {
    if (tab === 'avatar' && !avatarModels) onAvatarModelsRefresh();
  }, [tab, avatarModels, onAvatarModelsRefresh]);
  useEffect(() => {
    // Zmiana postaci w obrębie otwartego modala czyści szkic kreatora głosu (draft należy do postaci).
    onVoiceWizardReset();
  }, [companion.id, onVoiceWizardReset]);

  const personaBusy = !!personaAction?.pending;
  const maxExamples = personaData?.limits?.maxExamples ?? 20;
  const maxLines = personaData?.limits?.maxLines ?? 3;
  const maxPersonaChars = personaData?.limits?.maxPersonaChars ?? 20000;
  const emotionOptions = personaData?.limits?.emotions ?? EMOTIONS;
  const motionOptions = personaData?.limits?.motions ?? FALLBACK_MOTIONS;
  const updateExample = (exIdx: number, patch: Partial<PersonaExampleLine> | { user: string }) => {
    if (!personaDraft) return;
    onPersonaDraftChange({
      examples: personaDraft.examples.map((ex, i) => (i === exIdx ? { ...ex, ...patch } : ex)),
    });
  };
  const updateLine = (exIdx: number, liIdx: number, patch: Partial<PersonaExampleLine>) => {
    if (!personaDraft) return;
    onPersonaDraftChange({
      examples: personaDraft.examples.map((ex, i) =>
        i === exIdx ? { ...ex, lines: ex.lines.map((ln, j) => (j === liIdx ? { ...ln, ...patch } : ln)) } : ex,
      ),
    });
  };
  const addExample = () => {
    if (!personaDraft || personaDraft.examples.length >= maxExamples) return;
    onPersonaDraftChange({
      examples: [
        ...personaDraft.examples,
        { user: '', lines: [{ ja: '', gloss: '', emotion: 'neutral', intensity: 0.5, motion: null }] },
      ],
    });
  };
  const removeExample = (exIdx: number) => {
    if (!personaDraft) return;
    onPersonaDraftChange({ examples: personaDraft.examples.filter((_ex, i) => i !== exIdx) });
  };
  const addLine = (exIdx: number) => {
    if (!personaDraft) return;
    const ex = personaDraft.examples[exIdx];
    if (!ex || ex.lines.length >= maxLines) return;
    updateExample(exIdx, { lines: [...ex.lines, { ja: '', gloss: '', emotion: 'neutral', intensity: 0.5, motion: null }] } as never);
  };
  const removeLine = (exIdx: number, liIdx: number) => {
    if (!personaDraft) return;
    const ex = personaDraft.examples[exIdx];
    if (!ex || ex.lines.length <= 1) return;
    updateExample(exIdx, { lines: ex.lines.filter((_ln, j) => j !== liIdx) } as never);
  };

  const [editing, setEditing] = useState<{ kind: 'fact' | 'episode' | 'loop'; id: number; value: string } | null>(null);
  const tabs: { id: CompanionTab; label: string }[] = [
    { id: 'persona', label: 'Persona' },
    { id: 'avatar', label: 'Awatar' },
    { id: 'bubble', label: 'Dymek' },
    { id: 'voice', label: 'Głos' },
    { id: 'llm', label: 'Mózg' },
    { id: 'autonomy', label: 'Autonomia' },
    { id: 'memory', label: 'Pamięć' },
  ];
  const patch = (p: Record<string, unknown>) => updateCompanion(companion.id, p);
  const patchAutonomy = (p: Record<string, unknown>) => patch({ autonomy: { ...companion.autonomy, ...p } });

  const testLlm = () => {
    setLlmTest({ pending: true });
    send('llm.test', { provider: companion.llm.provider, model: companion.llm.model });
  };
  const testTts = () => {
    setTtsTest({ pending: true });
    send('tts.test', { companionId: companion.id });
  };

  const twoStep = (key: string, action: () => void) => {
    if (confirm !== key) {
      setConfirm(key);
      window.setTimeout(() => setConfirm((c) => (c === key ? null : c)), 3500);
      return;
    }
    setConfirm(null);
    action();
  };

  const deleteMemory = (kind: 'fact' | 'episode' | 'loop', id: number) => send('memory.delete', { companionId: companion.id, kind, id });
  const saveEdit = () => {
    if (!editing) return;
    const field = editing.kind === 'fact' ? 'value' : editing.kind === 'episode' ? 'summary' : 'text';
    send('memory.edit', { companionId: companion.id, kind: editing.kind, id: editing.id, patch: { [field]: editing.value.trim() } });
    setEditing(null);
  };

  const copyMemory = async () => {
    if (!memory) return;
    try {
      await navigator.clipboard.writeText(JSON.stringify(memory, null, 2));
    } catch {
      /* clipboard may be unavailable */
    }
  };

  const voiceMode = companion.voice.mode || 'placeholder';

  const opencodeHasKey = settings.opencode?.hasKey === true;
  const llmModelResult = llmModels?.provider === companion.llm.provider ? llmModels : null;
  const fetchedOpencodeModels = llmModelResult?.ok ? llmModelResult.models : [];
  const opencodeModelOptions = (() => {
    if (companion.llm.provider !== 'opencode-go') return [];
    const source = fetchedOpencodeModels.length > 0 ? fetchedOpencodeModels : OPENCODE_MODEL_FALLBACKS;
    const values = new Set<string>(source);
    if (companion.llm.model) values.add(companion.llm.model);
    return Array.from(values).sort((a, b) => a.localeCompare(b));
  })();

  const requestLlmModels = () => {
    setLlmModels({ provider: 'opencode-go', pending: true, models: [] });
    if (!send('llm.models', { provider: 'opencode-go' })) {
      setLlmModels((prev) =>
        prev?.provider === 'opencode-go'
          ? { ...prev, pending: false, ok: false, detail: 'brak połączenia z rdzeniem' }
          : prev,
      );
    }
  };

  useEffect(() => {
    if (tab !== 'llm' || companion.llm.provider !== 'opencode-go' || !opencodeHasKey) return;
    requestLlmModels();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab, companion.id, companion.llm.provider, opencodeHasKey]);

  return (
    <ModalShell
      title={companion.name}
      subtitle={`${companion.tagline}`}
      tabs={tabs}
      activeTab={tab}
      onTab={(t) => onTab(t as CompanionTab)}
      onClose={onClose}
    >
      {tab === 'persona' && (
        <>
          <div className="persona-hero">
            <div className={`persona-avatar type-${companion.avatar.type}`}>{companion.name.charAt(0)}</div>
            <div className="persona-meta">
              <div className="persona-name-row">
                <h3>{companion.name}</h3>
                {companion.active ? <span className="mini-badge ok">na pulpicie</span> : <span className="mini-badge off">nieaktywna</span>}
                <span className="mini-badge neutral">{companion.adult ? 'postać dorosła' : 'kanon'}</span>
              </div>
              <div className="persona-sub">
                {companion.relationship.canon === 'original' ? 'oryginalna postać' : `kanon: ${companion.relationship.canon}`} · relacja:{' '}
                {RELATION_LABELS[companion.relationship.mode] ?? companion.relationship.mode}
              </div>
            </div>
          </div>
          {personaAction?.message && (
            <div className={`info-box ${personaAction.ok === false ? 'warn' : personaAction.ok ? 'ok' : ''}`}>
              {personaAction.pending ? '⏳ ' : personaAction.ok === false ? '⚠ ' : '✓ '}
              {personaAction.message}
              {personaAction.problems && personaAction.problems.length > 0 && (
                <ul className="persona-problems">
                  {personaAction.problems.slice(0, 8).map((p, i) => (
                    <li key={i}>{p}</li>
                  ))}
                </ul>
              )}
            </div>
          )}
          {!personaDraft ? (
            <div className="info-box">
              Wczytywanie persony z paczki…{' '}
              <button className="btn small" onClick={() => onPersonaLoad(companion.id)}>
                Wczytaj
              </button>
            </div>
          ) : (
            <>
              <div className="persona-editor-toolbar">
                <button className="btn small" disabled={personaBusy} onClick={() => onPersonaLoad(companion.id)}>
                  Przywróć z paczki
                </button>
                <button className="btn small" disabled={personaBusy} onClick={() => onPersonaPreview(personaTestText)}>
                  Podgląd promptu
                </button>
                <button className="btn small" disabled={personaBusy} onClick={() => onPersonaTest(personaTestText)}>
                  Testuj prompt (LLM)
                </button>
                <button className="btn small primary" disabled={personaBusy} onClick={onPersonaSave}>
                  Zapisz personę
                </button>
              </div>
              <div className="field-row">
                <Field label="Nazwa postaci" hint="Panel i powitanie (pack.yaml: name).">
                  <input
                    data-persona="name"
                    value={personaDraft.name}
                    maxLength={personaData?.limits?.maxNameChars ?? 80}
                    onChange={(e) => onPersonaDraftChange({ name: e.target.value })}
                  />
                </Field>
                <Field label="Tagline" hint="Krótki opis na karcie postaci (pack.yaml: tagline).">
                  <input
                    data-persona="tagline"
                    value={personaDraft.tagline}
                    maxLength={personaData?.limits?.maxTaglineChars ?? 300}
                    onChange={(e) => onPersonaDraftChange({ tagline: e.target.value })}
                  />
                </Field>
              </div>
              <Field
                label={`Persona (character bible) — ${personaDraft.personaText.length} / ${maxPersonaChars} znaków`}
                hint="Pełny tekst trafia do promptu systemowego (persona.md). Limit wynika z budżetu promptu."
              >
                <textarea
                  data-persona="personaText"
                  className="persona-textarea"
                  rows={11}
                  spellCheck={false}
                  value={personaDraft.personaText}
                  onChange={(e) => onPersonaDraftChange({ personaText: e.target.value })}
                />
              </Field>
              <div>
                <h4 className="diag-h">
                  Przykłady few-shot ({personaDraft.examples.length} / {maxExamples})
                </h4>
                <div className="persona-examples">
                  {personaDraft.examples.map((ex, exIdx) => (
                    <div key={exIdx} className="persona-example" data-persona="example">
                      <div className="persona-example-head">
                        <span className="persona-example-no">Przykład {exIdx + 1}</span>
                        <button className="btn small ghost" disabled={personaBusy || personaDraft.examples.length <= 1} onClick={() => removeExample(exIdx)}>
                          Usuń przykład
                        </button>
                      </div>
                      <label className="persona-example-user">
                        <span className="field-hint">Wiadomość użytkownika</span>
                        <input
                          data-persona="user"
                          value={ex.user}
                          maxLength={500}
                          onChange={(e) => updateExample(exIdx, { user: e.target.value })}
                        />
                      </label>
                      {ex.lines.map((line, liIdx) => (
                        <div key={liIdx} className="persona-line-row">
                          <input
                            data-persona="ja"
                            placeholder="ja (japoński)"
                            value={line.ja}
                            onChange={(e) => updateLine(exIdx, liIdx, { ja: e.target.value })}
                          />
                          <input
                            data-persona="gloss"
                            placeholder="gloss (dymek)"
                            value={line.gloss}
                            onChange={(e) => updateLine(exIdx, liIdx, { gloss: e.target.value })}
                          />
                          <select
                            data-persona="emotion"
                            value={line.emotion}
                            onChange={(e) => updateLine(exIdx, liIdx, { emotion: e.target.value })}
                          >
                            {emotionOptions.map((em) => (
                              <option key={em} value={em}>
                                {em}
                              </option>
                            ))}
                          </select>
                          <input
                            data-persona="intensity"
                            className="persona-intensity"
                            type="number"
                            min={0}
                            max={1}
                            step={0.05}
                            value={line.intensity}
                            onChange={(e) => updateLine(exIdx, liIdx, { intensity: Number(e.target.value) })}
                          />
                          <select
                            data-persona="motion"
                            value={line.motion ?? ''}
                            onChange={(e) => updateLine(exIdx, liIdx, { motion: e.target.value || null })}
                          >
                            <option value="">— ruch —</option>
                            {motionOptions.map((m) => (
                              <option key={m} value={m}>
                                {m}
                              </option>
                            ))}
                          </select>
                          <button
                            className="btn small ghost"
                            title="Usuń linię"
                            disabled={personaBusy || ex.lines.length <= 1}
                            onClick={() => removeLine(exIdx, liIdx)}
                          >
                            ✕
                          </button>
                        </div>
                      ))}
                      <button
                        className="btn small ghost"
                        disabled={personaBusy || ex.lines.length >= maxLines}
                        onClick={() => addLine(exIdx)}
                      >
                        + Dodaj linię
                      </button>
                    </div>
                  ))}
                </div>
                <button className="btn small" data-persona="add-example" disabled={personaBusy || personaDraft.examples.length >= maxExamples} onClick={addExample}>
                  + Dodaj przykład ({personaDraft.examples.length}/{maxExamples})
                </button>
              </div>
              <Field label="Wiadomość testowa (podgląd / test promptu)" hint="Używana przyciskami „Podgląd promptu” i „Testuj prompt (LLM)”. Test nic nie zapisuje w pamięci ani historii.">
                <input
                  data-persona="testText"
                  value={personaTestText}
                  maxLength={500}
                  onChange={(e) => setPersonaTestText(e.target.value)}
                />
              </Field>
              {personaPreview && personaPreview.ok && (
                <div className="persona-preview">
                  <div className="persona-preview-head">
                    <strong>Podgląd promptu (system)</strong>
                    <span className="field-hint">
                      {personaPreview.systemChars} znaków · ~{personaPreview.approxTokens} tok. · persona {personaPreview.personaIncludedChars}/{personaPreview.personaChars}
                      {personaPreview.personaTruncated ? ' (ucięta)' : ''} · przykłady {personaPreview.examplesIncluded}/{personaPreview.examplesCount}
                      {personaPreview.examplesTruncated ? ' (nadmiar pominięty)' : ''}
                    </span>
                  </div>
                  <pre className="persona-prompt-pre" data-persona="prompt">
                    {personaPreview.systemPrompt}
                  </pre>
                </div>
              )}
              {personaTest && personaTest.ok && (
                <div className="persona-test-card">
                  <div className="persona-preview-head">
                    <strong>Test promptu</strong>
                    <span className="field-hint">
                      {providerLabel(personaTest.provider ?? '')} · {personaTest.model} · {personaTest.latencyMs} ms · JSON {personaTest.jsonOk ? 'OK' : 'fallback'} · system {personaTest.systemChars} znaków
                    </span>
                  </div>
                  <div className="field-hint">Użytkownik: „{personaTest.userText}”</div>
                  <ul className="persona-test-lines">
                    {(personaTest.lines ?? []).map((line, i) => (
                      <li key={i}>
                        <span className="persona-test-ja">{line.ja}</span> <span className="persona-test-gloss">— {line.gloss}</span>{' '}
                        <span className="pack-chip">
                          {line.emotion} · {line.intensity}
                          {line.motion ? ` · ${line.motion}` : ''}
                        </span>
                      </li>
                    ))}
                    {(personaTest.lines ?? []).length === 0 && (
                      <li className="field-hint">
                        Model nie zwrócił linii — surowa odpowiedź: <span className="mono">{personaTest.raw}</span>
                      </li>
                    )}
                  </ul>
                </div>
              )}
            </>
          )}
          <div className="info-box">
            <strong>Zapis</strong> modyfikuje pliki paczki <span className="mono">packs/companions/{companion.id}/</span> (persona, examples.jsonl, name/tagline w pack.yaml) i tworzy kopię zapasową w <span className="mono">data/backups/packs/</span>. Budżety promptu: persona ≤ {maxPersonaChars} znaków, przykłady ≤ {maxExamples} (1–{maxLines} linie). „Testuj prompt (LLM)” używa skonfigurowanego mózgu postaci (OpenCode Go / Ollama / mock).
          </div>
          <div className="info-box">
            <strong>Granice:</strong> {companion.relationship.mode === 'romance' ? 'tryb romansu jest dozwolony tylko dla dorosłych, oryginalnych postaci.' : companion.adult ? 'postać dorosła, oryginalna — relacja domyślnie przyjacielska.' : 'postać z canonu — relacja przyjacielska/mentorska, bez treści romantycznych i seksualnych.'}
          </div>
          <div className="persona-grid">
            <div className="persona-stat">
              <span className="persona-stat-label">Awatar</span>
              <span className="persona-stat-value">
                {companion.avatar.type === 'vrm' ? 'VRM 3D' : 'Live2D'} · {companion.avatar.model}
              </span>
            </div>
            <div className="persona-stat">
              <span className="persona-stat-label">Głos</span>
              <span className="persona-stat-value">
                {companion.voice.engine} · {voiceMode === 'clone' ? 'klon zero-shot' : `placeholder (${companion.voice.placeholderVoice})`}
              </span>
            </div>
            <div className="persona-stat">
              <span className="persona-stat-label">Dymek</span>
              <span className="persona-stat-value">{bubbleLanguageLabel(companion.bubble.language)}</span>
            </div>
            <div className="persona-stat">
              <span className="persona-stat-label">Mózg</span>
              <span className="persona-stat-value">
                {providerLabel(companion.llm.provider)} · {companion.llm.model}
              </span>
            </div>
          </div>
        </>
      )}

      {tab === 'avatar' && <AvatarInspector companion={companion} avatarModels={avatarModels} onRefresh={onAvatarModelsRefresh} />}

      {tab === 'bubble' && (
        <>
          <Field label="Język dymka dla tej postaci" hint="Głos zawsze mówi po japońsku. Dymek pokazuje angielski lub polski przekład (pole gloss generowane przez LLM razem z japońską kwestią), a w trybie 日本語 — sam japoński tekst.">
            <select value={companion.bubble.language} onChange={(e) => patch({ bubble: { language: e.target.value } })}>
              <option value="en">English</option>
              <option value="pl">Polski</option>
              <option value="ja">日本語 (japoński tekst w dymku)</option>
            </select>
          </Field>
          <div className="info-box">
            <strong>Przykład:</strong> odpowiedź zawiera zawsze trzy rzeczy naraz: japońską kwestię do syntezy głosu, tekst dymka w wybranym języku oraz emocję i ruch postaci. Zmiana języka dymka nie wymaga ponownej syntezy głosu.
          </div>
        </>
      )}

      {tab === 'voice' && (
        <>
          <div className="field-row">
            <Field label="Silnik TTS" hint="Lokalny, zero-shot, zawsze po japońsku. Qwen3-TTS (0.6B/1.7B) ma wbudowany głos Ono_Anna i klon z klipu; VoxCPM2 klonuje wyłącznie z klipu referencyjnego (placeholder = data/voices/placeholder/ref_ja.wav). Zmiana silnika zwalnia poprzedni worker i ładuje nowy przy następnej linii.">
              <select value={companion.voice.engine} onChange={(e) => patch({ voice: { ...companion.voice, engine: e.target.value } })}>
                <option value="qwen3-tts">Qwen3-TTS (lokalnie, 0.6B / 1.7B)</option>
                <option value="voxcpm2">VoxCPM2 (lokalnie, klon z klipu)</option>
              </select>
            </Field>
            <Field label="Tryb głosu" hint="Placeholder = wbudowany żeński głos japoński. Klon zero-shot = Twój klip referencyjny + transkrypt (bez treningu).">
              <select value={voiceMode} onChange={(e) => patch({ voice: { ...companion.voice, mode: e.target.value } })}>
                <option value="placeholder">Placeholder (wbudowany głos)</option>
                <option value="clone">Klon zero-shot z klipu</option>
              </select>
            </Field>
          </div>
          {voiceMode === 'placeholder' ? (
            <Field
              label={companion.voice.engine === 'voxcpm2' ? 'Głos referencyjny (VoxCPM2)' : 'Wbudowany głos (Qwen3-TTS CustomVoice)'}
              hint={
                companion.voice.engine === 'voxcpm2'
                  ? 'VoxCPM2 nie ma wbudowanych mówców — w trybie placeholder używa data/voices/placeholder/ref_ja.wav (żeński głos japoński).'
                  : 'Dostępny bez żadnego klipu. Dobre brzmienie japońskie, ale to nie jest jeszcze klon głosu seiyuu.'
              }
            >
              <DraftInput value={companion.voice.placeholderVoice || 'Ono_Anna'} onCommit={(v) => patch({ voice: { ...companion.voice, placeholderVoice: v || 'Ono_Anna' } })} placeholder="Ono_Anna" />
            </Field>
          ) : (
            <>
              <Field label="Klip referencyjny (ścieżka lokalna)" hint="8–15 s czystej mowy, najlepiej z transkryptem. Plik trzymaj w data/voices/ — poza repozytorium. Ścieżka względna wobec katalogu repo lub absolutna.">
                <DraftInput value={companion.voice.refAudio || ''} onCommit={(v) => patch({ voice: { ...companion.voice, refAudio: v || null } })} placeholder="data/voices/kana/ref-neutral.wav" />
              </Field>
              <Field label="Transkrypt klipu (japoński)" hint="Dokładny tekst wypowiedziany w klipie. Poprawia podobieństwo barwy i intonacji.">
                <DraftTextarea value={companion.voice.refText || ''} onCommit={(v) => patch({ voice: { ...companion.voice, refText: v || null } })} placeholder="……何よ、そんな顔して。" />
              </Field>
            </>
          )}
          <div className="test-row">
            <button className="btn primary" onClick={testTts} disabled={ttsTest?.pending}>
              {ttsTest?.pending ? 'Syntezuję…' : '♪ Testuj głos'}
            </button>
            <div className="test-result">
              {ttsTest?.pending && 'Pierwsza synteza może potrwać dłużej (ładowanie modelu)…'}
              {ttsTest && !ttsTest.pending && ttsTest.ok && `OK · ${ttsTest.latencyMs ?? '?'} ms — odpowiedź pojawi się na pulpicie.`}
              {ttsTest && !ttsTest.pending && ttsTest.ok === false && `Błąd: ${ttsTest.detail}`}
            </div>
          </div>
          <div className="info-box warn">
            <strong>Prywatność:</strong> klip referencyjny, model głosu i wygenerowane próbki zostają wyłącznie na tym komputerze. Klon prawdziwej seiyuu jest przeznaczony tylko do prywatnego użytku — bez publikacji i streamu.
          </div>
          <VoiceWizard
            companionId={companion.id}
            companionName={companion.name}
            currentVoice={{ profile: companion.voice.profile, engine: companion.voice.engine, mode: companion.voice.mode }}
            send={send}
            prepare={voicePrep}
            test={voiceSample}
            save={voiceSaveResult}
            onReset={onVoiceWizardReset}
          />
        </>
      )}

      {tab === 'llm' && (
        <>
          <div className="field-row">
            <Field label="Provider" hint="Domyślnie OpenCode Go (wymaga klucza w ustawieniach globalnych). Ollama działa lokalnie i bezpłatnie — jako opcja lub fallback.">
              <select
                value={companion.llm.provider}
                onChange={(e) => {
                  const provider = e.target.value;
                  // Ollama tags contain a colon (huihui_ai/...:e4b); Go model IDs do not.
                  // Switching provider swaps an incompatible model for a known-good default.
                  const looksLikeOllamaTag = companion.llm.model.includes(':') || companion.llm.model.startsWith('huihui');
                  let model = companion.llm.model;
                  if (provider === 'opencode-go' && looksLikeOllamaTag) model = 'deepseek-v4.1-flash';
                  if (provider === 'ollama' && !looksLikeOllamaTag) model = 'huihui_ai/gemma-4-abliterated:e4b';
                  patch({ llm: { provider, model } });
                }}
              >
                <option value="opencode-go">OpenCode Go (chmura)</option>
                <option value="ollama">Ollama (lokalnie)</option>
              </select>
            </Field>
            <Field label="Model" hint={companion.llm.provider === 'ollama' ? 'Nazwa modelu z Ollama, np. mistral:latest, huihui_ai/gemma-4-abliterated:e4b, qwen3.8:27b.' : 'Lista pobierana z OpenCode Go (/v1/models). Zmiana działa od następnej tury — bez restartu. Uwaga: modele 27B nie zmieszczą się z TTS w 16 GB VRAM.'}>
              {companion.llm.provider === 'opencode-go' ? (
                <div className="model-picker">
                  <select
                    value={companion.llm.model}
                    onChange={(e) => patch({ llm: { ...companion.llm, model: e.target.value } })}
                  >
                    {!companion.llm.model && (
                      <option value="" disabled>
                        Wybierz model…
                      </option>
                    )}
                    {opencodeModelOptions.map((m) => {
                      const offList = fetchedOpencodeModels.length > 0 && !fetchedOpencodeModels.includes(m);
                      return (
                        <option key={m} value={m}>
                          {m}
                          {offList ? ' (poza listą)' : ''}
                        </option>
                      );
                    })}
                  </select>
                  <button
                    type="button"
                    className="btn small ghost"
                    onClick={requestLlmModels}
                    disabled={!opencodeHasKey || llmModelResult?.pending}
                    title={opencodeHasKey ? 'Pobierz aktualną listę modeli z OpenCode Go' : 'Dodaj klucz API OpenCode w ustawieniach globalnych'}
                  >
                    {llmModelResult?.pending ? 'Pobieranie…' : '↻ Odśwież'}
                  </button>
                </div>
              ) : (
                <DraftInput value={companion.llm.model} onCommit={(v) => v && patch({ llm: { ...companion.llm, model: v } })} placeholder="huihui_ai/gemma-4-abliterated:e4b" />
              )}
            </Field>
          </div>
          {companion.llm.provider === 'opencode-go' && (
            <div className="model-list-status">
              {!opencodeHasKey && (
                <span>Brak klucza API — pokazuję przykładowe modele. Dodaj klucz w „Ustawienia globalne → Mózg i API”, aby pobrać aktualną listę.</span>
              )}
              {opencodeHasKey && llmModelResult?.pending && <span>Pobieranie listy modeli z OpenCode Go…</span>}
              {opencodeHasKey && llmModelResult && !llmModelResult.pending && llmModelResult.ok && fetchedOpencodeModels.length > 0 && (
                <span className="ok">Pobrano {fetchedOpencodeModels.length} modeli z OpenCode Go.</span>
              )}
              {opencodeHasKey && llmModelResult && !llmModelResult.pending && llmModelResult.ok && fetchedOpencodeModels.length === 0 && (
                <span className="warn">OpenCode Go zwróciło pustą listę — pokazuję przykładowe modele.</span>
              )}
              {opencodeHasKey && llmModelResult && !llmModelResult.pending && llmModelResult.ok === false && (
                <span className="warn">
                  Nie udało się pobrać listy: {llmModelResult.detail || 'nieznany błąd'}. Pokazuję przykładowe modele.
                </span>
              )}
            </div>
          )}
          {companion.llm.provider === 'ollama' && (
            <div className="btn-row model-presets">
              {['huihui_ai/gemma-4-abliterated:e4b', 'mistral:latest', 'qwen3.8:27b'].map((m) => (
                <button
                  key={m}
                  type="button"
                  className={`btn small ${companion.llm.model === m ? 'active' : 'ghost'}`}
                  onClick={() => patch({ llm: { ...companion.llm, model: m } })}
                  title="Ustaw ten model"
                >
                  {m}
                </button>
              ))}
            </div>
          )}
          {companion.llm.provider === 'opencode-go' && (companion.llm.model.includes(':') || companion.llm.model.startsWith('huihui')) && (
            <div className="info-box warn">
              <strong>Ten model wygląda na model Ollama</strong> (zawiera dwukropek lub prefiks <span className="mono">huihui</span>), a wybrany jest OpenCode Go. Wybierz model z listy powyżej — inaczej odpowiedzi będą kończyć się błędem 404 (awaryjnie zadziała Ollama z modelem zapasowym).
            </div>
          )}
          <div className="setting-line">
            <div>
              <div className="setting-title">Awaryjne przejście na Ollamę</div>
              <div className="field-hint">Jeśli wybrany provider zawiedzie przed pierwszym tokenem (brak sieci, limit, zły klucz), rdzeń spróbuje jeszcze raz lokalnie i poinformuje w dymku.</div>
            </div>
            <Toggle checked={settings.llm?.fallbackEnabled !== false} onChange={(v) => updateGlobal({ llm: { fallbackEnabled: v } })} />
          </div>
          <div className="test-row">
            <button className="btn primary" onClick={testLlm} disabled={llmTest?.pending}>
              {llmTest?.pending ? 'Sprawdzam…' : '✦ Testuj połączenie'}
            </button>
            <div className="test-result">
              {llmTest?.pending && 'Wysyłam krótkie zapytanie testowe…'}
              {llmTest && !llmTest.pending && llmTest.ok && `OK · ${llmTest.latencyMs ?? '?'} ms — ${llmTest.detail ?? ''}`}
              {llmTest && !llmTest.pending && llmTest.ok === false && `Błąd: ${llmTest.detail}`}
            </div>
          </div>
          {companion.llm.provider === 'opencode-go' && !settings.opencode?.hasKey && (
            <div className="info-box warn">Brak klucza OpenCode. Dodaj go w „Ustawienia globalne → Mózg i API”.</div>
          )}
          <div className="info-box">Zmiana providera i modelu działa od następnej tury — bez restartu aplikacji. Test wysyła jedno krótkie zapytanie i niczego nie zapisuje.</div>
        </>
      )}

      {tab === 'autonomy' && (
        <>
          <div className="field-row">
            <Field label="Poziom autonomii" hint="off = cisza (poza powitaniami), gentle = okazjonalne odzywki z cooldownami, active = częściej komentuje kontekst.">
              <select value={companion.autonomy.level} onChange={(e) => patchAutonomy({ level: e.target.value })}>
                <option value="off">off — wyłączona</option>
                <option value="gentle">gentle — subtelna</option>
                <option value="active">active — aktywna</option>
              </select>
            </Field>
            <Field label="Wyciszone aplikacje (klasy okien)" hint="Lista klas z WM_CLASS oddzielona przecinkami, np. firefox, code. Dla tych aplikacji postać nie będzie komentować kontekstu.">
              <DraftInput value={(companion.autonomy.apps ?? []).join(', ')} onCommit={(v) => patchAutonomy({ apps: v.split(',').map((s) => s.trim().toLowerCase()).filter(Boolean) })} placeholder="firefox, obsidian" />
            </Field>
          </div>
          <Field label="Kiedy może odezwać się sama">
            <div className="trigger-grid">
              {ALL_TRIGGERS.map((t) => {
                const on = companion.autonomy.triggers.includes(t.id);
                return (
                  <label key={t.id} className="trigger-item">
                    <input
                      type="checkbox"
                      checked={on}
                      onChange={(e) => {
                        const next = e.target.checked ? [...companion.autonomy.triggers, t.id] : companion.autonomy.triggers.filter((x) => x !== t.id);
                        patchAutonomy({ triggers: Array.from(new Set(next)) });
                      }}
                    />
                    <span>{t.label}</span>
                  </label>
                );
              })}
            </div>
          </Field>
          <div className="info-box">Master switch, DND, wyciszenie i budżety (na godzinę/dzień) są wspólne — znajdziesz je w ustawieniach globalnych → Autonomia. Decyzje autonomii widać na dole panelu.</div>
        </>
      )}

      {tab === 'memory' && (
        <>
          <div className="memory-toolbar">
            <div>
              <strong>Pamięć: {companion.name}</strong>
              <div className="muted">Osobna baza SQLite — inne postacie nie widzą tych wspomnień.</div>
            </div>
            <div className="btn-row">
              <button className="btn small ghost" onClick={() => send('memory.query', { companionId: companion.id })}>
                Odśwież
              </button>
              <button className="btn small ghost" onClick={() => void copyMemory()} disabled={!memory}>
                Kopiuj JSON
              </button>
            </div>
          </div>

          {!memory ? (
            <div className="info-box">Wczytywanie pamięci…</div>
          ) : (
            <>
              <div className="bars">
                {Object.entries(STATE_LABELS).map(([key, label]) => {
                  const value = clamp01((memory.state as unknown as Record<string, unknown>)?.[key]);
                  return (
                    <div key={key} className="bar">
                      <div className="bar-head">
                        <span>{label}</span>
                        <span>{Math.round(value * 100)}%</span>
                      </div>
                      <div className="bar-track">
                        <span style={{ width: `${Math.round(value * 100)}%` }} />
                      </div>
                    </div>
                  );
                })}
              </div>

              {memory.mood && (
                <div className={`mood-card mood-${memory.mood.key}`} data-memory="mood">
                  <div className="mood-head">
                    <span className="mood-badge" data-memory="mood-label">
                      {memory.mood.label}
                    </span>
                    <span className="muted">
                      nastrój ze stanu relacji (M2-04) · limit <strong>{memory.mood.maxLines}</strong>{' '}
                      {memory.mood.maxLines === 1 ? 'linia' : 'linie'} · intensywność ×{memory.mood.intensityScale.toFixed(2)}
                    </span>
                  </div>
                  <div className="mood-row" data-memory="mood-tone">
                    <strong>Ton (prompt):</strong> {memory.mood.tone}
                  </div>
                  <div className="mood-row" data-memory="mood-expression">
                    <strong>Wyraz twarzy:</strong>{' '}
                    {memory.mood.preferEmotions.length > 0 || memory.mood.avoidEmotions.length > 0 ? (
                      <>
                        {memory.mood.preferEmotions.length > 0 && <>preferowane {memory.mood.preferEmotions.join(', ')}</>}
                        {memory.mood.avoidEmotions.length > 0 && <> · unikane {memory.mood.avoidEmotions.join(', ')}</>}
                        {memory.mood.neutralEmotion && (
                          <>
                            {' '}
                            · neutralne linie → <span className="mono">{memory.mood.neutralEmotion}</span>
                          </>
                        )}
                      </>
                    ) : (
                      'dowolna emocja pasująca do linii'
                    )}
                  </div>
                  <div className="mood-row">
                    <strong>Ruch:</strong> {memory.mood.motionHint}
                  </div>
                </div>
              )}

              {memory.consolidation && (
                <div className="memory-consolidation" data-memory="consolidation">
                  <div className="memory-section-head">
                    <h4>Konsolidacja pamięci (M2-07)</h4>
                    <button
                      className="btn small ghost"
                      data-memory="consolidate"
                      disabled={consolidating}
                      onClick={() => {
                        setConsolidating(true);
                        send('memory.consolidate', { companionId: companion.id });
                      }}
                    >
                      {consolidating ? 'Konsoliduję…' : 'Skonsoliduj teraz'}
                    </button>
                  </div>
                  <div className="memory-meta" data-memory="consolidation-status">
                    Ostatnia konsolidacja:{' '}
                    <strong data-memory="consolidation-date">
                      {memory.consolidation.lastConsolidation
                        ? String(memory.consolidation.lastConsolidation).slice(0, 16).replace('T', ' ')
                        : 'jeszcze nie było'}
                    </strong>{' '}
                    · liczba: <span data-memory="consolidation-count">{memory.consolidation.consolidationCount ?? 0}</span> · działa nocą
                    (03:00) lub na żądanie
                  </div>
                  {memory.consolidation.lastReport && (
                    <div className="memory-meta" data-memory="consolidation-report">
                      Wygaszono: fakty {memory.consolidation.lastReport.decayed?.facts ?? 0}, epizody{' '}
                      {memory.consolidation.lastReport.decayed?.episodes ?? 0} · usunięto: fakty{' '}
                      {memory.consolidation.lastReport.pruned?.facts ?? 0}, epizody {memory.consolidation.lastReport.pruned?.episodes ?? 0} ·
                      scalono epizody <strong>{memory.consolidation.lastReport.mergedEpisodes ?? 0}</strong>, wątki{' '}
                      <strong>{memory.consolidation.lastReport.dedupedLoops ?? 0}</strong> · wygasłe wątki{' '}
                      <strong>{memory.consolidation.lastReport.expiredLoops ?? 0}</strong> · zostało: fakty{' '}
                      {memory.consolidation.lastReport.remaining?.factsActive ?? 0} (w tym zamknięte{' '}
                      {memory.consolidation.lastReport.remaining?.factsTotal ?? 0}), epizody{' '}
                      {memory.consolidation.lastReport.remaining?.episodes ?? 0}, otwarte wątki{' '}
                      {memory.consolidation.lastReport.remaining?.loopsOpen ?? 0}
                    </div>
                  )}
                </div>
              )}

              {(memory.contradictions?.length ?? 0) > 0 && (
                <div className="memory-section" data-memory="contradictions">
                  <div className="memory-section-head">
                    <h4>Sprzeczności ({memory.contradictions!.length})</h4>
                    <span className="muted">historia zmian faktów — aktywny jest najnowszy</span>
                  </div>
                  <ul className="memory-list">
                    {memory.contradictions!.map((chain) => (
                      <li key={`${chain.subject}-${chain.predicate}`} className="memory-item">
                        <div className="memory-main">
                          <div className="memory-key">
                            {chain.subject} · {chain.predicate}
                          </div>
                          <div className="memory-value" data-memory="contradiction-chain">
                            {chain.previous
                              .slice()
                              .reverse()
                              .map((p) => `#${p.id} ${p.value}`)
                              .join(' → ')}{' '}
                            → <strong>#{chain.active?.id} {chain.active?.value ?? '—'}</strong>
                          </div>
                          <div className="memory-meta">
                            zastąpione: {chain.count} · powód: contradicted (zamknięte zachowują historię)
                          </div>
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="memory-section" data-memory="facts">
                <div className="memory-section-head">
                  <h4>Fakty ({memory.facts.length})</h4>
                  <span className="muted">co jest prawdą teraz</span>
                </div>
                {memory.facts.length === 0 ? (
                  <div className="empty-note">Jeszcze nic nie zapamiętała. Porozmawiaj z nią — np. powiedz, jak masz na imię i co lubisz.</div>
                ) : (
                  <ul className="memory-list">
                    {memory.facts.map((f) => (
                      <li key={f.id} className={`memory-item ${f.valid_to ? 'is-closed' : ''}`} data-memory-fact={f.id}>
                        {editing?.kind === 'fact' && editing.id === f.id ? (
                          <>
                            <input className="memory-edit" value={editing.value} onChange={(e) => setEditing({ ...editing, value: e.target.value })} onKeyDown={(e) => e.key === 'Enter' && saveEdit()} autoFocus />
                            <button className="icon-btn ok" onClick={saveEdit} title="Zapisz">
                              ✓
                            </button>
                            <button className="icon-btn" onClick={() => setEditing(null)} title="Anuluj">
                              ✕
                            </button>
                          </>
                        ) : (
                          <>
                            <div className="memory-main">
                              <div className="memory-key">
                                {f.subject} · {f.predicate}
                              </div>
                              <div className="memory-value">{f.value}</div>
                              <div className="memory-meta">
                                ważność {Math.round((f.importance ?? 0.5) * 100)}%
                                {typeof f.effectiveWeight === 'number' ? ` · waga ${Math.round(f.effectiveWeight * 100)}%` : ''}
                                {typeof f.access_count === 'number' ? ` · odczyt ${f.access_count}×` : ''}
                                {f.valid_to
                                  ? f.closed_reason === 'decayed'
                                    ? ' · wygaszony (decay)'
                                    : f.superseded_by
                                      ? ` · zastąpiony przez #${f.superseded_by}`
                                      : ' · nieaktualny'
                                  : ''}
                                {f.created_at ? ` · ${String(f.created_at).slice(0, 10)}` : ''}
                              </div>
                            </div>
                            <button className="icon-btn" title="Edytuj" onClick={() => setEditing({ kind: 'fact', id: f.id, value: f.value })}>
                              ✎
                            </button>
                            <button className="icon-btn danger" title="Zapomnij" onClick={() => deleteMemory('fact', f.id)}>
                              ✕
                            </button>
                          </>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="memory-section" data-memory="episodes">
                <div className="memory-section-head">
                  <h4>Epizody ({memory.episodes.length})</h4>
                  <span className="muted">co się wydarzyło</span>
                </div>
                {memory.episodes.length === 0 ? (
                  <div className="empty-note">Brak epizodów — streszczenia rozmów pojawią się po dłuższej wymianie zdań.</div>
                ) : (
                  <ul className="memory-list">
                    {memory.episodes.map((ep) => (
                      <li key={ep.id} className="memory-item">
                        <div className="memory-main">
                          <div className="memory-value">{ep.summary}</div>
                          <div className="memory-meta">
                            {String(ep.ts).slice(0, 16).replace('T', ' ')} · ważność {Math.round((ep.importance ?? 0.5) * 100)}%
                            {typeof ep.effectiveWeight === 'number' ? ` · waga ${Math.round(ep.effectiveWeight * 100)}%` : ''}
                            {typeof ep.access_count === 'number' ? ` · odczyt ${ep.access_count}×` : ''}
                            {typeof ep.valence === 'number' ? ` · ładunek ${ep.valence > 0 ? '+' : ''}${ep.valence.toFixed(2)}` : ''}
                          </div>
                        </div>
                        <button className="icon-btn danger" title="Usuń epizod" onClick={() => deleteMemory('episode', ep.id)}>
                          ✕
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              {memory.loops.length > 0 && (
                <div className="memory-section" data-memory="loops">
                  <div className="memory-section-head">
                    <h4>Otwarte wątki ({memory.loops.length})</h4>
                    <span className="muted">do których ma wrócić</span>
                  </div>
                  <ul className="memory-list">
                    {memory.loops.map((l) => (
                      <li key={l.id} className="memory-item">
                        <div className="memory-main">
                          <div className="memory-value">{l.text}</div>
                          <div className="memory-meta">
                            {l.status ?? 'open'}
                            {l.due_at ? ` · termin ${String(l.due_at).slice(0, 10)}` : ''}
                            {l.mention_count ? ` · wspomniany ${l.mention_count}×` : ''}
                            {l.last_mentioned_at ? ` (${String(l.last_mentioned_at).slice(0, 16).replace('T', ' ')})` : ''}
                          </div>
                        </div>
                        <button className="icon-btn danger" title="Usuń wątek" onClick={() => deleteMemory('loop', l.id)}>
                          ✕
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="memory-danger">
                <button
                  className="btn small ghost"
                  onClick={() => twoStep('reset-state', () => send('memory.reset', { companionId: companion.id, scope: 'state' }))}
                >
                  {confirm === 'reset-state' ? 'Potwierdź reset relacji' : 'Reset relacji i nastroju'}
                </button>
                <button
                  className="btn small danger"
                  onClick={() => twoStep('reset-all', () => send('memory.reset', { companionId: companion.id, scope: 'all' }))}
                >
                  {confirm === 'reset-all' ? 'Potwierdź: usuń całą pamięć' : 'Wyczyść całą pamięć tej postaci'}
                </button>
              </div>
            </>
          )}
        </>
      )}
    </ModalShell>
  );
}
