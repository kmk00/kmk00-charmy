import { useEffect, useMemo, useState } from 'react';
import { EMOTIONS, bubbleLanguageLabel, providerLabel } from '../shared/protocol';

export interface CreatorStatus {
  pending: boolean;
  ok?: boolean;
  detail?: string;
  code?: string;
  problems?: string[];
  needsOverwrite?: boolean;
  createdId?: string;
  createdName?: string;
  warnings?: string[];
}

interface Props {
  existingIds: string[];
  status: CreatorStatus | null;
  onClose: () => void;
  onSubmit: (payload: Record<string, unknown>, activate: boolean) => void;
}

const ARCHETYPES: { id: string; label: string; blurb: string }[] = [
  { id: 'spokojna', label: 'Spokojna / opanowana', blurb: 'Krótkie zdania, dystans, cicha ironia.' },
  { id: 'energiczna', label: 'Energiczna / optymistyczna', blurb: 'Żywiołowa, ciekawska, zaraża humorem.' },
  { id: 'tsundere', label: 'Zadziorna / tsundere', blurb: 'Cięty język, duma i ukryta troska.' },
  { id: 'mentorka', label: 'Mentorka / opiekunka', blurb: 'Ciepła, cierpliwa, praktyczna rada.' },
  { id: 'tajemnicza', label: 'Tajemnicza / nocna', blurb: 'Enigmatyczna, refleksyjna, nocna dusza.' },
  { id: 'zartobliwa', label: 'Żartobliwa / psotna', blurb: 'Przekorna, szybka riposta, żarty.' },
];

const MOTIONS = ['greet', 'nod', 'shake', 'laugh', 'tease', 'turn_away', 'pout', 'think'];
const AVATARS: { id: 'live2d' | 'vrm'; label: string; model: string; desc: string }[] = [
  { id: 'live2d', label: 'Live2D · Haru', model: 'haru', desc: 'Ilustrowana postać 2D z mimiką i ruchami proceduralnymi.' },
  { id: 'vrm', label: 'VRM 3D · VRoid', model: 'vrm-sample', desc: 'Model 3D z ekspresjami, viseme i kołysaniem idle.' },
];

function slugify(value: string): string {
  const map: Record<string, string> = {
    ą: 'a', ć: 'c', ę: 'e', ł: 'l', ń: 'n', ó: 'o', ś: 's', ź: 'z', ż: 'z',
    Ą: 'a', Ć: 'c', Ę: 'e', Ł: 'l', Ń: 'n', Ó: 'o', Ś: 's', Ź: 'z', Ż: 'z',
  };
  return value
    .replace(/[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]/g, (ch) => map[ch] ?? ch)
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 48);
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

