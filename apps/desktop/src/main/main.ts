import {
  app,
  BrowserWindow,
  ipcMain,
  screen,
  Tray,
  Menu,
  nativeImage,
  globalShortcut,
  powerMonitor,
  shell,
} from 'electron';
import path from 'node:path';
import fs from 'node:fs';
import http from 'node:http';
import { execFile, spawn, type ChildProcess } from 'node:child_process';
import { WebSocket } from 'ws';

// ---------------------------------------------------------------------------
// Static file server for the built renderer (so fetch/XHR for Live2D & VRM
// assets work from a normal http origin instead of file://)
// ---------------------------------------------------------------------------

const MIME_TYPES: Record<string, string> = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.gif': 'image/gif',
  '.svg': 'image/svg+xml',
  '.ico': 'image/x-icon',
  '.wav': 'audio/wav',
  '.mp3': 'audio/mpeg',
  '.ogg': 'audio/ogg',
  '.woff': 'font/woff',
  '.woff2': 'font/woff2',
  '.ttf': 'font/ttf',
  '.moc3': 'application/octet-stream',
  '.vrm': 'application/octet-stream',
  '.glb': 'model/gltf-binary',
  '.wasm': 'application/wasm',
  '.map': 'application/json',
};

let staticServer: http.Server | null = null;
let staticPort = 0;

function startStaticServer(): Promise<number> {
  const distDir = path.join(__dirname, '..', 'dist');
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      try {
        const urlPath = decodeURIComponent((req.url || '/').split('?')[0]);
        const relative = urlPath === '/' ? 'index.html' : urlPath.replace(/^\/+/, '');
        const filePath = path.normalize(path.join(distDir, relative));
        if (!filePath.startsWith(distDir)) {
          res.writeHead(403);
          res.end('forbidden');
          return;
        }
        fs.stat(filePath, (err, stat) => {
          if (err || !stat.isFile()) {
            res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
            res.end('not found');
            return;
          }
          const ext = path.extname(filePath).toLowerCase();
          res.writeHead(200, {
            'Content-Type': MIME_TYPES[ext] || 'application/octet-stream',
            'Content-Length': stat.size,
            'Cache-Control': 'no-cache',
          });
          fs.createReadStream(filePath).pipe(res);
        });
      } catch {
        res.writeHead(500);
        res.end('error');
      }
    });
    server.on('error', (err) => {
      log('static server error', String(err));
      resolve(0);
    });
    server.listen(0, '127.0.0.1', () => {
      const address = server.address();
      staticPort = typeof address === 'object' && address ? address.port : 0;
      staticServer = server;
      log('static server on', staticPort);
      resolve(staticPort);
    });
  });
}

// ---------------------------------------------------------------------------
// Paths & constants
// ---------------------------------------------------------------------------

const ROOT = process.env.CHARMY_ROOT || path.resolve(__dirname, '../../..');
const DATA_DIR = process.env.CHARMY_DATA_DIR || path.join(ROOT, 'data');
const RUNTIME_FILE = path.join(DATA_DIR, 'runtime.json');
const POSITION_FILE = path.join(DATA_DIR, 'overlay-position.json');
const LOGS_DIR = path.join(DATA_DIR, 'logs');
const DEV = process.env.CHARMY_DEV === '1';
const DEV_URL = 'http://localhost:5273';
const NO_SPAWN = process.env.CHARMY_NO_SPAWN === '1';
const OVERLAY_W = 560;
const OVERLAY_H = 760;

fs.mkdirSync(DATA_DIR, { recursive: true });
fs.mkdirSync(LOGS_DIR, { recursive: true });

function log(...args: unknown[]): void {
  const line = `[${new Date().toISOString()}] ${args.map((a) => (typeof a === 'string' ? a : JSON.stringify(a))).join(' ')}\n`;
  try {
    fs.appendFileSync(path.join(LOGS_DIR, 'desktop.log'), line);
  } catch {
    /* ignore */
  }
  if (process.env.CHARMY_VERBOSE === '1') console.log(line.trimEnd());
}

const sleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

interface RuntimeInfo {
  port: number;
  token: string;
  pid?: number;
}

// ---------------------------------------------------------------------------
// Core process management
// ---------------------------------------------------------------------------

let spawnedCore: ChildProcess | null = null;
let coreOnline = false;

