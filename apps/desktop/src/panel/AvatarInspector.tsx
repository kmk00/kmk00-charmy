import { useEffect, useRef, useState } from 'react';
import type { AvatarModelsResult, Companion, Emotion, RendererKind } from '../shared/protocol';
import { EMOTION_LABELS } from '../shared/protocol';
import { EMOTION_ORDER, avatarKey, getAvatarMapping } from '../shared/avatarMappings';
import type { Stage, StageDebugInfo } from '../overlay/stage/types';

function formatBytes(bytes: number | undefined | null): string {
  const n = Number(bytes) || 0;
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  if (n < 1024 * 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(1)} MB`;
  return `${(n / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

function mappingSummary(kind: RendererKind, spec: { params?: Record<string, number>; weights?: Record<string, number> } | undefined): string {
  if (!spec) return '—';
  if (kind === 'live2d') {
    const entries = Object.entries(spec.params ?? {});
    if (!entries.length) return 'bazowy (neutral)';
    return entries.map(([id, value]) => `${id.replace(/^Param/, '')} ${value}`).join(' · ');
  }
  const entries = Object.entries(spec.weights ?? {});
  if (!entries.length) return '—';
  return entries.map(([id, value]) => `${id} ×${value}`).join(' · ');
}

/** M3-03: live avatar mapping inspector — preview stage + mapping tables + live model parameters. */
export function AvatarInspector({
  companion,
  avatarModels,
  onRefresh,
}: {
  companion: Companion;
  avatarModels: AvatarModelsResult | null;
  onRefresh: () => void;
}) {
  const kind = companion.avatar.type as RendererKind;
  const model = companion.avatar.model;
  const key = avatarKey(kind, model);
  const mapping = getAvatarMapping(kind, model);
  const info = avatarModels?.models.find((m) => m.key === key);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const stageRef = useRef<Stage | null>(null);
  const [emotion, setEmotion] = useState<Emotion>('neutral');
  const [intensity, setIntensity] = useState(0.6);
  const [activeMotion, setActiveMotion] = useState<string | null>(null);
  const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading');
  const [error, setError] = useState<string | null>(null);
  const [debug, setDebug] = useState<StageDebugInfo | null>(null);
  const [showAllParams, setShowAllParams] = useState(false);
  const emotionRef = useRef<Emotion>('neutral');
  const intensityRef = useRef(0.6);
  emotionRef.current = emotion;
  intensityRef.current = intensity;

  useEffect(() => {
    setEmotion('neutral');
    setIntensity(0.6);
    setActiveMotion(null);
    setStatus('loading');
    setError(null);
    setDebug(null);
    setShowAllParams(false);
  }, [key]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    let cancelled = false;
    let created: Stage | null = null;
    let poll = 0;
    setStatus('loading');
    setError(null);
    setDebug(null);
    (async () => {
      try {
        const options = {
          canvas,
          width: 300,
          height: 380,
          scale: companion.avatar.scale || 1,
          onLog: (msg: string) => console.debug('[avatar preview]', msg),
        };
        if (kind === 'vrm') {
          const mod = await import('../overlay/stage/vrm');
          if (cancelled) return;
          created = new mod.VrmStage(options);
        } else {
          const mod = await import('../overlay/stage/live2d');
          if (cancelled) return;
          created = new mod.Live2DStage(options);
        }
        await created.load();
        if (cancelled) {
          created.dispose();
          return;
        }
        stageRef.current = created;
        created.setEmotion(emotionRef.current, intensityRef.current);
        created.setState('idle');
        setStatus('ready');
        const stageForPoll = created;
        const refresh = () => {
          try {
            setDebug(stageForPoll.getDebugInfo());
          } catch {
            /* ignore */
          }
        };
        refresh();
        poll = window.setInterval(refresh, 250);
      } catch (err) {
        if (!cancelled) {
          setStatus('error');
          setError(String(err));
        }
      }
    })();
    return () => {
      cancelled = true;
      if (poll) window.clearInterval(poll);
      stageRef.current = null;
      try {
        created?.dispose();
      } catch {
        /* ignore */
      }
    };
  }, [key, kind, companion.avatar.scale]);

  const applyEmotion = (next: Emotion) => {
    setEmotion(next);
    stageRef.current?.setEmotion(next, intensityRef.current);
  };
  const applyIntensity = (value: number) => {
    const v = Math.max(0.15, Math.min(1, value));
    setIntensity(v);
    stageRef.current?.setEmotion(emotionRef.current, v);
  };
  const playMotion = (next: string) => {
    setActiveMotion(next);
    stageRef.current?.playMotion(next);
  };
  const resetPreview = () => {
    setEmotion('neutral');
    setIntensity(0.6);
    setActiveMotion(null);
    const st = stageRef.current;
    if (st) {
      st.setEmotion('neutral', 0.6);
      st.clearLookAt();
    }
  };

  const files = info?.files ?? [];
  const totalBytes = info?.filesBytes ?? 0;
  const emotionRows = EMOTION_ORDER.map((em) => ({ em, spec: mapping?.emotions?.[em], active: em === emotion }));
  const motionNames = mapping ? Object.keys(mapping.motions) : [];
  const params = debug?.parameters ?? [];
  const visibleParams = showAllParams ? params : params.slice(0, 28);
  const activeTargets = Object.entries(debug?.activeTargets ?? {});

  return (
    <div className="avatar-inspector" data-avatar="inspector">
      <div className="info-box">
        <strong>Inspektor mapowań awatara (M3-03)</strong> — mapowania pochodzą z jednego pliku{' '}
        <span className="mono">avatar-mappings.json</span>, którego używają renderer (live2d.ts / vrm.ts) i ten inspektor. Podgląd na żywo
        uruchamia scenę tej samej klasy co overlay (osobna instancja, tylko w panelu).
        <div className="pack-meta" style={{ marginTop: 6 }}>
          <span className="pack-chip">
            {kind === 'vrm' ? 'VRM 3D' : 'Live2D'} · {model}
          </span>
          <span className="pack-chip">skala {companion.avatar.scale ?? 1}</span>
          <span className="pack-chip">{info?.label ?? mapping?.label ?? 'nieznany model'}</span>
          <span className="pack-chip">{files.length} plików · {formatBytes(totalBytes)}</span>
          {info && <span className={`pack-chip ${info.available ? '' : 'pack-private'}`}>{info.available ? 'pliki modelu OK' : 'brak plików modelu'}</span>}
        </div>
      </div>

      {(!avatarModels || !avatarModels.ok || !mapping || !info) && (
        <div className="info-box warn">
          {!avatarModels
            ? 'Wczytywanie katalogu mapowań…'
            : !avatarModels.ok
              ? `Nie udało się wczytać katalogu mapowań: ${avatarModels.detail ?? 'błąd'}`
              : !mapping
                ? `Ten model (${key}) nie ma jeszcze wpisu w avatar-mappings.json — podgląd użyje domyślnych mapowań renderera.`
                : `Katalog Core nie zawiera wpisu dla ${key}.`}{' '}
          <button className="btn small" onClick={onRefresh}>
            Odśwież katalog
          </button>
        </div>
      )}
      {avatarModels?.errors && avatarModels.errors.length > 0 && (
        <div className="info-box warn">
          {avatarModels.errors.map((e, i) => (
            <div key={i}>⚠ {e}</div>
          ))}
        </div>
      )}

      <div className="avatar-layout">
        <div className="avatar-preview-card">
          <div className="avatar-preview-head">
            <strong>Podgląd na żywo</strong>
            <button className="btn small ghost" disabled={status === 'loading'} onClick={resetPreview}>
              Reset
            </button>
          </div>
          <canvas key={key} ref={canvasRef} width={300} height={380} className="avatar-preview-canvas" data-avatar="canvas" />
          <div className={`avatar-preview-status ${status}`} data-avatar="status">
            {status === 'loading' ? 'Ładowanie podglądu…' : status === 'ready' ? 'Podgląd gotowy (żywy)' : `Błąd podglądu: ${error}`}
          </div>
          <div className="avatar-control-label">Emocja</div>
          <div className="avatar-chips">
            {EMOTION_ORDER.map((em) => (
              <button
                key={em}
                className={`avatar-chip ${emotion === em ? 'active' : ''}`}
                data-avatar-emotion={em}
                disabled={status !== 'ready'}
                onClick={() => applyEmotion(em)}
                title={em}
              >
                {EMOTION_LABELS[em]}
              </button>
            ))}
          </div>
          <label className="avatar-intensity">
            <span className="field-hint">Intensywność: {intensity.toFixed(2)}</span>
            <input
              type="range"
              min={0.15}
              max={1}
              step={0.05}
              value={intensity}
              data-avatar="intensity"
              disabled={status !== 'ready'}
              onChange={(e) => applyIntensity(Number(e.target.value))}
            />
          </label>
          <div className="avatar-control-label">Ruch (proceduralny)</div>
          <div className="avatar-chips">
            {motionNames.map((name) => (
              <button
                key={name}
                className={`avatar-chip ${activeMotion === name ? 'active' : ''}`}
                data-avatar-motion={name}
                disabled={status !== 'ready'}
                onClick={() => playMotion(name)}
              >
                {name}
              </button>
            ))}
          </div>
          <div className="avatar-active" data-avatar="active">
            <div>
              <span className="field-hint">Aktywne mapowanie:</span>{' '}
              <strong>
                {emotion} · {intensity.toFixed(2)}
              </strong>
              {debug?.motion ? (
                <>
                  {' '}
                  · ruch <strong>{debug.motion}</strong>
                </>
              ) : null}
            </div>
            <div className="avatar-targets">
              {activeTargets.length === 0 && <span className="field-hint">brak aktywnych parametrów (ładowanie…)</span>}
              {activeTargets.map(([id, value]) => (
                <span key={id} className="pack-chip mono" data-avatar-target={id}>
                  {id.replace(/^Param/, '')} = {value}
                </span>
              ))}
            </div>
            <div className="field-hint">
              Parametry modelu (live): <strong>{params.length}</strong>
              {debug ? ` · ${kind === 'vrm' ? 'ekspresje/visemy' : 'parametry Cubism'}` : ''}
            </div>
          </div>
        </div>

        <div className="avatar-details">
          <div>
            <h4 className="diag-h">Emocje → mapowanie ({kind === 'vrm' ? 'wagi ekspresji' : 'parametry Cubism'})</h4>
            <div className="field-hint" style={{ marginBottom: 6 }}>
              Wzór: <span className="mono">{mapping?.emotionFormula ?? '—'}</span>
            </div>
            <table className="diag-table" data-avatar="emotions-table">
              <thead>
                <tr>
                  <th>Emocja</th>
                  <th>{kind === 'vrm' ? 'Ekspresje (waga)' : 'Parametry (wartość docelowa)'}</th>
                  <th>Opis</th>
                </tr>
              </thead>
              <tbody>
                {emotionRows.map(({ em, spec, active }) => (
                  <tr key={em} className={active ? 'avatar-row-active' : ''} onClick={() => applyEmotion(em)} style={{ cursor: 'pointer' }}>
                    <td>
                      <strong>{EMOTION_LABELS[em]}</strong> <span className="mono diag-muted">{em}</span>
                    </td>
                    <td className="mono avatar-map-cell">{mappingSummary(kind, spec)}</td>
                    <td className="diag-muted">{spec?.description ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div>
            <h4 className="diag-h">Ruchy (proceduralne, {motionNames.length})</h4>
            <table className="diag-table" data-avatar="motions-table">
              <thead>
                <tr>
                  <th>Ruch</th>
                  <th>Czas</th>
                  <th>Opis</th>
                  <th>Mapowanie</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {motionNames.map((name) => {
                  const spec = mapping!.motions[name];
                  return (
                    <tr key={name}>
                      <td className="mono">{name}</td>
                      <td>{spec.durationS.toFixed(2)} s</td>
                      <td className="diag-muted">{spec.description}</td>
                      <td className="mono avatar-map-cell">{spec.mapping}</td>
                      <td>
                        <button className="btn small ghost" disabled={status !== 'ready'} onClick={() => playMotion(name)}>
                          Odtwórz
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <div className="diag-grid">
            <div className="diag-card">
              <h4>Lip sync</h4>
              <div className="field-hint">{mapping?.lipSync.description ?? '—'}</div>
              <div className="pack-meta" style={{ marginTop: 4 }}>
                {kind === 'live2d' && mapping?.lipSync.vowelForm
                  ? Object.entries(mapping.lipSync.vowelForm).map(([vowel, value]) => (
                      <span key={vowel} className="pack-chip mono">
                        {vowel} → {value}
                      </span>
                    ))
                  : null}
                {kind === 'vrm' && mapping?.lipSync.vowelToPreset
                  ? Object.entries(mapping.lipSync.vowelToPreset).map(([vowel, preset]) => (
                      <span key={vowel} className="pack-chip mono">
                        {vowel} → {preset}
                      </span>
                    ))
                  : null}
              </div>
              <ul className="avatar-rule-list">
                {(mapping?.lipSync.params ?? []).map((line, i) => (
                  <li key={i} className="mono">
                    {line}
                  </li>
                ))}
              </ul>
            </div>
            <div className="diag-card">
              <h4>Look-at</h4>
              <div className="field-hint">{mapping?.lookAt.description ?? '—'}</div>
              <ul className="avatar-rule-list">
                {Object.entries(mapping?.lookAt.params ?? {}).map(([param, formula]) => (
                  <li key={param}>
                    <span className="mono">{param}</span> ← <span className="mono">{formula}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>

          <div>
            <h4 className="diag-h">Strefy dotyku (hit zones)</h4>
            <table className="diag-table" data-avatar="zones-table">
              <thead>
                <tr>
                  <th>Strefa</th>
                  <th>Reguła</th>
                  <th>Opis</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(mapping?.hitZones ?? {}).map(([zone, spec]) => (
                  <tr key={zone}>
                    <td className="mono">{zone}</td>
                    <td className="mono avatar-map-cell">{spec.rule}</td>
                    <td className="diag-muted">{spec.description}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div>
            <h4 className="diag-h">
              Parametry modelu (live) — {params.length} {kind === 'vrm' ? 'ekspresji/visemów' : 'parametrów Cubism'}
            </h4>
            <div className="pack-meta" data-avatar="params">
              {visibleParams.map((p) => (
                <span key={p} className="pack-chip mono">
                  {p}
                </span>
              ))}
              {params.length === 0 && <span className="field-hint">ładowanie podglądu…</span>}
            </div>
            {params.length > 28 && (
              <button className="btn small ghost" style={{ marginTop: 6 }} onClick={() => setShowAllParams((v) => !v)}>
                {showAllParams ? 'Pokaż mniej' : `Pokaż wszystkie (${params.length})`}
              </button>
            )}
          </div>

          <div className="info-box">
            <strong>Pliki modelu ({files.length}, {formatBytes(totalBytes)}):</strong>{' '}
            {files.map((f) => (
              <span key={f.path} className="pack-chip mono" style={{ marginRight: 4 }}>
                {f.name} ({formatBytes(f.sizeBytes)})
              </span>
            ))}
            {files.length === 0 && <span className="field-hint">brak danych — odśwież katalog</span>}
            {(mapping?.notes ?? []).length > 0 && (
              <ul className="avatar-rule-list">
                {mapping!.notes.map((note, i) => (
                  <li key={i}>{note}</li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