export function CharacterCreatorModal({ existingIds, status, onClose, onSubmit }: Props) {
  const [name, setName] = useState('');
  const [id, setId] = useState('');
  const [idTouched, setIdTouched] = useState(false);
  const [tagline, setTagline] = useState('');
  const [adult, setAdult] = useState(true);
  const [mode, setMode] = useState<'friend' | 'mentor' | 'romance'>('friend');
  const [canon, setCanon] = useState<'original' | 'arima-kana'>('original');
  const [avatarType, setAvatarType] = useState<'live2d' | 'vrm'>('live2d');
  const [archetype, setArchetype] = useState('spokojna');
  const [background, setBackground] = useState('');
  const [personality, setPersonality] = useState('');
  const [speechStyle, setSpeechStyle] = useState('');
  const [personaText, setPersonaText] = useState('');
  const [voiceEngine, setVoiceEngine] = useState<'qwen3-tts' | 'voxcpm2'>('qwen3-tts');
  const [placeholderVoice, setPlaceholderVoice] = useState('Ono_Anna');
  const [llmProvider, setLlmProvider] = useState<'opencode-go' | 'ollama'>('opencode-go');
  const [llmModel, setLlmModel] = useState('deepseek-v4.1-flash');
  const [bubbleLanguage, setBubbleLanguage] = useState<'en' | 'pl' | 'ja'>('pl');
  const [greetingJa, setGreetingJa] = useState('……はじめまして。よろしくね。');
  const [greetingGloss, setGreetingGloss] = useState('...Nice to meet you.');
  const [greetingEmotion, setGreetingEmotion] = useState('soft');
  const [greetingIntensity, setGreetingIntensity] = useState('0.45');
  const [greetingMotion, setGreetingMotion] = useState('greet');
  const [activate, setActivate] = useState(true);
  const [overwriteOk, setOverwriteOk] = useState(false);

  const autoId = useMemo(() => slugify(name) || 'nowa-postac', [name]);
  const effectiveId = idTouched ? slugify(id) : autoId;
  const idExists = existingIds.includes(effectiveId);
  const archetypeInfo = ARCHETYPES.find((a) => a.id === archetype) ?? ARCHETYPES[0];
  const avatarInfo = AVATARS.find((a) => a.id === avatarType) ?? AVATARS[0];
  const pending = Boolean(status?.pending);
  const needsOverwrite = Boolean(status?.needsOverwrite || (status?.code === 'pack_exists' && idExists));
  const romanceBlocked = mode === 'romance' && (!adult || canon !== 'original');
  const canSubmit = Boolean(name.trim() && effectiveId && !pending && !romanceBlocked && (!needsOverwrite || overwriteOk));

  useEffect(() => {
    if (canon === 'arima-kana' && mode === 'romance') setMode('friend');
    if (!adult && mode === 'romance') setMode('friend');
  }, [canon, adult, mode]);

  const pickProvider = (provider: 'opencode-go' | 'ollama') => {
    setLlmProvider(provider);
    if (provider === 'opencode-go' && (llmModel.includes(':') || llmModel.startsWith('huihui'))) setLlmModel('deepseek-v4.1-flash');
    if (provider === 'ollama' && !llmModel.includes(':') && !llmModel.startsWith('huihui')) setLlmModel('huihui_ai/gemma-4-abliterated:e4b');
  };

  const submit = () => {
    if (!canSubmit) return;
    const payload: Record<string, unknown> = {
      id: effectiveId,
      name: name.trim(),
      tagline: tagline.trim(),
      adult,
      relationship: { mode, canon },
      avatar: { type: avatarType, model: avatarInfo.model },
      voice: { engine: voiceEngine, placeholder_voice: placeholderVoice.trim() || 'Ono_Anna' },
      llm: { provider: llmProvider, model: llmModel.trim() || (llmProvider === 'opencode-go' ? 'deepseek-v4.1-flash' : 'huihui_ai/gemma-4-abliterated:e4b') },
      bubble: { language: bubbleLanguage },
      persona: { archetype, background: background.trim(), personality: personality.trim(), speechStyle: speechStyle.trim() },
      greeting: {
        ja: greetingJa.trim(),
        gloss: greetingGloss.trim(),
        emotion: greetingEmotion,
        intensity: Number(greetingIntensity) || 0.45,
        motion: greetingMotion || null,
      },
      overwrite: needsOverwrite && overwriteOk,
    };
    if (personaText.trim()) payload.personaText = personaText.trim();
    onSubmit(payload, activate);
  };

  return (
    <div
      className="modal-backdrop creator-backdrop"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget && !pending) onClose();
      }}
    >
      <div className="modal creator-modal ww-modal" role="dialog" aria-modal="true" data-creator-root="1">
        <div className="modal-header ww-modal-head">
          <div className="ww-modal-kicker">CONVENE // KREATOR POSTACI</div>
          <div className="ww-modal-title-row">
            <div>
              <h2>Utwórz nową postać</h2>
              <div className="modal-sub">
                Zdefiniuj tożsamość, formę i charakter — Charmy wygeneruje paczkę <span className="mono">packs/companions/&lt;id&gt;/</span> i od razu doda postać do terminala.
              </div>
            </div>
            <button className="modal-close" onClick={onClose} aria-label="Zamknij" disabled={pending}>
              ✕
            </button>
          </div>
        </div>

        <div className="modal-body creator-body">
          <div className="creator-grid">
            <div className="creator-form">
              <section className="ww-form-section">
                <div className="ww-step">
                  <span className="ww-step-num">01</span>
                  <div>
                    <h4>Tożsamość rezonansu</h4>
                    <p>Imię, identyfikator paczki i krótki opis widoczny na karcie postaci.</p>
                  </div>
                </div>
                <div className="field-row">
                  <Field label="Imię postaci" hint="Widoczne na karcie i w dymkach. Maks. 80 znaków.">
                    <input
                      data-creator="name"
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      placeholder="np. Yuki Amamiya"
                      maxLength={80}
                      autoFocus
                    />
                  </Field>
                  <Field
                    label="Identyfikator (id paczki)"
                    hint={
                      idExists
                        ? `Id „${effectiveId}” już istnieje — przy zapisie trzeba będzie potwierdzić nadpisanie.`
                        : 'Małe litery, cyfry, myślniki. Używany w katalogu paczki i pamięci.'
                    }
                  >
                    <input
                      data-creator="id"
                      value={idTouched ? id : autoId}
                      onChange={(e) => {
                        setIdTouched(true);
                        setId(e.target.value);
                      }}
                      placeholder="np. yuki"
                      spellCheck={false}
                      className={idExists ? 'input-warn' : undefined}
                    />
                  </Field>
                </div>
                <Field label="Tagline / opis" hint="Jedno zdanie na karcie postaci (maks. 300 znaków).">
                  <input
                    data-creator="tagline"
                    value={tagline}
                    onChange={(e) => setTagline(e.target.value)}
                    placeholder="np. Nocna bibliotekarka o ciepłym głosie i ciętej ironii."
                    maxLength={300}
                  />
                </Field>
                <div className="field-row creator-row-3">
                  <Field label="Relacja">
                    <select data-creator="mode" value={mode} onChange={(e) => setMode(e.target.value as typeof mode)}>
                      <option value="friend">Przyjaźń / kompania</option>
                      <option value="mentor">Mentorka / opiekunka</option>
                      <option value="romance" disabled={!adult || canon !== 'original'}>
                        Romans (tylko dorosła, oryginalna)
                      </option>
                    </select>
                  </Field>
                  <Field label="Kanon">
                    <select data-creator="canon" value={canon} onChange={(e) => setCanon(e.target.value as typeof canon)}>
                      <option value="original">Oryginalna postać</option>
                      <option value="arima-kana">Canon: Arima Kana</option>
                    </select>
                  </Field>
                  <Field label="Dorosła postać (18+)">
                    <label className="toggle creator-toggle">
                      <input
                        type="checkbox"
                        data-creator="adult"
                        checked={adult}
                        onChange={(e) => setAdult(e.target.checked)}
                      />
                      <span className="track" aria-hidden="true" />
                      <span className="toggle-label">{adult ? 'tak' : 'nie'}</span>
                    </label>
                  </Field>
                </div>
                {romanceBlocked && (
                  <div className="info-box warn">Romans wymaga zaznaczenia „dorosła postać” i kanonu „oryginalna postać”.</div>
                )}
              </section>

              <section className="ww-form-section">
                <div className="ww-step">
                  <span className="ww-step-num">02</span>
                  <div>
                    <h4>Forma awatara</h4>
                    <p>Wybierz renderer i bazowy model — własne modele Live2D/VRM można podmienić później w plikach paczki.</p>
                  </div>
                </div>
                <div className="avatar-pick">
                  {AVATARS.map((a) => (
                    <button
                      key={a.id}
                      type="button"
                      className={`avatar-option ${avatarType === a.id ? 'active' : ''}`}
                      data-creator="avatar"
                      data-avatar-type={a.id}
                      aria-pressed={avatarType === a.id}
                      onClick={() => setAvatarType(a.id)}
                    >
                      <span className={`avatar-option-icon type-${a.id}`}>{a.id === 'vrm' ? '3D' : '2D'}</span>
                      <span>
                        <strong>{a.label}</strong>
                        <small>{a.desc}</small>
                      </span>
                    </button>
                  ))}
                </div>
              </section>

              <section className="ww-form-section">
                <div className="ww-step">
                  <span className="ww-step-num">03</span>
                  <div>
                    <h4>Osobowość i głos postaci</h4>
                    <p>Archetyp generuje character bible, przykładowe dialogi i reakcje na dotyk. Możesz je potem dopracować w edytorze persony.</p>
                  </div>
                </div>
                <div className="field-row">
                  <Field label="Archetyp" hint={archetypeInfo.blurb}>
                    <select data-creator="archetype" value={archetype} onChange={(e) => setArchetype(e.target.value)}>
                      {ARCHETYPES.map((a) => (
                        <option key={a.id} value={a.id}>
                          {a.label}
                        </option>
                      ))}
                    </select>
                  </Field>
                  <Field label="Tło / kim jest" hint="Opcjonalnie — jedno–dwa zdania. Puste = wygenerowane z archetypu.">
                    <input
                      data-creator="background"
                      value={background}
                      onChange={(e) => setBackground(e.target.value)}
                      placeholder="np. Prowadzi nocną czytelnię w starym mieście."
                    />
                  </Field>
                </div>
                <div className="field-row">
                  <Field label="Osobowość (opcjonalnie)" hint="Puste = opis z archetypu.">
                    <textarea
                      data-creator="personality"
                      rows={2}
                      value={personality}
                      onChange={(e) => setPersonality(e.target.value)}
                      placeholder={archetypeInfo.blurb}
                    />
                  </Field>
                  <Field label="Styl mówienia (opcjonalnie)" hint="Puste = styl z archetypu.">
                    <textarea
                      data-creator="speechStyle"
                      rows={2}
                      value={speechStyle}
                      onChange={(e) => setSpeechStyle(e.target.value)}
                      placeholder="np. Krótkie zdania, złośliwe pytania, bez formalności."
                    />
                  </Field>
                </div>
                <Field
                  label="Własna character bible (opcjonalnie)"
                  hint={`${personaText.length}/20000 znaków. Puste pole = automatyczna persona z archetypu i tła.`}
                >
                  <textarea
                    data-creator="persona"
                    rows={3}
                    value={personaText}
                    onChange={(e) => setPersonaText(e.target.value)}
                    maxLength={20000}
                    placeholder="Zostaw puste, aby wygenerować personę automatycznie…"
                  />
                </Field>
              </section>

              <section className="ww-form-section">
                <div className="ww-step">
                  <span className="ww-step-num">04</span>
                  <div>
                    <h4>Głos, mózg i dymek</h4>
                    <p>Domyślnie OpenCode Go + Qwen3-TTS. Własny klip głosu dodasz później w kreatorze głosu.</p>
                  </div>
                </div>
                <div className="field-row">
                  <Field label="Silnik głosu">
                    <select data-creator="voice" value={voiceEngine} onChange={(e) => setVoiceEngine(e.target.value as typeof voiceEngine)}>
                      <option value="qwen3-tts">Qwen3-TTS (wbudowany głos / klon z klipu)</option>
                      <option value="voxcpm2">VoxCPM2 (klon z placeholdera / klipu)</option>
                    </select>
                  </Field>
                  <Field label="Głos placeholder" hint="Dla Qwen3-TTS: Ono_Anna. VoxCPM2 używa ref_ja.wav.">
                    <input
                      data-creator="placeholder-voice"
                      value={placeholderVoice}
                      onChange={(e) => setPlaceholderVoice(e.target.value)}
                      placeholder="Ono_Anna"
                    />
                  </Field>
                </div>
                <div className="field-row">
                  <Field label="Provider mózgu">
                    <select data-creator="llm-provider" value={llmProvider} onChange={(e) => pickProvider(e.target.value as typeof llmProvider)}>
                      <option value="opencode-go">OpenCode Go (domyślny)</option>
                      <option value="ollama">Ollama (lokalnie)</option>
                    </select>
                  </Field>
                  <Field label="Model">
                    <input
                      data-creator="llm-model"
                      value={llmModel}
                      onChange={(e) => setLlmModel(e.target.value)}
                      placeholder={llmProvider === 'opencode-go' ? 'deepseek-v4.1-flash' : 'huihui_ai/gemma-4-abliterated:e4b'}
                    />
                  </Field>
                </div>
                <Field label="Język dymka">
                  <select data-creator="bubble" value={bubbleLanguage} onChange={(e) => setBubbleLanguage(e.target.value as typeof bubbleLanguage)}>
                    <option value="pl">Polski</option>
                    <option value="en">English</option>
                    <option value="ja">日本語</option>
                  </select>
                </Field>
              </section>

              <section className="ww-form-section">
                <div className="ww-step">
                  <span className="ww-step-num">05</span>
                  <div>
                    <h4>Powitanie na pulpicie</h4>
                    <p>Pierwsza kwestia, gdy postać pojawi się na ekranie. Głos zawsze mówi po japońsku, dymek w wybranym języku.</p>
                  </div>
                </div>
                <div className="field-row">
                  <Field label="Kwestia po japońsku (ja)">
                    <input data-creator="greeting-ja" value={greetingJa} onChange={(e) => setGreetingJa(e.target.value)} placeholder="……はじめまして。よろしくね。" />
                  </Field>
                  <Field label="Dymek (gloss)">
                    <input data-creator="greeting-gloss" value={greetingGloss} onChange={(e) => setGreetingGloss(e.target.value)} placeholder="...Nice to meet you." />
                  </Field>
                </div>
                <div className="field-row creator-row-3">
                  <Field label="Emocja">
                    <select data-creator="greeting-emotion" value={greetingEmotion} onChange={(e) => setGreetingEmotion(e.target.value)}>
                      {EMOTIONS.map((em) => (
                        <option key={em} value={em}>
                          {em}
                        </option>
                      ))}
                    </select>
                  </Field>
                  <Field label="Intensywność">
                    <input
                      data-creator="greeting-intensity"
                      type="number"
                      min={0}
                      max={1}
                      step={0.05}
                      value={greetingIntensity}
                      onChange={(e) => setGreetingIntensity(e.target.value)}
                    />
                  </Field>
                  <Field label="Ruch">
                    <select data-creator="greeting-motion" value={greetingMotion} onChange={(e) => setGreetingMotion(e.target.value)}>
                      <option value="">— brak —</option>
                      {MOTIONS.map((m) => (
                        <option key={m} value={m}>
                          {m}
                        </option>
                      ))}
                    </select>
                  </Field>
                </div>
              </section>
            </div>

            <aside className="creator-side">
              <div className="creator-preview ww-creator-preview" data-creator="preview">
                <div className="ww-preview-kicker">PODGLĄD KARTY</div>
                <div className={`ww-preview-art type-${avatarType}`}>
                  <span className="art-halo" aria-hidden="true" />
                  <span className="monogram">{(name.trim().charAt(0) || '?').toUpperCase()}</span>
                  <span className="type-badge">{avatarType === 'vrm' ? 'VRM 3D' : 'Live2D'}</span>
                </div>
                <div className="ww-preview-info">
                  <div className="ww-card-id">RESONATOR // {effectiveId.toUpperCase()}</div>
                  <h3>{name.trim() || 'Nowa postać'}</h3>
                  <p>{tagline.trim() || 'Twój nowy companion na pulpicie — opisz go jednym zdaniem.'}</p>
                  <div className="chips">
                    <span className="chip">💬 {bubbleLanguageLabel(bubbleLanguage)}</span>
                    <span className="chip">✦ {providerLabel(llmProvider)} · {llmModel || '—'}</span>
                    <span className="chip">♪ {voiceEngine}</span>
                    <span className="chip">♡ {mode === 'mentor' ? 'mentorka' : mode === 'romance' ? 'romans' : 'przyjaźń'}</span>
                    {!adult && <span className="chip">canon</span>}
                  </div>
                  <div className="ww-preview-meta">
                    <div><span>Awatar</span><strong>{avatarInfo.label}</strong></div>
                    <div><span>Archetyp</span><strong>{archetypeInfo.label}</strong></div>
                    <div><span>Głos</span><strong>{voiceEngine} · {placeholderVoice || 'Ono_Anna'}</strong></div>
                  </div>
                </div>
              </div>
              <div className="creator-check-list">
                <div><span className="ok">✓</span> <span className="mono">pack.yaml</span> — tożsamość, relacja, awatar, głos, mózg</div>
                <div><span className="ok">✓</span> <span className="mono">persona.md</span> — character bible (auto lub własna)</div>
                <div><span className="ok">✓</span> <span className="mono">examples.jsonl</span> — startowe przykłady dialogów</div>
                <div><span className="ok">✓</span> <span className="mono">events.yaml</span> — reakcje na dotyk (6 typów × 3 warianty)</div>
              </div>
              <label className="toggle creator-activate">
                <input
                  type="checkbox"
                  data-creator="activate"
                  checked={activate}
                  onChange={(e) => setActivate(e.target.checked)}
                />
                <span className="track" aria-hidden="true" />
                <span className="toggle-label">Ustaw nową postać jako aktywną na pulpicie</span>
              </label>
            </aside>
          </div>

          {(status?.detail || (status?.problems?.length ?? 0) > 0) && (
            <div className={`info-box ${status?.ok === false ? 'warn' : status?.ok ? 'ok' : ''}`} data-creator="status">
              {status?.pending ? '⏳ Tworzę paczkę postaci…' : null}
              {!status?.pending && status?.detail ? <div>{status.ok ? '✓ ' : '⚠ '}{status.detail}</div> : null}
              {!status?.pending && status?.problems?.length ? (
                <ul className="creator-problems">
                  {status.problems.map((p, i) => (
                    <li key={i}>{p}</li>
                  ))}
                </ul>
              ) : null}
              {!status?.pending && status?.warnings?.length ? (
                <ul className="creator-problems">
                  {status.warnings.map((w, i) => (
                    <li key={i}>ℹ {w}</li>
                  ))}
                </ul>
              ) : null}
            </div>
          )}

          {needsOverwrite && (
            <label className="pack-overwrite creator-overwrite">
              <input
                type="checkbox"
                data-creator="overwrite"
                checked={overwriteOk}
                onChange={(e) => setOverwriteOk(e.target.checked)}
              />
              <span>
                Postać o id <span className="mono">{effectiveId}</span> już istnieje — nadpisz pliki paczki (pamięć i ustawienia postaci zostaną zachowane).
              </span>
            </label>
          )}
        </div>

        <div className="creator-footer">
          <div className="creator-footer-hint">
            {effectiveId ? (
              <>
                Paczka: <span className="mono">packs/companions/{effectiveId}/</span>
              </>
            ) : (
              'Wpisz imię postaci, aby wygenerować identyfikator.'
            )}
          </div>
          <div className="btn-row">
            <button type="button" className="btn ghost" onClick={onClose} disabled={pending} data-creator="cancel">
              Anuluj
            </button>
            <button
              type="button"
              className="btn primary ww-primary"
              onClick={submit}
              disabled={!canSubmit}
              data-creator="submit"
            >
              {pending ? 'Tworzę postać…' : needsOverwrite ? 'Nadpisz i utwórz' : '✦ Utwórz postać'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