function readRuntime(): RuntimeInfo | null {
  try {
    const raw = JSON.parse(fs.readFileSync(RUNTIME_FILE, 'utf8')) as RuntimeInfo;
    if (typeof raw.port === 'number' && typeof raw.token === 'string') return raw;
  } catch {
    /* not ready */
  }
  return null;
}

function httpHealth(port: number): Promise<boolean> {
  return new Promise((resolve) => {
    const req = http.get({ host: '127.0.0.1', port, path: '/health', timeout: 700 }, (res) => {
      let body = '';
      res.on('data', (c) => (body += c));
      res.on('end', () => {
        try {
          resolve(JSON.parse(body).ok === true);
        } catch {
          resolve(false);
        }
      });
    });
    req.on('error', () => resolve(false));
    req.on('timeout', () => {
      req.destroy();
      resolve(false);
    });
  });
}

async function runtimeAlive(): Promise<RuntimeInfo | null> {
  const rt = readRuntime();
  if (!rt) return null;
  const ok = await httpHealth(rt.port);
  return ok ? rt : null;
}

function findUv(): string {
  const candidates = [process.env.CHARMY_UV, '/usr/bin/uv', '/usr/local/bin/uv', path.join(process.env.HOME || '', '.local/bin/uv')];
  for (const c of candidates) {
    if (c && fs.existsSync(c)) return c;
  }
  return 'uv';
}

async function ensureCore(): Promise<RuntimeInfo | null> {
  const existing = await runtimeAlive();
  if (existing) {
    coreOnline = true;
    log('core already running on port', existing.port);
    return existing;
  }
  if (NO_SPAWN) return null;

  const coreDir = path.join(ROOT, 'services', 'core');
  if (!fs.existsSync(coreDir)) {
    log('core directory missing, not spawning:', coreDir);
    return null;
  }
  const logFile = path.join(LOGS_DIR, 'core.log');
  const fd = fs.openSync(logFile, 'a');
  log('spawning core: uv run --project services/core charmyd');
  try {
    spawnedCore = spawn(findUv(), ['run', '--project', 'services/core', 'charmyd'], {
      cwd: ROOT,
      env: {
        ...process.env,
        CHARMY_DATA_DIR: DATA_DIR,
        CHARMY_REPO_ROOT: ROOT,
      },
      stdio: ['ignore', fd, fd],
    });
    spawnedCore.on('exit', (code) => {
      log('core exited with code', code);
      coreOnline = false;
      spawnedCore = null;
    });
  } catch (err) {
    log('failed to spawn core', String(err));
    return null;
  }

  const deadline = Date.now() + 120_000;
  while (Date.now() < deadline) {
    const rt = await runtimeAlive();
    if (rt) {
      coreOnline = true;
      log('core ready on port', rt.port);
      return rt;
    }
    await sleep(400);
  }
  log('core did not become ready in time');
  return null;
}

// ---------------------------------------------------------------------------
// Overlay positioning
// ---------------------------------------------------------------------------

function defaultOverlayBounds(): { x: number; y: number } {
  const area = screen.getPrimaryDisplay().workArea;
  return { x: area.x + area.width - OVERLAY_W - 28, y: area.y + area.height - OVERLAY_H - 8 };
}

function loadPosition(): { x: number; y: number } | null {
  try {
    const raw = JSON.parse(fs.readFileSync(POSITION_FILE, 'utf8')) as { x: number; y: number };
    if (typeof raw.x !== 'number' || typeof raw.y !== 'number') return null;
    const center = { x: raw.x + OVERLAY_W / 2, y: raw.y + OVERLAY_H / 2 };
    const display = screen.getDisplayNearestPoint({ x: Math.round(center.x), y: Math.round(center.y) });
    const a = display.workArea;
    if (center.x < a.x - 100 || center.x > a.x + a.width + 100 || center.y < a.y - 100 || center.y > a.y + a.height + 100) return null;
    return raw;
  } catch {
    return null;
  }
}

function savePosition(): void {
  if (!overlayWin) return;
  const b = overlayWin.getBounds();
  try {
    fs.writeFileSync(POSITION_FILE, JSON.stringify({ x: b.x, y: b.y }), { mode: 0o600 });
  } catch (err) {
    log('could not save overlay position', String(err));
  }
}

// ---------------------------------------------------------------------------
// Windows
// ---------------------------------------------------------------------------

