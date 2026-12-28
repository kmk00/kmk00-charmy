import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { ConnectionStatus } from '../shared/coreClient';
import type { CoreState, Health, Snapshot } from '../shared/protocol';
import { OverlayController, type BubbleState } from './controller';
import type { HitZone } from './stage/types';

interface CursorPos {
  x: number;
  y: number;
  inside: boolean;
}

interface DragState {
  zone: HitZone;
  startX: number;
  startY: number;
  /** Screen-space origin; stays stable while the window moves under the cursor. */
  startScreenX: number;
  startScreenY: number;
  moved: boolean;
  pointerId: number;
}

function Dots() {
  return (
    <span className="dots" aria-hidden="true">
      <span />
      <span />
      <span />
    </span>
  );
}

export function Overlay() {
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [, setHealth] = useState<Health | null>(null);
  const [conn, setConn] = useState<ConnectionStatus>('connecting');
  const [coreState, setCoreState] = useState<CoreState>('idle');
  const [bubble, setBubble] = useState<BubbleState | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [stageLoading, setStageLoading] = useState(false);
  const [cursorInside, setCursorInside] = useState(false);
  const [inputOpen, setInputOpen] = useState(false);
  const [inputText, setInputText] = useState('');

  const ctrlRef = useRef<OverlayController | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const inputOpenRef = useRef(false);
  const cursorRef = useRef<CursorPos>({ x: -1, y: -1, inside: false });
  const interactiveRef = useRef(false);
  const dragRef = useRef<DragState | null>(null);
  const dragFrameRef = useRef<number | null>(null);
  const pendingDragRef = useRef<{ dx: number; dy: number } | null>(null);
  // Single click = poke; three quick clicks on the head/cheek within 1.6 s = pat.
  // The Core lets `pat` pre-empt a reaction that the first poke already started.
  const clickTimesRef = useRef<number[]>([]);
  const [dragging, setDragging] = useState(false);

  // ---- controller lifecycle -------------------------------------------------
  useEffect(() => {
    const controller = new OverlayController({
      onSnapshot: (snap) => setSnapshot(snap),
      onHealth: (h) => setHealth(h),
      onConn: (status) => setConn(status),
      onState: (state) => setCoreState(state),
      onBubble: (b) => setBubble(b),
      onNotice: (text) => setNotice(text),
      onStageLoading: (loading) => setStageLoading(loading),
      onLog: (message) => {
        console.log('[overlay]', message);
        window.charmy.log(message);
      },
    });
    ctrlRef.current = controller;
    controller.attachContainer(containerRef.current);
    controller.start();
    window.charmy.ready('overlay');

    // Forward idle time + active application class to the Core autonomy loop.
    const pushContext = () => {
      window.charmy
        .getContext()
        .then((ctx) => controller.sendContext(ctx))
        .catch(() => undefined);
    };
    const ctxWarmup = window.setTimeout(pushContext, 2500);
    const ctxTimer = window.setInterval(pushContext, 15000);

    return () => {
      window.clearTimeout(ctxWarmup);
      window.clearInterval(ctxTimer);
      controller.dispose();
      ctrlRef.current = null;
    };
  }, []);

  // ---- click-through hit testing + look-at + PTT ---------------------------
  const updateHitTest = useCallback(() => {
    const controller = ctrlRef.current;
    if (!controller) return;
    const cursor = cursorRef.current;
    let need = false;
    const stage = controller.getStage();
    // Keep the overlay interactive for the whole drag: if the window moves out
    // from under the cursor, hit-testing must not switch click-through on.
    if (inputOpenRef.current || controller.isPttActive() || controller.isDragging()) need = true;
    if (cursor.inside) {
      const el = document.elementFromPoint(cursor.x, cursor.y) as HTMLElement | null;
      if (el && el.closest('[data-interactive]')) need = true;
      else if (stage && stage.isLoaded() && stage.hitTest(cursor.x, cursor.y) !== null) need = true;
    }
    if (need !== interactiveRef.current) {
      interactiveRef.current = need;
      window.charmy.overlaySetInteractive(need);
    }
    setCursorInside(cursor.inside);
    if (!controller.isDragging() && cursor.inside && stage && stage.isLoaded() && stage.hitTest(cursor.x, cursor.y) !== null) {
      const nx = (cursor.x - 280) / 190;
      const ny = -(cursor.y - 330) / 210;
      stage.lookAt(Math.max(-1, Math.min(1, nx)), Math.max(-1, Math.min(1, ny)));
    } else {
      stage?.clearLookAt();
    }
  }, []);

  useEffect(() => {
    inputOpenRef.current = inputOpen;
    updateHitTest();
  }, [inputOpen, updateHitTest]);

  useEffect(() => {
    const offCursor = window.charmy.onCursor((info) => {
      cursorRef.current = info;
      updateHitTest();
    });
    const offPtt = window.charmy.onPtt((phase) => {
      const controller = ctrlRef.current;
      if (!controller) return;
      if (phase === 'down') void controller.startPtt();
      else controller.stopPtt();
    });
    return () => {
      offCursor();
      offPtt();
    };
  }, [updateHitTest]);

  // ---- text input ----------------------------------------------------------
  const openInput = useCallback(() => {
    setInputOpen(true);
    inputOpenRef.current = true;
    window.charmy.overlaySetFocusMode(true);
    window.setTimeout(() => inputRef.current?.focus(), 90);
  }, []);

  const closeInput = useCallback(() => {
    setInputOpen(false);
    inputOpenRef.current = false;
    setInputText('');
    window.charmy.overlaySetFocusMode(false);
  }, []);

  const submitText = useCallback(
    (raw: string) => {
      const text = raw.trim();
      if (!text) return;
      ctrlRef.current?.sendText(text);
      closeInput();
    },
    [closeInput],
  );

  // ---- avatar pointer interactions ----------------------------------------
  // Dragging must use screen-space totals from the pointer-down origin. Using
  // incremental clientX/clientY deltas makes the moving window cancel its own
  // motion (the cursor's local coordinates change every time the window moves),
  // which causes the avatar to jitter or barely move. Offsets are coalesced to
  // one absolute target per animation frame and the main process applies them
  // relative to the window bounds captured at drag start.
  const queueDragOffset = useCallback((dx: number, dy: number) => {
    pendingDragRef.current = { dx, dy };
    if (dragFrameRef.current !== null) return;
    dragFrameRef.current = window.requestAnimationFrame(() => {
      dragFrameRef.current = null;
      const pending = pendingDragRef.current;
      pendingDragRef.current = null;
      if (pending) window.charmy.overlayDrag(pending.dx, pending.dy);
    });
  }, []);

  const flushDragOffset = useCallback(() => {
    if (dragFrameRef.current !== null) {
      window.cancelAnimationFrame(dragFrameRef.current);
      dragFrameRef.current = null;
    }
    const pending = pendingDragRef.current;
    pendingDragRef.current = null;
    if (pending) window.charmy.overlayDrag(pending.dx, pending.dy);
  }, []);

  useEffect(
    () => () => {
      if (dragFrameRef.current !== null) window.cancelAnimationFrame(dragFrameRef.current);
    },
    [],
  );

  const onStagePointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    const controller = ctrlRef.current;
    const stage = controller?.getStage();
    if (!controller || !stage || !stage.isLoaded()) return;
    const zone = stage.hitTest(e.clientX, e.clientY);
    if (!zone) return;
    dragRef.current = {
      zone,
      startX: e.clientX,
      startY: e.clientY,
      startScreenX: e.screenX,
      startScreenY: e.screenY,
      moved: false,
      pointerId: e.pointerId,
    };
    try {
      e.currentTarget.setPointerCapture(e.pointerId);
    } catch {
      /* ignore */
    }
  };

  const onStagePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    const drag = dragRef.current;
    if (!drag || drag.pointerId !== e.pointerId) return;
    const controller = ctrlRef.current;
    const dx = e.screenX - drag.startScreenX;
    const dy = e.screenY - drag.startScreenY;
    if (!drag.moved && Math.hypot(dx, dy) > 6) {
      drag.moved = true;
      controller?.setDragging(true);
      setDragging(true);
      controller?.interaction('drag_start', drag.zone);
      // Re-evaluate hit testing immediately with isDragging()=true so the
      // overlay cannot become click-through in the middle of a fast drag.
      updateHitTest();
    }
    if (drag.moved) {
      queueDragOffset(dx, dy);
    }
  };

  const finishPointer = (e: React.PointerEvent<HTMLDivElement>, cancelled: boolean) => {
    const drag = dragRef.current;
    if (!drag || drag.pointerId !== e.pointerId) return;
    dragRef.current = null;
    try {
      e.currentTarget.releasePointerCapture(e.pointerId);
    } catch {
      /* ignore */
    }
    const controller = ctrlRef.current;
    if (drag.moved) {
      // Make sure the last pointer position is applied before saving bounds.
      flushDragOffset();
      window.charmy.overlayDragEnd();
      controller?.setDragging(false);
      setDragging(false);
      if (!cancelled) controller?.interaction('drag_end', drag.zone);
      return;
    }
    if (cancelled || !controller) return;
    // Click = poke; three quick clicks on the head/cheek within 1.6 s = pat.
    const now = performance.now();
    if (drag.zone === 'head' || drag.zone === 'cheek') {
      const recent = clickTimesRef.current.filter((t) => now - t < 1600);
      recent.push(now);
      window.charmy.log(`click zone=${drag.zone} recent=${recent.length}`);
      if (recent.length >= 3) {
        clickTimesRef.current = [];
        controller.interaction('pat', 'head');
        return;
      }
      clickTimesRef.current = recent;
    }
    controller.interaction('poke', drag.zone);
  };

  // ---- derived UI ----------------------------------------------------------
  const active = useMemo(() => {
    if (!snapshot) return null;
    return snapshot.companions.find((c) => c.id === snapshot.activeCompanionId) ?? snapshot.companions[0] ?? null;
  }, [snapshot]);

  const lineBubbleText = useMemo(() => {
    if (!bubble || bubble.kind !== 'line') return '';
    const chars = Array.from(bubble.text);
    // Finish the typewriter at ~78% of playback so the whole sentence can be
    // read while the last words are still being spoken.
    const reveal = Math.min(1, bubble.progress / 0.78);
    const n = Math.max(1, Math.min(chars.length, Math.ceil(chars.length * reveal)));
    return chars.slice(0, n).join('');
  }, [bubble]);

  let mini: 'listening' | 'transcribing' | 'thinking' | null = null;
  if (!notice && !bubble) {
    if (coreState === 'listening') mini = 'listening';
    else if (coreState === 'transcribing') mini = 'transcribing';
    else if (coreState === 'thinking' || (coreState === 'speaking' && !bubble)) mini = 'thinking';
  }
  const showToolbar = (cursorInside || inputOpen) && !dragging;

  return (
    <div className="overlay">
      <div className="glow" aria-hidden="true" />

      <div
        ref={containerRef}
        className="stage-container"
        onPointerDown={onStagePointerDown}
        onPointerMove={onStagePointerMove}
        onPointerUp={(e) => finishPointer(e, false)}
        onPointerCancel={(e) => finishPointer(e, true)}
      />

      {stageLoading && <div className="stage-loading">wczytywanie postaci…</div>}

      {/* ---- speech bubble ---- */}
      <div className="bubble-layer">
        {notice ? (
          <div className="bubble bubble-notice show" data-interactive>
            <span className="bubble-icon">!</span>
            <span className="bubble-text">{notice}</span>
          </div>
        ) : bubble && bubble.kind === 'line' ? (
          <div className="bubble bubble-line show" data-interactive>
            <div className="bubble-text">{lineBubbleText}</div>
            <div className="bubble-progress" aria-hidden="true">
              <span style={{ width: `${Math.round(bubble.progress * 100)}%` }} />
            </div>
          </div>
        ) : mini === 'listening' ? (
          <div className="bubble bubble-mini bubble-listening show" data-interactive>
            <span className="rec-dot" /> Słucham…
          </div>
        ) : mini === 'transcribing' ? (
          <div className="bubble bubble-mini show" data-interactive>
            Zapisuję… <Dots />
          </div>
        ) : mini === 'thinking' ? (
          <div className="bubble bubble-mini show" data-interactive>
            Myśli <Dots />
          </div>
        ) : null}
      </div>

      {/* ---- hover toolbar ---- */}
      {showToolbar && (
        <div className="toolbar" data-interactive>
          <button
            className="tool-btn"
            title="Napisz wiadomość"
            onClick={() => (inputOpen ? closeInput() : openInput())}
          >
            <span aria-hidden="true">💬</span>
          </button>
          <button
            className="tool-btn tool-ptt"
            title="Przytrzymaj, aby mówić"
            onPointerDown={(e) => {
              e.preventDefault();
              try {
                e.currentTarget.setPointerCapture(e.pointerId);
              } catch {
                /* ignore */
              }
              void ctrlRef.current?.startPtt();
            }}
            onPointerUp={() => ctrlRef.current?.stopPtt()}
            onPointerCancel={() => ctrlRef.current?.stopPtt()}
            onContextMenu={(e) => e.preventDefault()}
          >
            <span aria-hidden="true">🎤</span>
          </button>
          <button className="tool-btn" title="Otwórz panel" onClick={() => window.charmy.openPanel()}>
            <span aria-hidden="true">⚙</span>
          </button>
        </div>
      )}

      {/* ---- text input bar ---- */}
      {inputOpen && (
        <form
          className="input-bar"
          data-interactive
          onSubmit={(e) => {
            e.preventDefault();
            submitText(inputText);
          }}
        >
          <input
            ref={inputRef}
            className="input-field"
            value={inputText}
            onChange={(e) => setInputText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Escape') closeInput();
            }}
            placeholder="Napisz do niej…"
            autoFocus
            spellCheck={false}
          />
          <button type="submit" className="input-send" disabled={!inputText.trim()}>
            Wyślij
          </button>
        </form>
      )}

      {/* ---- hint for first run / offline ---- */}
      {conn !== 'online' && (
        <div className="conn-chip" data-interactive>
          <span className="conn-dot" /> {conn === 'connecting' ? 'łączenie z rdzeniem…' : 'rdzeń offline'}
        </div>
      )}
      {!active && conn === 'online' && (
        <div className="conn-chip" data-interactive>
          brak postaci — otwórz panel
        </div>
      )}
    </div>
  );
}
