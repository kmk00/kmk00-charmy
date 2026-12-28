import { useEffect, useRef, useState } from 'react';
import type { VoicePrepareResult, VoiceSaveResult, VoiceTestResult } from '../shared/protocol';

const MAX_UPLOAD_BYTES = 15_000_000;
const PROFILE_ID_RE = /^[a-z0-9][a-z0-9_-]{1,31}$/;
const DEFAULT_TEST_TEXT = 'こんにちは、ちゃんと聞こえてる？';

function base64FromBytes(bytes: Uint8Array): string {
  let binary = '';
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunk));
  }
  return btoa(binary);
}

function formatBytes(bytes: number | undefined | null): string {
  const n = Number(bytes) || 0;
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(1)} MB`;
}

function num(v: number | null | undefined, digits = 1, fallback = '—'): string {
  return typeof v === 'number' && Number.isFinite(v) ? v.toFixed(digits) : fallback;
}

type Pending = null | 'prepare' | 'test' | 'save';

export function VoiceWizard({
  companionId,
  companionName,
  currentVoice,
  send,
  prepare,
  test,
  save,
  onReset,
}: {
  companionId: string;
  companionName: string;
  currentVoice: { profile: string; engine: string; mode: string };
  send: (type: string, payload?: Record<string, unknown>) => boolean;
  prepare: VoicePrepareResult | null;
  test: VoiceTestResult | null;
  save: VoiceSaveResult | null;
  onReset: () => void;
}) {
  const [pending, setPending] = useState<Pending>(null);
  const [localError, setLocalError] = useState<string | null>(null);
  const [fileName, setFileName] = useState('');
  const [lang, setLang] = useState('ja');
  const [transcript, setTranscript] = useState('');
  const [engine, setEngine] = useState(currentVoice.engine || 'qwen3-tts');
  const [testText, setTestText] = useState(DEFAULT_TEST_TEXT);
  const [profileId, setProfileId] = useState(`${companionId}-voice`);
  const [profileName, setProfileName] = useState(`${companionName} — mój głos`);
  const fileRef = useRef<HTMLInputElement | null>(null);

  // Wyniki przychodzą z App (WS) — zdejmują stan oczekiwania.
  useEffect(() => {
    if (!prepare) return;
    setPending((p) => (p === 'prepare' ? null : p));
    if (prepare.ok) setTranscript(prepare.transcript ?? '');
  }, [prepare]);
  useEffect(() => {
    if (test) setPending((p) => (p === 'test' ? null : p));
  }, [test]);
  useEffect(() => {
    if (save) setPending((p) => (p === 'save' ? null : p));
  }, [save]);
  useEffect(() => {
    setEngine(currentVoice.engine || 'qwen3-tts');
  }, [currentVoice.engine]);
  useEffect(() => {
    setProfileId(`${companionId}-voice`);
    setProfileName(`${companionName} — mój głos`);
  }, [companionId, companionName]);

  const resetLocal = () => {
    setPending(null);
    setLocalError(null);
    setFileName('');
    setTranscript('');
    setTestText(DEFAULT_TEST_TEXT);
    setEngine(currentVoice.engine || 'qwen3-tts');
    setProfileId(`${companionId}-voice`);
    setProfileName(`${companionName} — mój głos`);
    if (fileRef.current) fileRef.current.value = '';
    onReset();
  };

  const handleFile = async (file: File | null | undefined) => {
    if (!file) return;
    onReset();
    setTestText(DEFAULT_TEST_TEXT);
    setTranscript('');
    setLocalError(null);
    setFileName(file.name);
    if (file.size > MAX_UPLOAD_BYTES) {
      setLocalError(`Plik jest za duży (${formatBytes(file.size)}; limit ${formatBytes(MAX_UPLOAD_BYTES)}). Przytnij klip do 8–15 s.`);
      return;
    }
    setPending('prepare');
    try {
      const buf = await file.arrayBuffer();
      const audioBase64 = base64FromBytes(new Uint8Array(buf));
      const ok = send('voice.prepare', { audioBase64, fileName: file.name, companionId, language: lang });
      if (!ok) {
        setPending(null);
        setLocalError('Brak połączenia z rdzeniem.');
      }
    } catch {
      setPending(null);
      setLocalError('Nie udało się odczytać wybranego pliku.');
    }
  };

  const draftReady = !!prepare?.ok && !!prepare.draftId;
  const cleanTranscript = transcript.trim();
  const transcriptOk = cleanTranscript.length > 0 && cleanTranscript.length <= 500;

  const runTest = () => {
    if (!draftReady || !transcriptOk) {
      setLocalError('Najpierw wgraj klip i uzupełnij transkrypt (pole wymagane do klonowania).');
      return;
    }
    setLocalError(null);
    setPending('test');
    const ok = send('voice.test', {
      companionId,
      draftId: prepare!.draftId,
      transcript: cleanTranscript,
      text: testText.trim() || DEFAULT_TEST_TEXT,
      engine,
    });
    if (!ok) {
      setPending(null);
      setLocalError('Brak połączenia z rdzeniem.');
    }
  };

  const runSave = () => {
    if (!draftReady) {
      setLocalError('Najpierw wgraj klip referencyjny.');
      return;
    }
    if (!transcriptOk) {
      setLocalError('Transkrypt klipu nie może być pusty (maks. 500 znaków).');
      return;
    }
    if (!PROFILE_ID_RE.test(profileId.trim())) {
      setLocalError('Id profilu musi mieć 2–32 znaki: małe litery, cyfry, myślnik lub podkreślenie (np. kana-voice).');
      return;
    }
    setLocalError(null);
    setPending('save');
    const ok = send('voice.save', {
      companionId,
      draftId: prepare!.draftId,
      profileId: profileId.trim(),
      name: profileName.trim(),
      engine,
      transcript: cleanTranscript,
    });
    if (!ok) {
      setPending(null);
      setLocalError('Brak połączenia z rdzeniem.');
    }
  };

  return (
    <div className="voice-wizard" data-voice="root">
      <div className="info-box">
        <strong>Kreator głosu (M3-04)</strong> — dodaj własny głos w czterech krokach: klip → normalizacja i transkrypt →
        test syntezy → zapis profilu. Klip jest przycinany z ciszy, normalizowany do −18 LUFS i konwertowany do 24 kHz mono
        (ta sama receptura co <span className="mono">tools/voice/prep_ref.py</span>). Wszystko zostaje lokalnie w{' '}
        <span className="mono">data/voices/&lt;id&gt;/</span>.
        <div className="pack-meta" style={{ marginTop: 6 }}>
          <span className={`pack-chip ${currentVoice.mode === 'clone' ? '' : 'pack-private'}`}>
            obecnie: {currentVoice.mode === 'clone' ? 'klon zero-shot' : 'placeholder'}
          </span>
          <span className="pack-chip">profil: {currentVoice.profile || '—'}</span>
          <span className="pack-chip">silnik: {currentVoice.engine || '—'}</span>
        </div>
      </div>

      {/* Krok 1 — klip */}
      <div className="voice-step">
        <div className="voice-step-head">
          <span className="voice-step-num">1</span> Klip referencyjny
        </div>
        <p className="field-hint">
          8–15 s czystej mowy jednej osoby (bez muzyki i innych głosów), wycięte na granicy zdania. Formaty: WAV, MP3, M4A,
          MP4, FLAC, OGG, WEBM, OPUS (maks. 15 MB).
        </p>
        <div className="voice-upload-row">
          <label className="btn small voice-upload-label">
            {pending === 'prepare' ? 'Przetwarzam…' : 'Wybierz plik audio…'}
            <input
              ref={fileRef}
              type="file"
              data-voice="file"
              accept="audio/*,video/mp4,.wav,.mp3,.m4a,.flac,.ogg,.webm,.opus,.aac"
              disabled={pending === 'prepare'}
              onChange={(e) => void handleFile(e.target.files?.[0] ?? null)}
            />
          </label>
          <select data-voice="lang" value={lang} onChange={(e) => setLang(e.target.value)} disabled={pending === 'prepare'} title="Język klipu dla automatycznego rozpoznawania mowy (ASR)">
            <option value="ja">ASR: 日本語</option>
            <option value="auto">ASR: auto</option>
            <option value="pl">ASR: polski</option>
            <option value="en">ASR: English</option>
          </select>
          <span className="field-hint">{fileName ? `wybrano: ${fileName}` : 'nie wybrano pliku'}</span>
        </div>
        {pending === 'prepare' && (
          <div className="voice-status pending" data-voice="status">
            Przycinam ciszę, normalizuję (−18 LUFS, 24 kHz mono) i rozpoznaję mowę (ASR)…
          </div>
        )}
        {prepare && !prepare.ok && (
          <div className="info-box warn" data-voice="status">
            <strong>Błąd klipu:</strong> {prepare.detail}
            {prepare.hint ? ` — ${prepare.hint}` : ''}
            {prepare.code ? <span className="mono"> ({prepare.code})</span> : null}
          </div>
        )}
        {prepare?.ok && (
          <>
            <div className="voice-status ok" data-voice="status">
              Klip gotowy · szkic <span className="mono">{prepare.draftId}</span> (ważny 24 h)
            </div>
            <div className="pack-meta">
              <span className="pack-chip">
                czas: {num(prepare.originalDurationS)} s → <strong>{num(prepare.durationS, 2)} s</strong>
              </span>
              <span className="pack-chip">przycięto {num(Math.max(0, prepare.trimmedS ?? 0), 2)} s</span>
              <span className="pack-chip">RMS {num(prepare.rmsDb, 1)} dBFS</span>
              <span className="pack-chip">peak {num(prepare.peakDb, 1)} dBFS</span>
              <span className="pack-chip">{prepare.sampleRate ?? 24000} Hz · mono</span>
              <span className="pack-chip">{formatBytes(prepare.sizeBytes)}</span>
              <span className="pack-chip">ASR: {prepare.transcriptLang || (prepare.asrError ? 'błąd' : '—')}</span>
            </div>
            {(prepare.warnings?.length ?? 0) > 0 && (
              <ul className="voice-warnings" data-voice="warnings">
                {prepare.warnings!.map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            )}
            {prepare.refWavBase64 && (
              <audio
                className="voice-audio"
                data-voice="clip-audio"
                controls
                preload="none"
                src={`data:audio/wav;base64,${prepare.refWavBase64}`}
              />
            )}
          </>
        )}
      </div>

      {/* Krok 2 — transkrypt */}
      <div className="voice-step">
        <div className="voice-step-head">
          <span className="voice-step-num">2</span> Transkrypt klipu
        </div>
        <p className="field-hint">
          Dokładny tekst wypowiedziany w klipie (po japońsku) — trafia do klonowania jako <span className="mono">ref_text</span>.
          {prepare?.asrError ? ' Automatyczne ASR nie było dostępne — wpisz transkrypt ręcznie.' : ' Możesz poprawić wynik automatycznego ASR.'}
        </p>
        <textarea
          className="voice-transcript"
          data-voice="transcript"
          value={transcript}
          onChange={(e) => setTranscript(e.target.value)}
          disabled={!draftReady || pending === 'prepare'}
          placeholder="……何よ、そんな顔して。"
          rows={3}
          spellCheck={false}
        />
        <div className="voice-counter">
          {cleanTranscript.length} / 500 znaków {draftReady && !transcriptOk ? '· transkrypt wymagany' : ''}
        </div>
      </div>

      {/* Krok 3 — test syntezy */}
      <div className="voice-step">
        <div className="voice-step-head">
          <span className="voice-step-num">3</span> Test syntezy (odsłuch)
        </div>
        <div className="field-row">
          <label className="voice-inline-field">
            <span className="field-label">Silnik</span>
            <select data-voice="engine" value={engine} onChange={(e) => setEngine(e.target.value)} disabled={pending !== null}>
              <option value="qwen3-tts">Qwen3-TTS (klon zero-shot)</option>
              <option value="voxcpm2">VoxCPM2 (klon zero-shot)</option>
            </select>
          </label>
          <label className="voice-inline-field grow">
            <span className="field-label">Zdanie testowe</span>
            <input
              data-voice="text"
              type="text"
              value={testText}
              onChange={(e) => setTestText(e.target.value)}
              maxLength={200}
              placeholder={DEFAULT_TEST_TEXT}
            />
          </label>
        </div>
        <div className="test-row">
          <button className="btn primary" data-voice="test" onClick={runTest} disabled={!draftReady || !transcriptOk || pending !== null}>
            {pending === 'test' ? 'Syntezuję…' : '♪ Syntezuj próbkę'}
          </button>
          <div className="test-result" data-voice="test-status">
            {pending === 'test' && 'Pierwsza synteza ładuje model TTS — może potrwać dłużej (kilkanaście sekund)…'}
            {test && test.ok && (
              <>
                OK · {test.latencyMs ?? '?'} ms · {num(test.audioSeconds, 2)} s audio · {formatBytes(test.sizeBytes)} ({test.engine})
              </>
            )}
            {test && !test.ok && (
              <span className="voice-error">
                Błąd syntezy: {test.detail}
                {test.hint ? ` — ${test.hint}` : ''}
                {test.code ? ` (${test.code})` : ''}
              </span>
            )}
          </div>
        </div>
        {test?.ok && test.wavBase64 && (
          <audio
            className="voice-audio"
            data-voice="test-audio"
            controls
            autoPlay
            src={`data:audio/wav;base64,${test.wavBase64}`}
          />
        )}
      </div>

      {/* Krok 4 — zapis */}
      <div className="voice-step">
        <div className="voice-step-head">
          <span className="voice-step-num">4</span> Zapis profilu i ustawienie dla postaci
        </div>
        <div className="field-row">
          <label className="voice-inline-field">
            <span className="field-label">Id profilu</span>
            <input
              data-voice="profile-id"
              type="text"
              value={profileId}
              onChange={(e) => setProfileId(e.target.value)}
              placeholder={`${companionId}-voice`}
              maxLength={32}
              spellCheck={false}
              disabled={pending !== null}
            />
          </label>
          <label className="voice-inline-field grow">
            <span className="field-label">Nazwa profilu</span>
            <input
              data-voice="name"
              type="text"
              value={profileName}
              onChange={(e) => setProfileName(e.target.value)}
              maxLength={80}
              disabled={pending !== null}
            />
          </label>
        </div>
        <p className="field-hint">
          Zapisuje <span className="mono">data/voices/&lt;id&gt;/ref_audio.wav</span>, <span className="mono">ref_text.txt</span> i{' '}
          <span className="mono">profile.json</span> (istniejący profil → kopia w <span className="mono">data/backups/voices/</span>),
          a potem ustawia tryb klonowania z tym profilem i silnikiem dla postaci {companionName}.
        </p>
        <div className="test-row">
          <button className="btn primary" data-voice="save" onClick={runSave} disabled={!draftReady || !transcriptOk || pending !== null}>
            {pending === 'save' ? 'Zapisuję…' : 'Zapisz profil i ustaw'}
          </button>
          <button className="btn small ghost" data-voice="reset" onClick={resetLocal} disabled={pending !== null}>
            Wyczyść
          </button>
          <div className="test-result" data-voice="save-status">
            {pending === 'save' && 'Zapisuję profil głosu i aktualizuję ustawienia postaci…'}
            {save && save.ok && save.profile && (
              <>
                Zapisano profil <strong>{save.profile.id}</strong> ({save.profile.engine}, {num(save.profile.durationS, 1)} s) ·{' '}
                {save.applied ? 'ustawiony dla postaci' : 'nie udało się zastosować w ustawieniach'}
                {save.profile.backup ? ` · kopia: data/${save.profile.backup}` : ''}
              </>
            )}
            {save && !save.ok && (
              <span className="voice-error">
                Błąd zapisu: {save.detail}
                {save.code ? ` (${save.code})` : ''}
              </span>
            )}
          </div>
        </div>
        {save && save.ok && (save.warnings?.length ?? 0) > 0 && (
          <ul className="voice-warnings" data-voice="save-warnings">
            {save.warnings!.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        )}
      </div>

      {localError && (
        <div className="info-box warn" data-voice="local-error">
          {localError}
        </div>
      )}
      <div className="info-box warn">
        <strong>Prywatność:</strong> klip, profil i wygenerowane próbki zostają wyłącznie na tym komputerze. Klon prawdziwej
        seiyuu jest przeznaczony tylko do prywatnego użytku — bez publikacji i streamu. Eksport paczki usuwa prywatne refy
        głosu (paczka przenosi tylko ustawienia placeholder).
      </div>
    </div>
  );
}