let panelWin: BrowserWindow | null = null;
let overlayWin: BrowserWindow | null = null;
let tray: Tray | null = null;
let overlayInteractive = false;

const windowLoads: { panel: Promise<void>; overlay: Promise<void> } = {
  panel: Promise.resolve(),
  overlay: Promise.resolve(),
};

function loadPage(win: BrowserWindow, page: 'index.html' | 'overlay.html', query = ''): Promise<void> {
  return new Promise((resolve) => {
    const done = () => resolve();
    win.webContents.once('did-finish-load', done);
    if (DEV) {
      void win.loadURL(`${DEV_URL}/${page}${query}`);
    } else {
      void win.loadURL(`http://127.0.0.1:${staticPort}/${page}${query}`);
    }
  });
}

function applyOverlayMouse(ignore: boolean): void {
  if (!overlayWin) return;
  overlayWin.setIgnoreMouseEvents(ignore, { forward: true });
  overlayInteractive = !ignore;
}

function createPanelWindow(): BrowserWindow {
  const win = new BrowserWindow({
    width: 1120,
    height: 740,
    minWidth: 960,
    minHeight: 640,
    show: false,
    backgroundColor: '#0b0d14',
    title: 'Charmy',
    autoHideMenuBar: true,
    icon: path.join(__dirname, '..', 'build', 'icon.png'),
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false,
    },
  });
  win.on('close', (event) => {
    if (!isQuitting) {
      event.preventDefault();
      win.hide();
    }
  });
  win.once('ready-to-show', () => {
    win.show();
  });
  windowLoads.panel = loadPage(win, 'index.html');
  return win;
}

function createOverlayWindow(): BrowserWindow {
  const pos = loadPosition() ?? defaultOverlayBounds();
  const win = new BrowserWindow({
    width: OVERLAY_W,
    height: OVERLAY_H,
    x: pos.x,
    y: pos.y,
    transparent: true,
    backgroundColor: '#00000000',
    frame: false,
    hasShadow: false,
    resizable: false,
    movable: true,
    minimizable: false,
    maximizable: false,
    fullscreenable: false,
    skipTaskbar: true,
    focusable: false,
    show: false,
    acceptFirstMouse: true,
    title: 'Charmy overlay',
    icon: path.join(__dirname, '..', 'build', 'icon.png'),
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false,
      backgroundThrottling: false,
    },
  });
  win.setAlwaysOnTop(true, 'screen-saver');
  win.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  win.setIgnoreMouseEvents(true, { forward: true });
  win.once('ready-to-show', () => {
    win.showInactive();
    win.setAlwaysOnTop(true, 'screen-saver');
  });
  windowLoads.overlay = loadPage(win, 'overlay.html');
  return win;
}

function showPanel(): void {
  if (!panelWin) return;
  if (panelWin.isMinimized()) panelWin.restore();
  panelWin.show();
  panelWin.focus();
}

function createTray(): void {
  const iconPath = path.join(__dirname, '..', 'build', 'icon.png');
  let image = nativeImage.createFromPath(iconPath);
  if (image.isEmpty()) image = nativeImage.createEmpty();
  tray = new Tray(image.resize({ width: 22, height: 22 }));
  tray.setToolTip('Charmy — desktop companion');
  const rebuild = () => {
    const menu = Menu.buildFromTemplate([
      { label: 'Otwórz panel', click: () => showPanel() },
      {
        label: 'Pokaż / ukryj companionkę',
        click: () => {
          if (!overlayWin) return;
          if (overlayWin.isVisible()) overlayWin.hide();
          else overlayWin.showInactive();
        },
      },
      { type: 'separator' },
      {
        label: 'DND na 30 minut',
        click: () => {
          void automationSendDirect('autonomy.dnd', { minutes: 30 });
        },
      },
      { label: 'Zakończ Charmy', click: () => app.quit() },
    ]);
    tray?.setContextMenu(menu);
  };
  rebuild();
  tray.on('click', () => showPanel());
}

let isQuitting = false;

// ---------------------------------------------------------------------------
// Context helpers (idle + active window via xdotool/xprop)
// ---------------------------------------------------------------------------

function execFileText(cmd: string, args: string[], timeout = 1200): Promise<string | null> {
  return new Promise((resolve) => {
    execFile(cmd, args, { timeout }, (err, stdout) => {
      if (err) resolve(null);
      else resolve(String(stdout));
    });
  });
}

async function getContext(): Promise<{ idleSeconds: number; activeApp: string | null; activeTitle: string | null; music: null }> {
  let idleSeconds = 0;
  try {
    idleSeconds = powerMonitor.getSystemIdleTime();
  } catch {
    /* ignore */
  }
  let activeApp: string | null = null;
  let activeTitle: string | null = null;
  try {
    const id = (await execFileText('xdotool', ['getactivewindow']))?.trim();
    if (id) {
      const title = await execFileText('xdotool', ['getwindowname', id]);
      activeTitle = title ? title.trim().slice(0, 160) : null;
      const cls = await execFileText('xprop', ['-id', id, 'WM_CLASS']);
      const matches = cls ? [...cls.matchAll(/"([^"]*)"/g)].map((m) => m[1]) : [];
      activeApp = matches.length ? matches[matches.length - 1].toLowerCase() : null;
    }
  } catch {
    /* x11 tools may be missing */
  }
  return { idleSeconds, activeApp, activeTitle, music: null };
}

// ---------------------------------------------------------------------------
// Push-to-talk (uiohook-napi with globalShortcut fallback)
// ---------------------------------------------------------------------------

const KEY_MAP: Record<string, string> = {
  F1: 'F1',
  F2: 'F2',
  F3: 'F3',
  F4: 'F4',
  F5: 'F5',
  F6: 'F6',
  F7: 'F7',
  F8: 'F8',
  F9: 'F9',
  F10: 'F10',
  F11: 'F11',
  F12: 'F12',
  RightCtrl: 'CtrlRight',
  Space: 'Space',
  CapsLock: 'CapsLock',
  AltRight: 'AltRight',
  ShiftRight: 'ShiftRight',
};

let pttHotkey = 'F9';
let pttKeycode: number | null = null;
let pttDown = false;
let uiohookStarted = false;
let fallbackRegistered = false;

function sendPtt(phase: 'down' | 'up'): void {
  overlayWin?.webContents.send('charmy:ptt', phase);
}

function setupUiohook(): boolean {
  if (uiohookStarted) return true;
  try {
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    const uio = require('uiohook-napi') as {
      uIOhook: { on(ev: string, cb: (e: { keycode: number }) => void): void; start(): void; stop(): void };
      UiohookKey: Record<string, number>;
    };
    (globalThis as Record<string, unknown>).__charmyUio = uio;
    uio.uIOhook.on('keydown', (e) => {
      if (pttKeycode !== null && e.keycode === pttKeycode && !pttDown) {
        pttDown = true;
        sendPtt('down');
      }
    });
    uio.uIOhook.on('keyup', (e) => {
      if (pttKeycode !== null && e.keycode === pttKeycode && pttDown) {
        pttDown = false;
        sendPtt('up');
      }
    });
    uio.uIOhook.start();
    uiohookStarted = true;
    log('uiohook started');
    return true;
  } catch (err) {
    log('uiohook unavailable, falling back to globalShortcut toggle:', String(err));
    return false;
  }
}

function registerPtt(hotkey: string): void {
  const normalized = KEY_MAP[hotkey] ? hotkey : 'F9';
  const keyName = KEY_MAP[normalized];
  if (fallbackRegistered) {
    globalShortcut.unregisterAll();
    fallbackRegistered = false;
  }
  if (uiohookStarted) {
    const uio = (globalThis as Record<string, unknown>).__charmyUio as { UiohookKey: Record<string, number> } | undefined;
    pttHotkey = normalized;
    pttKeycode = uio ? (uio.UiohookKey[keyName] ?? null) : null;
    log('PTT set to', normalized, 'keycode', pttKeycode);
    return;
  }
  // Fallback: toggle on each key press via Electron accelerator.
  pttHotkey = normalized;
  pttKeycode = null;
  try {
    const accel = normalized === 'RightCtrl' ? 'Control' : normalized;
    globalShortcut.register(accel, () => {
      pttDown = !pttDown;
      sendPtt(pttDown ? 'down' : 'up');
    });
    fallbackRegistered = true;
  } catch (err) {
    log('could not register fallback shortcut', String(err));
  }
}

// ---------------------------------------------------------------------------
// IPC
// ---------------------------------------------------------------------------

function registerIpc(): void {
  ipcMain.handle('runtime:get', async () => {
    const rt = await runtimeAlive();
    return rt;
  });

  ipcMain.handle('context:get', async () => getContext());

  ipcMain.on('overlay:interactive', (_e, interactive: boolean) => {
    // In screenshot automation mode the overlay must stay click-through so a
    // real user's mouse cannot poke the avatar during an unattended run.
    if (process.env.CHARMY_SHOT_DIR) return;
    if (!overlayWin) return;
    if (overlayInteractive === interactive) return;
    applyOverlayMouse(!interactive);
  });

  ipcMain.on('overlay:drag', (_e, dx: number, dy: number) => {
    if (!overlayWin) return;
    const b = overlayWin.getBounds();
    overlayWin.setBounds({ ...b, x: Math.round(b.x + dx), y: Math.round(b.y + dy) });
  });

  ipcMain.on('overlay:drag-end', () => savePosition());

  ipcMain.on('overlay:focus-mode', (_e, enabled: boolean) => {
    if (!overlayWin) return;
    overlayWin.setFocusable(enabled);
    if (enabled) {
      overlayWin.focus();
    } else {
      overlayWin.blur();
    }
  });

  ipcMain.on('ptt:register', (_e, hotkey: string) => registerPtt(hotkey));

  ipcMain.on('panel:open', () => showPanel());
  ipcMain.on('panel:hide', () => panelWin?.hide());

  ipcMain.on('external:open', (_e, url: string) => {
    if (typeof url === 'string' && /^https?:\/\//.test(url)) void shell.openExternal(url);
  });

  ipcMain.on('app:log', (_e, msg: string) => log('[renderer]', String(msg).slice(0, 500)));
  ipcMain.on('window:ready', (_e, channel: string) => log('renderer ready:', channel));
  ipcMain.on('overlay:save-position', () => savePosition());
}

// ---------------------------------------------------------------------------
// Direct core commands triggered from tray (short-lived WS client)
// ---------------------------------------------------------------------------

async function automationSendDirect(type: string, payload: Record<string, unknown>): Promise<void> {
  const rt = await runtimeAlive();
  if (!rt) return;
  const ws = new WebSocket(`ws://127.0.0.1:${rt.port}/ws`);
  ws.on('open', () => {
    ws.send(JSON.stringify({ type: 'hello', payload: { token: rt.token } }));
    setTimeout(() => {
      ws.send(JSON.stringify({ type, payload }));
      setTimeout(() => ws.close(), 300);
    }, 200);
  });
  ws.on('error', () => ws.close());
}

// ---------------------------------------------------------------------------
// Cursor polling for click-through hit testing on X11
// ---------------------------------------------------------------------------

let cursorTimer: NodeJS.Timeout | null = null;
let cursorIntervalMs = 50;

function startCursorPolling(): void {
  if (cursorTimer) return;
  cursorTimer = setInterval(() => {
    if (!overlayWin || overlayWin.isDestroyed() || !overlayWin.isVisible()) return;
    try {
      // During unattended screenshot runs the real cursor must not make the hover
      // toolbar appear in captures (or interfere with look-at).
      if (process.env.CHARMY_SHOT_DIR) {
        overlayWin.webContents.send('overlay:cursor', { x: -1, y: -1, inside: false });
        return;
      }
      const pt = screen.getCursorScreenPoint();
      const b = overlayWin.getBounds();
      const x = pt.x - b.x;
      const y = pt.y - b.y;
      overlayWin.webContents.send('overlay:cursor', {
        x,
        y,
        inside: x >= 0 && y >= 0 && x <= b.width && y <= b.height,
      });
    } catch {
      /* ignore */
    }
  }, cursorIntervalMs);
}

// ---------------------------------------------------------------------------
// Screenshot automation (for docs + smoke E2E)
// ---------------------------------------------------------------------------

class AutoCoreClient {
  private ws: WebSocket | null = null;
  snapshot: any = null;
  events: any[] = [];
  private waiters: { pred: (ev: any) => boolean; resolve: (ev: any) => void; timer: NodeJS.Timeout; label: string }[] = [];

  constructor(private rt: RuntimeInfo) {}

  async connect(): Promise<void> {
    await new Promise<void>((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error('ws connect timeout')), 5000);
      const ws = new WebSocket(`ws://127.0.0.1:${this.rt.port}/ws`);
      this.ws = ws;
      ws.on('open', () => {
        ws.send(JSON.stringify({ type: 'hello', payload: { token: this.rt.token } }));
      });
      ws.on('message', (data) => {
        let ev: any;
        try {
          ev = JSON.parse(String(data));
        } catch {
          return;
        }
        if (ev.type === 'init') {
          this.snapshot = ev.payload.snapshot;
          clearTimeout(timer);
          resolve();
        }
        if (ev.type === 'snapshot') this.snapshot = ev.payload;
        this.events.push(ev);
        if (this.events.length > 400) this.events.shift();
        for (const w of [...this.waiters]) {
          if (w.pred(ev)) {
            clearTimeout(w.timer);
            this.waiters = this.waiters.filter((x) => x !== w);
            w.resolve(ev);
          }
        }
      });
      ws.on('error', (err) => {
        clearTimeout(timer);
        reject(err);
      });
    });
  }

  send(type: string, payload: Record<string, unknown> = {}): void {
    this.ws?.send(JSON.stringify({ type, payload }));
  }

  waitFor(label: string, pred: (ev: any) => boolean, timeoutMs = 30_000, fromIndex = 0): Promise<any | null> {
    // First look in already received events (fromIndex..).
    for (let i = fromIndex; i < this.events.length; i++) {
      if (pred(this.events[i])) return Promise.resolve(this.events[i]);
    }
    return new Promise((resolve) => {
      const timer = setTimeout(() => {
        this.waiters = this.waiters.filter((w) => w !== entry);
        log(`[auto] timeout waiting for ${label}`);
        resolve(null);
      }, timeoutMs);
      const entry = {
        pred,
        resolve: (ev: any) => resolve(ev),
        timer,
        label,
      };
      this.waiters.push(entry);
    });
  }

  close(): void {
    try {
      this.ws?.close();
    } catch {
      /* ignore */
    }
  }
}

/** Rough WAV (PCM16 mono) duration from a base64 audio.line event, without decoding. */
function approxWavDurationMs(ev: any): number | null {
  try {
    const b64 = ev?.payload?.dataBase64;
    if (typeof b64 !== 'string' || b64.length < 100) return null;
    const bytes = Math.floor((b64.length * 3) / 4) - 44;
    if (bytes <= 0) return null;
    if (ev?.payload?.sampleRate) return (bytes / (Number(ev.payload.sampleRate) * 2)) * 1000;
    return (bytes / (24000 * 2)) * 1000; // Qwen3-TTS worker outputs 24 kHz PCM16 mono
  } catch {
    return null;
  }
}

/** Delay before capturing a line bubble so most of its text is already revealed. */
function bubbleWaitMs(ev: any): number {
  if (ev?.type !== 'audio.line') return 1100;
  const d = approxWavDurationMs(ev);
  if (!d) return 1800;
  return Math.max(1000, Math.min(5000, d * 0.93));
}

async function captureWindow(win: BrowserWindow | null, dir: string, name: string): Promise<string | null> {
  if (!win || win.isDestroyed()) return null;
  try {
    const image = await win.webContents.capturePage();
    const file = path.join(dir, name);
    fs.writeFileSync(file, image.toPNG());
    log('[auto] captured', file);
    return file;
  } catch (err) {
    log('[auto] capture failed', name, String(err));
    return null;
  }
}

async function runAutomation(): Promise<void> {
  const dir = process.env.CHARMY_SHOT_DIR;
  if (!dir) return;
  const scenario = process.env.CHARMY_SHOT_SCENARIO || 'm1';
  fs.mkdirSync(dir, { recursive: true });

  // Transparent windows keep their alpha in the PNGs; docs compositing is done
  // later so the actual app pixels stay untouched.
  const rt = await coreReady;
  if (!rt) {
    log('[auto] core not ready, aborting automation');
    setTimeout(() => app.quit(), 500);
    return;
  }

  try {
    if (scenario === 'panel') {
      await Promise.all([windowLoads.panel, windowLoads.overlay]);
      await sleep(2500);
      await captureWindow(panelWin, dir, 'panel.png');
      return;
    }

    // Connect before the overlay can fire stage.ready so no greeting event is missed.
    const client = new AutoCoreClient(rt);
    await client.connect();
    log('[auto] connected; scenario m1');

    await Promise.all([windowLoads.panel, windowLoads.overlay]);
    await sleep(1500);

    const companions: any[] = client.snapshot?.companions || [];
    const first = companions.find((c) => c.avatar?.type === 'live2d') || companions[0];
    const second = companions.find((c) => c.id !== first?.id);

    // Make sure the Live2D companion is active at the start.
    let firstIdx = 0;
    if (first && client.snapshot?.activeCompanionId !== first.id) {
      const idx = client.events.length;
      client.send('companion.activate', { companionId: first.id });
      await client.waitFor('activate first', (ev) => ev.type === 'snapshot' && ev.payload?.activeCompanionId === first.id, 15_000, idx);
      firstIdx = idx;
    }
    await sleep(800);
    await captureWindow(panelWin, dir, 'M1-01-panel.png');

    // 2. Greeting on the overlay — capture while the bubble is mid-playback.
    if (first) {
      const greetLine = await client.waitFor(
        'first greeting line',
        (ev) => ev.type === 'utterance.line' && ev.payload?.companionId === first.id && String(ev.payload?.turnId || '').startsWith('greet'),
        120_000,
        firstIdx,
      );
      if (greetLine) {
        const greetAudio = await client.waitFor(
          'first greeting audio',
          (ev) => (ev.type === 'audio.line' || ev.type === 'audio.none') && ev.payload?.lineId === greetLine.payload.lineId,
          120_000,
          firstIdx,
        );
        await sleep(bubbleWaitMs(greetAudio));
        await captureWindow(overlayWin, dir, 'M1-02-overlay-greeting.png');
        await client.waitFor('first greeting end', (ev) => ev.type === 'utterance.end' && ev.payload?.turnId === greetLine.payload.turnId, 120_000, firstIdx);
        await sleep(2800);
      }
      await captureWindow(overlayWin, dir, 'M1-03-overlay-idle.png');
    }

    // 3. Chat turn.
    const startIdx = client.events.length;
    client.send('user.text', { text: 'Cześć Kana. Miałem dzisiaj długi dzień przy komputerze. Powiedz coś od siebie.' });
    const chatEvent = await client.waitFor(
      'chat outcome',
      (ev) => {
        if (!ev.payload || ev.payload.companionId !== first?.id) return false;
        const t = String(ev.payload.turnId || '');
        if (t.startsWith('greet') || t.startsWith('auto') || t.startsWith('react') || t.startsWith('tts-test')) return false;
        if (ev.type === 'utterance.line') return true;
        if (ev.type === 'utterance.end') return true; // error path: end without a line
        return false;
      },
      150_000,
      startIdx,
    );
    if (chatEvent && chatEvent.type === 'utterance.line') {
      const turnId = chatEvent.payload.turnId;
      const lineId = chatEvent.payload.lineId;
      const audioEv = await client.waitFor(
        'chat first audio',
        (ev) => (ev.type === 'audio.line' || ev.type === 'audio.none') && ev.payload?.lineId === lineId,
        150_000,
        startIdx,
      );
      await sleep(bubbleWaitMs(audioEv));
      await captureWindow(overlayWin, dir, 'M1-04-overlay-chat.png');
      await captureWindow(panelWin, dir, 'M1-05-panel-chat.png');
      await client.waitFor('chat end', (ev) => ev.type === 'utterance.end' && ev.payload?.turnId === turnId, 150_000, startIdx);
      await sleep(3000);
    } else {
      await captureWindow(overlayWin, dir, 'M1-04-overlay-chat.png');
      await captureWindow(panelWin, dir, 'M1-05-panel-chat.png');
    }

    // 3b. Second turn: a clean personal fact for the memory screenshot.
    {
      const idx3 = client.events.length;
      client.send('user.text', { text: 'A tak w ogóle, mam na imię Łukasz i lubię herbatę.' });
      const secondLine = await client.waitFor(
        'second chat line',
        (ev) =>
          ev.type === 'utterance.line' &&
          ev.payload?.companionId === first?.id &&
          !String(ev.payload?.turnId || '').startsWith('greet') &&
          !String(ev.payload?.turnId || '').startsWith('auto') &&
          !String(ev.payload?.turnId || '').startsWith('react'),
        150_000,
        idx3,
      );
      if (secondLine) {
        const turnId = secondLine.payload.turnId;
        await client.waitFor('second chat end', (ev) => ev.type === 'utterance.end' && ev.payload?.turnId === turnId, 150_000, idx3);
        await sleep(3800); // give the background memory extraction time to finish
      }
    }

    // 4. Panel: companion settings -> memory tab.
    const activeId = first?.id || client.snapshot?.activeCompanionId || 'kana';
    panelWin?.webContents.send('charmy:automation', { action: 'ui.companion', companionId: activeId, tab: 'memory' });
    await sleep(1500);
    await captureWindow(panelWin, dir, 'M1-06-panel-memory.png');
    panelWin?.webContents.send('charmy:automation', { action: 'ui.close' });
    await sleep(400);

    // 5. Switch to the second companion (VRM) and capture its greeting.
    if (second) {
      const idx2 = client.events.length;
      client.send('companion.activate', { companionId: second.id });
      const greetLine = await client.waitFor(
        'second companion greeting line',
        (ev) => ev.type === 'utterance.line' && ev.payload?.companionId === second.id && String(ev.payload?.turnId || '').startsWith('greet'),
        120_000,
        idx2,
      );
      if (greetLine) {
        const greetAudio = await client.waitFor(
          'second companion audio',
          (ev) => (ev.type === 'audio.line' || ev.type === 'audio.none') && ev.payload?.lineId === greetLine.payload.lineId,
          120_000,
          idx2,
        );
        await sleep(bubbleWaitMs(greetAudio));
        await captureWindow(overlayWin, dir, 'M1-07-overlay-vrm.png');
        await client.waitFor('second companion end', (ev) => ev.type === 'utterance.end' && ev.payload?.turnId === greetLine.payload.turnId, 120_000, idx2);
        await sleep(2800);
      } else {
        await captureWindow(overlayWin, dir, 'M1-07-overlay-vrm.png');
      }
      await captureWindow(panelWin, dir, 'M1-08-panel-switched.png');
    }

    // 6. Global settings modal screenshot.
    panelWin?.webContents.send('charmy:automation', { action: 'ui.global', tab: 'general' });
    await sleep(1000);
    await captureWindow(panelWin, dir, 'M1-09-panel-global.png');
    panelWin?.webContents.send('charmy:automation', { action: 'ui.close' });
    await sleep(300);

    // Write a compact event log for verification.
    const summary = client.events.map((ev) => ({ type: ev.type, payload: ev.payload }));
    fs.writeFileSync(path.join(dir, 'events.json'), JSON.stringify(summary, null, 2));
    client.close();
    log('[auto] automation complete');
  } catch (err) {
    log('[auto] automation failed', String(err));
  } finally {
    await sleep(600);
    isQuitting = true;
    if (process.env.CHARMY_AUTO_QUIT === '1') app.quit();
  }
}

// ---------------------------------------------------------------------------
// App lifecycle
// ---------------------------------------------------------------------------

let coreReady: Promise<RuntimeInfo | null> = Promise.resolve(null);

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on('second-instance', () => showPanel());

  app.commandLine.appendSwitch('autoplay-policy', 'no-user-gesture-required');
  if (process.env.CHARMY_DISABLE_GPU === '1') app.disableHardwareAcceleration();

  app.whenReady().then(async () => {
    registerIpc();
    if (!DEV) await startStaticServer();
    coreReady = ensureCore();
    panelWin = createPanelWindow();
    overlayWin = createOverlayWindow();
    createTray();
    startCursorPolling();
    setupUiohook();
    registerPtt('F9');

    log('app ready; root =', ROOT, 'data =', DATA_DIR);

    if (process.env.CHARMY_SHOT_DIR) {
      void runAutomation();
    }
  });

  app.on('before-quit', () => {
    isQuitting = true;
    if (cursorTimer) clearInterval(cursorTimer);
    globalShortcut.unregisterAll();
    try {
      const uio = (globalThis as Record<string, unknown>).__charmyUio as { uIOhook?: { stop(): void } } | undefined;
      uio?.uIOhook?.stop();
    } catch {
      /* ignore */
    }
    if (spawnedCore && !spawnedCore.killed) {
      spawnedCore.kill('SIGTERM');
    }
    try {
      staticServer?.close();
    } catch {
      /* ignore */
    }
  });

  app.on('window-all-closed', () => {
    // Keep running in tray unless quitting.
    if (isQuitting) app.quit();
  });
}
