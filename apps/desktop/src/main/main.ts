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
import os from 'node:os';
import { execFile, execFileSync, spawn, type ChildProcess } from 'node:child_process';
import { WebSocket } from 'ws';
import type { AutostartInfo } from '../shared/protocol';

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

// M3-06: w spakowanej aplikacji (AppImage/deb) runtime i dane leżą w katalogu użytkownika
// (~/.local/share/charmy/{runtime,data}) — AppImage jest tylko do odczytu, a `uv` potrzebuje
// zapisywalnego katalogu na `.venv` i modele.
const PACKAGED = app.isPackaged;
const XDG_DATA_HOME = process.env.XDG_DATA_HOME || path.join(os.homedir(), '.local', 'share');
const PACKAGED_HOME = path.join(XDG_DATA_HOME, 'charmy');
const ROOT = process.env.CHARMY_ROOT || (PACKAGED ? path.join(PACKAGED_HOME, 'runtime') : path.resolve(__dirname, '../../..'));
const DATA_DIR = process.env.CHARMY_DATA_DIR || (PACKAGED ? path.join(PACKAGED_HOME, 'data') : path.join(ROOT, 'data'));
const PACKS_DIR = process.env.CHARMY_PACKS_DIR || path.join(ROOT, 'packs', 'companions');
const RUNTIME_FILE = path.join(DATA_DIR, 'runtime.json');
const POSITION_FILE = path.join(DATA_DIR, 'overlay-position.json');
const LOGS_DIR = path.join(DATA_DIR, 'logs');

// ---------------------------------------------------------------------------
// Autostart XDG (M3-06) — wpis ~/.config/autostart/charmy.desktop
// ---------------------------------------------------------------------------
function xdgConfigHome(): string {
  return process.env.XDG_CONFIG_HOME || path.join(os.homedir(), '.config');
}
function xdgDataHome(): string {
  return XDG_DATA_HOME;
}
function autostartFilePath(): string {
  return path.join(xdgConfigHome(), 'autostart', 'charmy.desktop');
}
function menuEntryPath(): string {
  return path.join(xdgDataHome(), 'applications', 'charmy.desktop');
}
function desktopExecCommand(): string {
  if (process.env.APPIMAGE) return `"${process.env.APPIMAGE}"`;
  if (app.isPackaged) return `"${process.execPath}"`;
  return `"${path.join(ROOT, 'scripts', 'run.sh')}"`;
}
function autostartDesktopEntry(): string {
  return [
    '[Desktop Entry]',
    'Type=Application',
    'Version=1.0',
    'Name=Charmy',
    'Comment=Desktop anime companion (Live2D/VRM, japanski glos TTS, pamiec)',
    `Exec=${desktopExecCommand()}`,
    `Path=${ROOT}`,
    'Icon=charmy',
    'Terminal=false',
    'Categories=AudioVideo;Utility;',
    'StartupNotify=false',
    'StartupWMClass=charmy',
    'X-GNOME-Autostart-enabled=true',
    'X-GNOME-Autostart-Delay=8',
    '',
  ].join('\n');
}
function displayPath(p: string): string {
  // W UI pokazujemy ścieżki względem katalogu domowego (bez nazwy użytkownika).
  const home = os.homedir();
  return home ? p.split(home + path.sep).join('~' + path.sep) : p;
}
function getAutostartInfo(): AutostartInfo {
  const file = autostartFilePath();
  const menu = menuEntryPath();
  return {
    enabled: fs.existsSync(file),
    path: displayPath(file),
    exec: displayPath(desktopExecCommand()),
    menuEntry: fs.existsSync(menu),
    menuPath: displayPath(menu),
  };
}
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

/**
 * M3-06: przy pierwszym uruchomieniu spakowanej aplikacji kopiuje runtime (usługi, paczki,
 * narzędzia) z resources/root do ~/.local/share/charmy/runtime oraz seed danych (placeholder
 * głosu referencyjnego) do ~/.local/share/charmy/data. Istniejących plików nie nadpisuje.
 */
function seedPackagedHome(): void {
  if (!PACKAGED) return;
  try {
    fs.mkdirSync(LOGS_DIR, { recursive: true });
    const resRoot = path.join(process.resourcesPath, 'root');
    if (!process.env.CHARMY_ROOT && fs.existsSync(resRoot)) {
      fs.mkdirSync(ROOT, { recursive: true });
      fs.cpSync(resRoot, ROOT, { recursive: true, force: false, errorOnExist: false });
      try {
        fs.chmodSync(path.join(ROOT, 'scripts', 'run.sh'), 0o755);
      } catch {
        /* ignore */
      }
    }
    const seedData = path.join(process.resourcesPath, 'seed-data');
    if (fs.existsSync(seedData)) {
      fs.mkdirSync(DATA_DIR, { recursive: true });
      fs.cpSync(seedData, DATA_DIR, { recursive: true, force: false, errorOnExist: false });
    }
    log('packaged home ready; runtime =', ROOT, 'data =', DATA_DIR);
  } catch (err) {
    log('seed packaged home failed', String(err));
  }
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
  fs.mkdirSync(LOGS_DIR, { recursive: true });
  const logFile = path.join(LOGS_DIR, 'core.log');
  const fd = fs.openSync(logFile, 'a');
  // --extra asr: świeży runtime (AppImage/deb) dociąga faster-whisper przy pierwszym starcie,
  // żeby PTT/ASR działało od razu; w repo venv ma już ten extra (szybka weryfikacja).
  log('spawning core: uv run --project services/core --extra asr charmyd');
  try {
    spawnedCore = spawn(findUv(), ['run', '--project', 'services/core', '--extra', 'asr', 'charmyd'], {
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

// Preferred panel size; actual bounds are clamped to the current display so
// the window never opens partially off-screen or under a Cinnamon panel.
const PANEL_W = 1120;
const PANEL_H = 820;
// Electron's screen.workArea ignores Cinnamon's bottom panel on X11 (it
// reports the full 1440/1080 height), so keep a safe strip at the bottom for
// the overlay toolbar/input bar as well.
const OVERLAY_EDGE_SAFE = 12;
const OVERLAY_BOTTOM_SAFE = 48;

function clampOverlayToDisplay(x: number, y: number): { x: number; y: number } {
  const center = { x: x + OVERLAY_W / 2, y: y + OVERLAY_H / 2 };
  const display = screen.getDisplayNearestPoint({ x: Math.round(center.x), y: Math.round(center.y) });
  const work = display.workArea;
  const bounds = display.bounds;
  const minX = Math.max(work.x, bounds.x) + OVERLAY_EDGE_SAFE;
  const maxX =
    Math.min(work.x + work.width, bounds.x + bounds.width) - OVERLAY_EDGE_SAFE - OVERLAY_W;
  const minY = Math.max(work.y, bounds.y) + OVERLAY_EDGE_SAFE;
  const maxY =
    Math.min(work.y + work.height, bounds.y + bounds.height) - OVERLAY_BOTTOM_SAFE - OVERLAY_H;
  return {
    x: Math.round(Math.min(Math.max(x, minX), Math.max(minX, maxX))),
    y: Math.round(Math.min(Math.max(y, minY), Math.max(minY, maxY))),
  };
}

function defaultOverlayBounds(): { x: number; y: number } {
  const area = screen.getPrimaryDisplay().workArea;
  return clampOverlayToDisplay(
    area.x + area.width - OVERLAY_W - 28,
    area.y + area.height - OVERLAY_BOTTOM_SAFE - OVERLAY_H - 8,
  );
}

function loadPosition(): { x: number; y: number } | null {
  try {
    const raw = JSON.parse(fs.readFileSync(POSITION_FILE, 'utf8')) as { x: number; y: number };
    if (typeof raw.x !== 'number' || typeof raw.y !== 'number') return null;
    // Re-clamp saved positions too (monitor layout/resolution may have changed).
    return clampOverlayToDisplay(raw.x, raw.y);
  } catch {
    return null;
  }
}

function panelWindowBounds(): { x: number; y: number; width: number; height: number } {
  const display = screen.getPrimaryDisplay();
  const work = display.workArea;
  const bounds = display.bounds;
  const availW = Math.min(work.width, bounds.width);
  const availH = Math.min(work.height, bounds.height);
  const width = Math.max(640, Math.min(PANEL_W, availW - 48));
  const height = Math.max(560, Math.min(PANEL_H, availH - 80));
  const x = Math.max(work.x, bounds.x) + Math.max(0, Math.floor((availW - width) / 2));
  // Leave room at the bottom for Cinnamon's panel (Electron reports full height).
  const y = Math.max(work.y, bounds.y) + Math.max(12, Math.floor((availH - height - 40) / 2));
  return { x, y, width, height };
}

function writePosition(x: number, y: number): void {
  try {
    fs.writeFileSync(POSITION_FILE, JSON.stringify({ x, y }), { mode: 0o600 });
  } catch (err) {
    log('could not save overlay position', String(err));
  }
}

function savePosition(): void {
  if (!overlayWin) return;
  const b = overlayWin.getBounds();
  const clamped = clampOverlayToDisplay(b.x, b.y);
  if (clamped.x !== b.x || clamped.y !== b.y) {
    overlayWin.setBounds({ ...b, ...clamped }, false);
  }
  writePosition(clamped.x, clamped.y);
}

// ---------------------------------------------------------------------------
// Windows
// ---------------------------------------------------------------------------

let panelWin: BrowserWindow | null = null;
let overlayWin: BrowserWindow | null = null;
let tray: Tray | null = null;
let overlayInteractive = false;
// Window bounds captured once at drag start; renderer sends absolute offsets
// from the pointer-down screen position, never incremental client deltas.
let overlayDragOrigin: { x: number; y: number; width: number; height: number } | null = null;
let overlayDragTarget: { x: number; y: number } | null = null;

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
  const bounds = panelWindowBounds();
  const win = new BrowserWindow({
    ...bounds,
    minWidth: Math.min(960, bounds.width),
    minHeight: Math.min(620, bounds.height),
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

  ipcMain.handle('autostart:get', async () => getAutostartInfo());
  ipcMain.handle('autostart:set', async (_e, enabled: boolean) => {
    const file = autostartFilePath();
    try {
      if (enabled) {
        fs.mkdirSync(path.dirname(file), { recursive: true });
        fs.writeFileSync(file, autostartDesktopEntry(), { encoding: 'utf-8', mode: 0o644 });
      } else {
        fs.rmSync(file, { force: true });
      }
      const info = getAutostartInfo();
      log(`autostart ${info.enabled ? 'enabled' : 'disabled'}: ${file}`);
      return { ok: true, ...info };
    } catch (err) {
      log('autostart update failed', String(err));
      return { ok: false, detail: String(err), ...getAutostartInfo() };
    }
  });

  ipcMain.on('overlay:interactive', (_e, interactive: boolean) => {
    // In screenshot automation mode the overlay must stay click-through so a
    // real user's mouse cannot poke the avatar during an unattended run.
    if (process.env.CHARMY_SHOT_DIR && process.env.CHARMY_SHOT_INTERACTIVE !== '1') return;
    if (!overlayWin) return;
    if (overlayInteractive === interactive) return;
    applyOverlayMouse(!interactive);
  });

  ipcMain.on('overlay:drag', (_e, offsetX: number, offsetY: number) => {
    if (!overlayWin) return;
    if (!overlayDragOrigin) overlayDragOrigin = overlayWin.getBounds();
    const ox = Number.isFinite(offsetX) ? offsetX : 0;
    const oy = Number.isFinite(offsetY) ? offsetY : 0;
    const x = Math.round(overlayDragOrigin.x + ox);
    const y = Math.round(overlayDragOrigin.y + oy);
    overlayDragTarget = { x, y };
    const current = overlayWin.getBounds();
    if (current.x === x && current.y === y) return;
    // Absolute target relative to the drag-start origin; calling setBounds with
    // accumulated deltas reads stale bounds while X11 processes moves and makes
    // the window oscillate/shake under the cursor.
    overlayWin.setBounds(
      { x, y, width: overlayDragOrigin.width, height: overlayDragOrigin.height },
      false,
    );
  });

  ipcMain.on('overlay:drag-end', () => {
    const origin = overlayDragOrigin;
    const target = overlayDragTarget;
    overlayDragOrigin = null;
    overlayDragTarget = null;
    if (overlayWin && origin && target) {
      // Use the tracked target instead of getBounds(): on X11 the WM may not
      // have applied the last setBounds() yet, which would save a stale spot.
      const clamped = clampOverlayToDisplay(target.x, target.y);
      const b = overlayWin.getBounds();
      if (clamped.x !== b.x || clamped.y !== b.y) {
        overlayWin.setBounds({ ...b, ...clamped }, false);
      }
      writePosition(clamped.x, clamped.y);
      return;
    }
    savePosition();
  });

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
  ipcMain.on('ptt:debug-save', (_e, b64: string) => {
    if (process.env.CHARMY_PTT_DEBUG !== '1') return;
    try {
      fs.writeFileSync(path.join(LOGS_DIR, 'ptt-debug.wav'), Buffer.from(String(b64), 'base64'));
    } catch {
      /* diagnostics only */
    }
  });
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
      if (process.env.CHARMY_SHOT_DIR && process.env.CHARMY_SHOT_INTERACTIVE !== '1') {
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
        ev._at = Date.now();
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

/** True once a line has audio to play: full WAV, streamed first chunk, or "no audio" fallback. */
function isLineAudioStart(ev: any, lineId: string): boolean {
  return (
    (ev?.type === 'audio.line' || ev?.type === 'audio.none' || ev?.type === 'audio.stream.chunk') &&
    ev.payload?.lineId === lineId
  );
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

// ---------------------------------------------------------------------------
// Interactive / autonomy scenarios (real cursor via xdotool, real Core loop)
// ---------------------------------------------------------------------------

function xdo(args: string[]): Promise<string | null> {
  return new Promise((resolve) => {
    execFile('xdotool', args, { timeout: 2500 }, (err, stdout) => resolve(err ? null : String(stdout)));
  });
}

async function ensureKanaGreeted(client: AutoCoreClient): Promise<any | null> {
  const companions: any[] = client.snapshot?.companions || [];
  const kana = companions.find((c) => c.id === 'kana') || companions[0];
  if (!kana) return null;
  if (client.snapshot?.activeCompanionId !== kana.id) {
    const idx = client.events.length;
    client.send('companion.activate', { companionId: kana.id });
    await client.waitFor('activate kana', (ev) => ev.type === 'snapshot' && ev.payload?.activeCompanionId === kana.id, 15_000, idx);
  }
  // The greeting is sent by the Core after the overlay reports stage.ready — but only
  // once per Core process and companion. Wait briefly for its first line; if it starts,
  // wait for the end (first TTS synthesis can be slow); if not, carry on after the stage loads.
  const greetLine = await client.waitFor(
    'kana greeting line',
    (ev) =>
      ev.type === 'utterance.line' &&
      ev.payload?.companionId === kana.id &&
      String(ev.payload?.turnId || '').startsWith('greet'),
    7_000,
    0,
  );
  if (greetLine) {
    await client.waitFor(
      'kana greeting end',
      (ev) => ev.type === 'utterance.end' && ev.payload?.turnId === greetLine.payload.turnId,
      120_000,
      0,
    );
    // Wait until the greeting audio has finished playing in the overlay: the next turn's
    // aizuchi is intentionally skipped while the companion is still speaking.
    const greetAudio = client.events.find(
      (ev: any) => ev.type === 'audio.line' && ev.payload?.lineId === greetLine.payload.lineId,
    );
    let waitMs = 2600;
    if (greetAudio && typeof greetAudio._at === 'number') {
      const durMs = approxWavDurationMs(greetAudio) ?? 2600;
      waitMs = Math.max(2600, durMs + 700 - (Date.now() - greetAudio._at));
    }
    log(`[auto] greeting playback wait: ${Math.round(waitMs)} ms`);
    await sleep(waitMs);
  } else {
    await sleep(2500);
  }
  return kana;
}

async function waitForReactionAndCapture(client: AutoCoreClient, dir: string, fromIdx: number, fileName: string): Promise<string | null> {
  const line = await client.waitFor(
    'reaction line',
    (ev) => ev.type === 'utterance.line' && String(ev.payload?.turnId || '').startsWith('react'),
    30_000,
    fromIdx,
  );
  if (!line) return null;
  const turnId = String(line.payload.turnId);
  const audio = await client.waitFor(
    'reaction audio',
    (ev) => isLineAudioStart(ev, line.payload.lineId),
    90_000,
    fromIdx,
  );
  await sleep(bubbleWaitMs(audio));
  await captureWindow(overlayWin, dir, fileName);
  await client.waitFor('reaction end', (ev) => ev.type === 'utterance.end' && ev.payload?.turnId === turnId, 90_000, fromIdx);
  await sleep(2500);
  return turnId;
}

async function runInteractionScenario(client: AutoCoreClient, dir: string): Promise<void> {
  log('[auto] scenario: interact');
  const kana = await ensureKanaGreeted(client);
  if (!kana || !overlayWin) return;

  // 1. Poke on the cheek (real X11 cursor click through the click-through overlay).
  let idx = client.events.length;
  let b = overlayWin.getBounds();
  await xdo(['mousemove', String(b.x + 280), String(b.y + 200)]);
  await sleep(450); // 50 ms cursor polling + hit-test turns the overlay interactive
  await xdo(['click', '1']);
  log('[auto] poke result turn:', await waitForReactionAndCapture(client, dir, idx, 'M1-10-overlay-kana-poke.png'));

  // 2. Drag the body up-left: the window should follow the cursor.
  idx = client.events.length;
  b = overlayWin.getBounds();
  const before = { x: b.x, y: b.y };
  const sx = b.x + 280;
  const sy = b.y + 430;
  await xdo(['mousemove', String(sx), String(sy)]);
  await sleep(450);
  await xdo(['mousedown', '1']);
  for (let i = 1; i <= 6; i++) {
    await xdo(['mousemove', String(sx - i * 10), String(sy - i * 3)]);
    await sleep(55);
  }
  await xdo(['mouseup', '1']);
  await sleep(350);
  b = overlayWin.getBounds();
  log('[auto] drag moved overlay by', b.x - before.x, b.y - before.y);
  log('[auto] drag result turn:', await waitForReactionAndCapture(client, dir, idx, 'M1-11-overlay-kana-drag.png'));

  // 3. Pat = three quick clicks on the head. The first click starts a poke reaction;
  //    the third click sends `pat`, which the Core lets pre-empt that reaction.
  idx = client.events.length;
  for (let i = 0; i < 3; i++) {
    b = overlayWin.getBounds();
    await xdo(['mousemove', String(b.x + 280), String(b.y + 125)]);
    await sleep(i === 0 ? 450 : 130);
    await xdo(['click', '1']);
    await sleep(130);
  }
  const firstLine = await client.waitFor(
    'pat burst first line',
    (ev) => ev.type === 'utterance.line' && String(ev.payload?.turnId || '').startsWith('react'),
    20_000,
    idx,
  );
  let targetLine = firstLine;
  if (firstLine) {
    const firstTurn = firstLine.payload.turnId;
    const secondLine = await client.waitFor(
      'pat line replacing poke',
      (ev) => ev.type === 'utterance.line' && String(ev.payload?.turnId || '').startsWith('react') && ev.payload?.turnId !== firstTurn,
      2_500,
      idx,
    );
    if (secondLine) targetLine = secondLine;
    log('[auto] pat burst turns:', firstTurn, '->', targetLine?.payload?.turnId);
  }
  if (targetLine) {
    const turnId = targetLine.payload.turnId;
    const audio = await client.waitFor(
      'pat audio',
      (ev) => isLineAudioStart(ev, targetLine.payload.lineId),
      90_000,
      idx,
    );
    await sleep(bubbleWaitMs(audio));
    await captureWindow(overlayWin, dir, 'M1-12-overlay-kana-pat.png');
    await client.waitFor('pat end', (ev) => ev.type === 'utterance.end' && ev.payload?.turnId === turnId, 90_000, idx);
    await sleep(2500);
  } else {
    log('[auto] pat burst produced no reaction line');
  }

  // Park the cursor away from the avatar before the final panel shot.
  b = overlayWin.getBounds();
  await xdo(['mousemove', String(b.x + 24), String(b.y + 24)]);
  await sleep(500);
  await captureWindow(panelWin, dir, 'M1-13-panel-after-interactions.png');
  fs.writeFileSync(path.join(dir, 'events.json'), JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2));
}

async function captureAutonomyBubble(client: AutoCoreClient, dir: string, fromIdx: number, fileName: string): Promise<boolean> {
  const line = await client.waitFor(
    'autonomy line',
    (ev) => ev.type === 'utterance.line' && String(ev.payload?.turnId || '').startsWith('auto'),
    20_000,
    fromIdx,
  );
  if (!line) return false;
  const audio = await client.waitFor(
    'autonomy audio',
    (ev) => isLineAudioStart(ev, line.payload.lineId),
    120_000,
    fromIdx,
  );
  await sleep(bubbleWaitMs(audio));
  await captureWindow(overlayWin, dir, fileName);
  await client.waitFor('autonomy end', (ev) => ev.type === 'utterance.end' && ev.payload?.turnId === line.payload.turnId, 120_000, fromIdx);
  await sleep(2600);
  return true;
}

async function runPttScenario(client: AutoCoreClient, dir: string): Promise<void> {
  log('[auto] scenario: ptt');
  const kana = await ensureKanaGreeted(client);
  if (!kana || !overlayWin) return;

  let idx = client.events.length;
  let b = overlayWin.getBounds();
  // 1) Global hold-to-talk hotkey (F9). xdotool sends an XTEST key event; libuiohook
  //    usually sees XRecord events, so this exercises the real global PTT path.
  await xdo(['mousemove', String(b.x + 280), String(b.y + 430)]);
  await sleep(400);
  await xdo(['keydown', 'F9']);
  await sleep(3600);
  await xdo(['keyup', 'F9']);
  let transcript = await client.waitFor('transcript (hotkey F9)', (ev) => ev.type === 'transcript', 10_000, idx);
  log('[auto] ptt hotkey F9 transcript:', transcript ? transcript.payload.text : 'none');

  if (!transcript) {
    // 2) Fallback: hold the on-screen PTT button in the hover toolbar (🎤, window 280x719).
    idx = client.events.length;
    b = overlayWin.getBounds();
    await xdo(['mousemove', String(b.x + 280), String(b.y + 430)]);
    await sleep(450);
    await xdo(['mousemove', String(b.x + 280), String(b.y + 719)]);
    await sleep(350);
    await xdo(['mousedown', '1']);
    await sleep(3600);
    await xdo(['mouseup', '1']);
    transcript = await client.waitFor('transcript (toolbar button)', (ev) => ev.type === 'transcript', 12_000, idx);
    log('[auto] ptt toolbar-button transcript:', transcript ? transcript.payload.text : 'none');
  }

  if (transcript) {
    log('[auto] ptt transcript lang:', transcript.payload.lang, 'text:', transcript.payload.text);
    const line = await client.waitFor(
      'ptt reply line',
      (ev) => ev.type === 'utterance.line' && ev.payload?.companionId === kana.id && !String(ev.payload?.turnId || '').startsWith('greet'),
      90_000,
      idx,
    );
    if (line) {
      const audio = await client.waitFor(
        'ptt reply audio',
        (ev) => isLineAudioStart(ev, line.payload.lineId),
        90_000,
        idx,
      );
      await sleep(bubbleWaitMs(audio));
      await captureWindow(overlayWin, dir, 'M1-14-overlay-kana-ptt.png');
      await client.waitFor('ptt reply end', (ev) => ev.type === 'utterance.end' && ev.payload?.turnId === line.payload.turnId, 90_000, idx);
      await sleep(2500);
    }
  }

  b = overlayWin.getBounds();
  await xdo(['mousemove', String(b.x + 20), String(b.y + 20)]);
  await sleep(400);
  fs.writeFileSync(
    path.join(dir, 'ptt_events.json'),
    JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2),
  );
}

async function runAutonomyScenario(client: AutoCoreClient, dir: string): Promise<void> {
  log('[auto] scenario: autonomy');
  const kana = await ensureKanaGreeted(client);
  if (!kana) return;

  // For this session allow all triggers and configure one "watched" app.
  client.send('settings.update', {
    scope: 'companion',
    companionId: kana.id,
    patch: {
      autonomy: {
        level: 'active',
        triggers: ['startup', 'return', 'idle', 'late_night', 'active_app', 'open_loop'],
        apps: ['obsidian'],
      },
    },
  });
  await sleep(700);

  const decisions: string[] = [];
  let captured = false;
  // The overlay periodically reports the *real* desktop context (active app / idle), which
  // would overwrite synthetic values before the next autonomy tick. Re-send the synthetic
  // context while waiting so the trigger is armed when the tick fires.
  const keepContext = (payload: Record<string, unknown>): (() => void) => {
    client.send('context.update', payload);
    const timer = setInterval(() => client.send('context.update', payload), 250);
    return () => clearInterval(timer);
  };
  const logDecision = (ev: any) => {
    decisions.push(`${ev.payload?.trigger}:${ev.payload?.speak}:${ev.payload?.reason}`);
    log('[auto] autonomy decision', ev.payload?.trigger, String(ev.payload?.speak), String(ev.payload?.reason || ''));
  };

  // Trigger 1: return after a long idle (idle > 1800 s, then back to 0).
  let idx = client.events.length;
  client.send('context.update', { idleSeconds: 2000, activeApp: 'unknown', activeTitle: 'test', music: null });
  await sleep(500);
  client.send('context.update', { idleSeconds: 0, activeApp: 'unknown', activeTitle: 'test', music: null });
  const decReturn = await client.waitFor('decision return', (ev) => ev.type === 'autonomy.decision' && ev.payload?.trigger === 'return', 45_000, idx);
  if (decReturn) {
    logDecision(decReturn);
    if (decReturn.payload?.speak) captured = (await captureAutonomyBubble(client, dir, idx, 'M1-10-overlay-kana-autonomy.png')) || captured;
  }

  // Trigger 2: opening the watched app (activeApp changes to "obsidian").
  idx = client.events.length;
  const stopAppContext = keepContext({ idleSeconds: 0, activeApp: 'obsidian', activeTitle: 'Notatki', music: null });
  const decApp = await client.waitFor('decision active_app', (ev) => ev.type === 'autonomy.decision' && ev.payload?.trigger === 'active_app', 45_000, idx);
  stopAppContext();
  if (decApp) {
    logDecision(decApp);
    if (decApp.payload?.speak) captured = (await captureAutonomyBubble(client, dir, idx, 'M1-10-overlay-kana-autonomy.png')) || captured;
  }

  // Trigger 3: the user goes idle (probability-based, evaluated once per cooldown window).
  if (!captured) {
    idx = client.events.length;
    const stopIdleContext = keepContext({ idleSeconds: 1000, activeApp: 'unknown', activeTitle: 'test', music: null });
    const decIdle = await client.waitFor('decision idle', (ev) => ev.type === 'autonomy.decision' && ev.payload?.trigger === 'idle', 30_000, idx);
    stopIdleContext();
    if (decIdle) {
      logDecision(decIdle);
      if (decIdle.payload?.speak) captured = (await captureAutonomyBubble(client, dir, idx, 'M1-10-overlay-kana-autonomy.png')) || captured;
    }
  }

  await captureWindow(panelWin, dir, 'M1-11-panel-autonomy.png');

  // Restore the pack's defaults for later sessions.
  client.send('settings.update', {
    scope: 'companion',
    companionId: kana.id,
    patch: { autonomy: { level: 'gentle', triggers: ['startup', 'return', 'idle', 'late_night', 'active_app'], apps: [] } },
  });
  await sleep(400);

  fs.writeFileSync(
    path.join(dir, 'autonomy_summary.json'),
    JSON.stringify({ captured, decisions, events: client.events.map((ev) => ({ type: ev.type, payload: ev.payload })) }, null, 2),
  );
  log('[auto] autonomy scenario done; decisions:', decisions.join(' | '));
}

async function runStreamScenario(client: AutoCoreClient, dir: string): Promise<void> {
  log('[auto] scenario: stream');
  const findKana = () => (client.snapshot?.companions || []).find((c: any) => c.id === 'kana');
  const kanaSnap = findKana();
  if (!kanaSnap) {
    log('[auto] stream: no kana companion');
    return;
  }
  // Deterministic LLM + VoxCPM2 streaming so the run proves the streamed playback path
  // (and the 2nd turn proves the disk-cache path) without depending on a remote model.
  client.send('settings.update', {
    scope: 'companion',
    companionId: 'kana',
    patch: {
      llm: { provider: 'mock', model: 'mock-1' },
      voice: { ...kanaSnap.voice, engine: 'voxcpm2' },
    },
  });
  const applied = await client.waitFor(
    'kana streaming settings',
    (ev) => {
      if (ev.type !== 'snapshot') return false;
      const k = (ev.payload?.companions || []).find((c: any) => c.id === 'kana');
      return k?.voice?.engine === 'voxcpm2' && k?.llm?.provider === 'mock';
    },
    15_000,
    client.events.length,
  );
  if (!applied) {
    log('[auto] stream: kana settings not applied');
    return;
  }
  await sleep(600);
  // Greeting goes through the same streaming TTS path (cold VoxCPM2 load happens here once).
  const kana = await ensureKanaGreeted(client);
  if (!kana || !overlayWin) return;

  const results: any[] = [];
  for (let round = 0; round < 2; round++) {
    const idx = client.events.length;
    const sentAt = Date.now();
    client.send('user.text', { text: 'Streaming test: say something short.' });
    const firstLine = await client.waitFor(
      'stream first line',
      (ev) =>
        ev.type === 'utterance.line' &&
        ev.payload?.companionId === 'kana' &&
        !String(ev.payload?.turnId || '').startsWith('greet') &&
        !String(ev.payload?.turnId || '').startsWith('react'),
      60_000,
      idx,
    );
    if (!firstLine) {
      log('[auto] stream: no utterance.line');
      break;
    }
    const lineAt = firstLine._at ?? Date.now();
    const turnId = String(firstLine.payload.turnId);
    const lineId = String(firstLine.payload.lineId);
    const firstChunk = await client.waitFor(
      'stream first chunk',
      (ev) => ev.type === 'audio.stream.chunk' && ev.payload?.lineId === lineId,
      120_000,
      idx,
    );
    const chunkAt = firstChunk?._at ?? Date.now();
    // Capture mid-line, while the first line is still streaming / playing from its first chunk.
    await sleep(800);
    const capturedAt = Date.now();
    await captureWindow(overlayWin, dir, round === 0 ? 'stream-1-overlay.png' : 'stream-2-overlay-cache.png');
    const streamEnd = await client.waitFor(
      'stream line end',
      (ev) => ev.type === 'audio.stream.end' && ev.payload?.lineId === lineId,
      120_000,
      idx,
    );
    const streamEndAt = streamEnd?._at ?? Date.now();
    await client.waitFor('stream turn end', (ev) => ev.type === 'utterance.end' && ev.payload?.turnId === turnId, 120_000, idx);
    await sleep(300);
    await captureWindow(panelWin, dir, round === 0 ? 'stream-1-panel.png' : 'stream-2-panel-cache.png');
    const evs = client.events.slice(idx);
    results.push({
      round,
      turnId,
      lineAtMs: lineAt - sentAt,
      firstChunkAtMs: firstChunk ? chunkAt - sentAt : null,
      ttsFirstChunkAfterLineMs: firstChunk ? chunkAt - lineAt : null,
      streamEndAtMs: streamEnd ? streamEndAt - sentAt : null,
      capturedMsAfterFirstChunk: capturedAt - (chunkAt || sentAt),
      chunks: evs.filter((e: any) => e.type === 'audio.stream.chunk').length,
      starts: evs.filter((e: any) => e.type === 'audio.stream.start').length,
      ends: evs
        .filter((e: any) => e.type === 'audio.stream.end')
        .map((e: any) => ({ cached: e.payload?.cached, chunks: e.payload?.chunks, audioSeconds: e.payload?.audioSeconds })),
      legacyAudioLines: evs.filter((e: any) => e.type === 'audio.line').length,
      capturedWhileStreaming: streamEnd ? capturedAt < streamEndAt : null,
    });
    log(`[auto] stream round ${round}:`, JSON.stringify(results[results.length - 1]));
    await sleep(2400);
  }
  fs.writeFileSync(path.join(dir, 'stream_summary.json'), JSON.stringify(results, null, 2));
  fs.writeFileSync(
    path.join(dir, 'events.json'),
    JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2),
  );
}

async function runDiagnosticsScenario(client: AutoCoreClient, dir: string): Promise<void> {
  log('[auto] scenario: diagnostics');
  // Deterministic mock brain so the memory counts are non-zero without a network key.
  client.send('settings.update', {
    scope: 'companion',
    companionId: 'kana',
    patch: { llm: { provider: 'mock', model: 'mock-1' } },
  });
  await sleep(700);
  const kana = await ensureKanaGreeted(client);
  if (!kana || !panelWin) return;

  let idx = client.events.length;
  client.send('user.text', { text: 'A tak w ogóle, mam na imię Łukasz i lubię herbatę.' });
  const line = await client.waitFor(
    'diagnostics seed line',
    (ev) =>
      ev.type === 'utterance.line' &&
      ev.payload?.companionId === kana.id &&
      !String(ev.payload?.turnId || '').startsWith('greet') &&
      !String(ev.payload?.turnId || '').startsWith('react'),
    60_000,
    idx,
  );
  if (line) {
    await client.waitFor('diagnostics seed end', (ev) => ev.type === 'utterance.end' && ev.payload?.turnId === line.payload.turnId, 60_000, idx);
    await sleep(1800); // background memory extraction
  }

  panelWin.webContents.send('charmy:automation', { action: 'ui.global', tab: 'diagnostics' });
  await sleep(1500);
  await captureWindow(panelWin, dir, 'diag-1-initial.png');

  const modalText = async (): Promise<string> =>
    String(
      await panelWin!.webContents.executeJavaScript(
        `(() => { const m = document.querySelector('.modal-body'); return m ? m.innerText : ''; })()`,
        true,
      ),
    );
  const clickButton = async (label: string, exact = false): Promise<boolean> => {
    const clicked = await panelWin!.webContents.executeJavaScript(
      `(() => {
        const norm = (s) => (s || '').replace(/\\s+/g, ' ').trim();
        const b = Array.from(document.querySelectorAll('button')).find((x) =>
          ${exact ? `norm(x.textContent) === ${JSON.stringify(label)}` : `norm(x.textContent).includes(${JSON.stringify(label)})`} && !x.disabled);
        if (b) { b.click(); return true; }
        return false;
      })()`,
      true,
    );
    log(`[auto] diagnostics click ${label}: ${clicked}`);
    return Boolean(clicked);
  };

  await clickButton('Backup pamięci');
  await sleep(1200);
  await clickButton('Eksportuj logi');
  await sleep(1600);
  await captureWindow(panelWin, dir, 'diag-2-after-backup-export.png');
  const textAfterExport = await modalText();

  const clickedImport = await clickButton('Importuj', true);
  await sleep(350);
  const clickedConfirm = clickedImport ? await clickButton('Potwierdź import', false) : false;
  await sleep(1600);
  // Scroll the modal to the backup list for the final capture.
  await panelWin.webContents.executeJavaScript(
    `(() => { const m = document.querySelector('.modal-body'); if (m) m.scrollTop = m.scrollHeight; })()`,
    true,
  );
  await sleep(400);
  await captureWindow(panelWin, dir, 'diag-3-after-import-scrolled.png');

  const text = await modalText();
  const lower = text.toLowerCase();
  const redactionMatch = textAfterExport.match(/redakcje: (\d+)/);
  const exported = fs.existsSync(path.join(DATA_DIR, 'exports')) ? fs.readdirSync(path.join(DATA_DIR, 'exports')).filter((f) => f.endsWith('.zip')) : [];
  const backups = fs.existsSync(path.join(DATA_DIR, 'backups')) ? fs.readdirSync(path.join(DATA_DIR, 'backups')).filter((f) => f.endsWith('.json')) : [];
  const summary = {
    clickedImport,
    clickedConfirm,
    hasSystem: lower.includes('system') && text.includes('GPU'),
    hasStorage: lower.includes('dysk (data/)'),
    hasCompanions: text.includes('Arima Kana') && text.includes('Fakty (aktywne)'),
    hasExportedLogs: textAfterExport.includes('Zapisano data/exports/logs-'),
    exportRedactions: redactionMatch ? Number(redactionMatch[1]) : null,
    hasBackupFile: text.includes('memory-') && text.includes('fakty 2'),
    hasImportResult: text.includes('Zaimportowano pamięć'),
    exportedZips: exported,
    backupFiles: backups,
    modalText: text,
  };
  log('[auto] diagnostics summary:', JSON.stringify({ ...summary, modalText: undefined }));
  fs.writeFileSync(path.join(dir, 'diagnostics_summary.json'), JSON.stringify(summary, null, 2));
  fs.writeFileSync(
    path.join(dir, 'events.json'),
    JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2),
  );
  panelWin.webContents.send('charmy:automation', { action: 'ui.close' });
  await sleep(300);
}

async function setFileInputFiles(win: BrowserWindow, selector: string, files: string[]): Promise<boolean> {
  let attached = false;
  try {
    win.webContents.debugger.attach('1.3');
    attached = true;
  } catch {
    /* already attached */
  }
  try {
    await win.webContents.debugger.sendCommand('DOM.enable');
    const doc: any = await win.webContents.debugger.sendCommand('DOM.getDocument', { depth: -1 });
    const node: any = await win.webContents.debugger.sendCommand('DOM.querySelector', { nodeId: doc.root.nodeId, selector });
    if (!node?.nodeId) return false;
    await win.webContents.debugger.sendCommand('DOM.setFileInputFiles', { nodeId: node.nodeId, files });
    return true;
  } catch (err) {
    log('[auto] setFileInputFiles failed', String(err));
    return false;
  } finally {
    if (attached) {
      try {
        win.webContents.debugger.detach();
      } catch {
        /* ignore */
      }
    }
  }
}

async function runPacksScenario(client: AutoCoreClient, dir: string): Promise<void> {
  log('[auto] scenario: packs');
  if (!panelWin) return;
  panelWin.webContents.send('charmy:automation', { action: 'ui.global', tab: 'packs' });
  await sleep(1300);
  await captureWindow(panelWin, dir, 'packs-1-list.png');

  const modalText = async (): Promise<string> =>
    String(
      await panelWin!.webContents.executeJavaScript(
        `(() => { const m = document.querySelector('.modal-body'); return m ? m.innerText : ''; })()`,
        true,
      ),
    );
  const clickButton = async (label: string, exact = false, withinSelector = ''): Promise<boolean> => {
    const clicked = await panelWin!.webContents.executeJavaScript(
      `(() => {
        const norm = (s) => (s || '').replace(/\\s+/g, ' ').trim();
        const root = ${withinSelector ? `document.querySelector(${JSON.stringify(withinSelector)}) || document` : 'document'};
        const b = Array.from(root.querySelectorAll('button')).find((x) =>
          ${exact ? `norm(x.textContent) === ${JSON.stringify(label)}` : `norm(x.textContent).includes(${JSON.stringify(label)})`} && !x.disabled);
        if (b) { b.click(); return true; }
        return false;
      })()`,
      true,
    );
    log(`[auto] packs click ${label}: ${clicked}`);
    return Boolean(clicked);
  };

  const text0 = await modalText();
  // 1) Eksport paczki kana (w teście ma prywatny głos -> refy zostaną usunięte)
  const exported = await clickButton('Eksportuj (ZIP)', false, '.pack-card');
  await sleep(1300);
  await captureWindow(panelWin, dir, 'packs-2-after-export.png');
  const textAfterExport = await modalText();
  const exportDir = path.join(DATA_DIR, 'exports', 'packs');
  const zips = fs.existsSync(exportDir) ? fs.readdirSync(exportDir).filter((f) => f.endsWith('.zip')).sort() : [];
  const zipName = zips[zips.length - 1] || '';
  const zipPath = zipName ? path.join(exportDir, zipName) : '';
  let zipFiles: string[] = [];
  let zipYaml = '';
  if (zipPath && fs.existsSync(zipPath)) {
    try {
      const out = execFileSync(
        'python3',
        [
          '-c',
          'import sys,zipfile,json; z=zipfile.ZipFile(sys.argv[1]); print(json.dumps({"files": z.namelist(), "yaml": z.read("pack.yaml").decode("utf-8")}))',
          zipPath,
        ],
        { encoding: 'utf-8' },
      );
      const parsed = JSON.parse(out);
      zipFiles = Array.isArray(parsed.files) ? parsed.files : [];
      zipYaml = String(parsed.yaml || '');
    } catch (err) {
      log('[auto] zip inspect failed', String(err));
    }
  }
  const refValue = (yamlText: string, key: string): string | null => {
    const m = yamlText.match(new RegExp(`^\\s*${key}:\\s*(.*)$`, 'm'));
    if (!m) return null;
    const rawVal = m[1].trim().replace(/^["']|["']$/g, '');
    return rawVal === '' || rawVal === 'null' || rawVal === '~' ? null : rawVal;
  };

  // 2) Import tego samego ZIP-a przez prawdziwy <input type=file> (CDP DOM.setFileInputFiles)
  const fileSet = zipPath ? await setFileInputFiles(panelWin, 'input[type=file]', [zipPath]) : false;
  await sleep(900);
  let text1 = await modalText();
  if (!text1.includes('Zainstaluj paczkę')) {
    // some Electron versions do not synthesize "change" for DOM.setFileInputFiles
    await panelWin.webContents.executeJavaScript(
      `(() => { const i = document.querySelector('input[type=file]'); if (i) i.dispatchEvent(new Event('change', { bubbles: true })); })()`,
      true,
    );
    await sleep(1100);
    text1 = await modalText();
  }
  await panelWin.webContents.executeJavaScript(
    `(() => { const p = document.querySelector('.pack-preview'); if (p) p.scrollIntoView({ block: 'center' }); })()`,
    true,
  );
  await sleep(500);
  await captureWindow(panelWin, dir, 'packs-3-preview.png');
  const previewShown = text1.includes('Zainstaluj paczkę') && text1.includes('Podgląd gotowy');

  // 3) Zaznacz "Nadpisz" i zainstaluj
  const checkboxClicked = await panelWin.webContents.executeJavaScript(
    `(() => { const c = document.querySelector('.pack-overwrite input[type=checkbox]'); if (c) { c.click(); return true; } return false; })()`,
    true,
  );
  await sleep(250);
  const installed = await clickButton('Zainstaluj paczkę');
  await sleep(1500);
  await panelWin.webContents.executeJavaScript(
    `(() => { const m = document.querySelector('.modal-body'); if (m) m.scrollTop = 0; })()`,
    true,
  );
  await sleep(400);
  await captureWindow(panelWin, dir, 'packs-4-after-import.png');
  const text2 = await modalText();

  let packYamlAfter = '';
  try {
    packYamlAfter = fs.readFileSync(path.join(PACKS_DIR, 'kana', 'pack.yaml'), 'utf-8');
  } catch (err) {
    log('[auto] read installed pack.yaml failed', String(err));
  }
  const afterRefAudio = refValue(packYamlAfter, 'ref_audio');
  const afterRefText = refValue(packYamlAfter, 'ref_text');
  const summary = {
    initialCards: (text0.match(/Eksportuj \(ZIP\)/g) || []).length,
    initialHasPrivateVoiceWarning: text0.includes('prywatny głos') && text0.includes('Prywatny głos (klon z klipu)'),
    exported,
    zipName,
    exportStatusShown: textAfterExport.includes('Zapisano data/exports/packs/') && textAfterExport.includes('usunięto prywatne refy głosu'),
    zipFiles,
    zipVoiceRefAudio: refValue(zipYaml, 'ref_audio'),
    zipVoiceRefText: refValue(zipYaml, 'ref_text'),
    fileSet,
    previewShown,
    previewHasOverwrite: text1.includes('Nadpisz istniejącą paczkę'),
    previewHasStrippedWarning: text1.includes('Eksport usunął prywatne refy głosu'),
    previewHasExistingWarning: text1.includes('już istnieje'),
    checkboxClicked,
    installed,
    importStatusShown: text2.includes('Zainstalowano paczkę kana') && text2.includes('nadpisano pliki paczki'),
    afterImportCards: (text2.match(/Eksportuj \(ZIP\)/g) || []).length,
    installedYamlRefAudio: afterRefAudio,
    installedYamlRefText: afterRefText,
    installedYamlHasPrivateRefs: Boolean(afterRefAudio || afterRefText),
    modalText: text2,
  };
  log('[auto] packs summary:', JSON.stringify({ ...summary, modalText: undefined }));
  fs.writeFileSync(path.join(dir, 'packs_summary.json'), JSON.stringify(summary, null, 2));
  fs.writeFileSync(
    path.join(dir, 'events.json'),
    JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2),
  );
  panelWin.webContents.send('charmy:automation', { action: 'ui.close' });
  await sleep(300);
}

async function runPersonaScenario(client: AutoCoreClient, dir: string): Promise<void> {
  log('[auto] scenario: persona');
  if (!panelWin) return;
  // Deterministic mock brain so "Testuj prompt (LLM)" needs no API key.
  client.send('settings.update', {
    scope: 'companion',
    companionId: 'kana',
    patch: { llm: { provider: 'mock', model: 'mock-1' } },
  });
  await sleep(700);

  panelWin.webContents.send('charmy:automation', { action: 'ui.companion', companionId: 'kana', tab: 'persona' });

  const modalText = async (): Promise<string> =>
    String(
      await panelWin!.webContents.executeJavaScript(
        `(() => { const m = document.querySelector('.modal-body'); return m ? m.innerText : ''; })()`,
        true,
      ),
    );
  const waitForText = async (needle: string, timeoutMs = 6000): Promise<string> => {
    const deadline = Date.now() + timeoutMs;
    let text = await modalText();
    while (!text.includes(needle) && Date.now() < deadline) {
      await sleep(150);
      text = await modalText();
    }
    return text;
  };
  const text0 = await waitForText('Przywróć z paczki');
  await sleep(400);
  await captureWindow(panelWin, dir, 'persona-1-editor.png');
  const clickButton = async (label: string, exact = false): Promise<boolean> => {
    const clicked = await panelWin!.webContents.executeJavaScript(
      `(() => {
        const norm = (s) => (s || '').replace(/\\s+/g, ' ').trim();
        const b = Array.from(document.querySelectorAll('button')).find((x) =>
          ${exact ? `norm(x.textContent) === ${JSON.stringify(label)}` : `norm(x.textContent).includes(${JSON.stringify(label)})`} && !x.disabled);
        if (b) { b.click(); return true; }
        return false;
      })()`,
      true,
    );
    log(`[auto] persona click ${label}: ${clicked}`);
    return Boolean(clicked);
  };
  const setNativeValue = async (selector: string, value: string): Promise<boolean> => {
    const ok = await panelWin!.webContents.executeJavaScript(
      `(() => {
        const el = document.querySelector(${JSON.stringify(selector)});
        if (!el) return false;
        const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
        const setter = Object.getOwnPropertyDescriptor(proto, 'value').set;
        setter.call(el, ${JSON.stringify(value)});
        el.dispatchEvent(new Event('input', { bubbles: true }));
        return true;
      })()`,
      true,
    );
    log(`[auto] persona set ${selector}: ${ok}`);
    return Boolean(ok);
  };

  const loaded = text0.includes('Przywróć z paczki') && /przykłady few-shot/i.test(text0);
  const examplesMatch0 = text0.match(/przykłady few-shot \((\d+) \/ (\d+)\)/i);
  const examplesBefore = examplesMatch0 ? Number(examplesMatch0[1]) : null;

  // edit: append a marker to persona, tagline and the first example's user field
  const personaValue = String(
    await panelWin.webContents.executeJavaScript(`(() => { const el = document.querySelector('[data-persona="personaText"]'); return el ? el.value : ''; })()`, true),
  );
  const personaMarker = 'SEKCJA Z EDYTORA M3-02: w wolnych chwilach lubisz zieloną herbatę i czytać scenariusze na głos.';
  await setNativeValue('[data-persona="personaText"]', `${personaValue}\n\n${personaMarker}`);
  const taglineValue = String(
    await panelWin.webContents.executeJavaScript(`(() => { const el = document.querySelector('[data-persona="tagline"]'); return el ? el.value : ''; })()`, true),
  );
  await setNativeValue('[data-persona="tagline"]', `${taglineValue} (edytor)`);
  const firstUser = String(
    await panelWin.webContents.executeJavaScript(`(() => { const el = document.querySelector('[data-persona="example"] [data-persona="user"]'); return el ? el.value : ''; })()`, true),
  );
  await setNativeValue('[data-persona="example"] [data-persona="user"]', `${firstUser} (edytor)`);
  await sleep(400);
  await captureWindow(panelWin, dir, 'persona-2-edited.png');

  // preview prompt
  await clickButton('Podgląd promptu');
  const textPreview = await waitForText('Podgląd promptu (system)');
  await sleep(250);
  const promptText = String(
    await panelWin.webContents.executeJavaScript(`(() => { const el = document.querySelector('[data-persona="prompt"]'); return el ? el.innerText : ''; })()`, true),
  );
  await panelWin.webContents.executeJavaScript(
    `(() => { const p = document.querySelector('.persona-preview'); if (p) p.scrollIntoView({ block: 'center' }); })()`,
    true,
  );
  await sleep(500);
  await captureWindow(panelWin, dir, 'persona-3-preview.png');

  // live test prompt (mock brain)
  await clickButton('Testuj prompt');
  const textTest = await waitForText('Test promptu');
  await sleep(300);
  await panelWin.webContents.executeJavaScript(
    `(() => { const p = document.querySelector('.persona-test-card'); if (p) p.scrollIntoView({ block: 'center' }); })()`,
    true,
  );
  await sleep(500);
  await captureWindow(panelWin, dir, 'persona-4-test.png');

  // save
  await clickButton('Zapisz personę');
  const textSaved = await waitForText('Zapisano personę');
  await sleep(600);
  await panelWin.webContents.executeJavaScript(
    `(() => { const m = document.querySelector('.modal-body'); if (m) m.scrollTop = 0; })()`,
    true,
  );
  await sleep(400);
  await captureWindow(panelWin, dir, 'persona-5-saved.png');

  // reload from disk ("Przywróć z paczki") and check the marker is persisted
  await clickButton('Przywróć z paczki');
  await sleep(1100);
  const reloadedPersona = String(
    await panelWin.webContents.executeJavaScript(`(() => { const el = document.querySelector('[data-persona="personaText"]'); return el ? el.value : ''; })()`, true),
  );
  const reloadedUser = String(
    await panelWin.webContents.executeJavaScript(`(() => { const el = document.querySelector('[data-persona="example"] [data-persona="user"]'); return el ? el.value : ''; })()`, true),
  );

  let personaFile = '';
  let examplesText = '';
  let packYaml = '';
  let backupDirs: string[] = [];
  try {
    personaFile = fs.readFileSync(path.join(PACKS_DIR, 'kana', 'persona.md'), 'utf-8');
    examplesText = fs.readFileSync(path.join(PACKS_DIR, 'kana', 'examples.jsonl'), 'utf-8');
    packYaml = fs.readFileSync(path.join(PACKS_DIR, 'kana', 'pack.yaml'), 'utf-8');
    const backupsRoot = path.join(DATA_DIR, 'backups', 'packs');
    backupDirs = fs.existsSync(backupsRoot) ? fs.readdirSync(backupsRoot).filter((f) => f.startsWith('kana-')) : [];
  } catch (err) {
    log('[auto] persona read-back failed', String(err));
  }
  const firstExample = examplesText.split('\n').find((l) => l.trim()) || '';
  const summary = {
    loaded,
    examplesBefore,
    addExampleDisabledAtLimit: await panelWin.webContents.executeJavaScript(
      `(() => { const b = document.querySelector('[data-persona="add-example"]'); return b ? b.disabled : null; })()`,
      true,
    ),
    previewShown: textPreview.includes('Podgląd promptu (system)'),
    previewHasMarker: promptText.includes('SEKCJA Z EDYTORA M3-02'),
    previewHasEditedExample: promptText.includes('(edytor)'),
    previewStatsShown: /~\d+ tok\./.test(textPreview),
    testShown: textTest.includes('Test promptu') && textTest.includes('JSON OK'),
    testHasLines: textTest.includes('ふうん、そういうことね。'),
    saveStatusShown: textSaved.includes('Zapisano personę') && textSaved.includes('backups/packs/kana-'),
    filePersonaHasMarker: personaFile.includes('SEKCJA Z EDYTORA M3-02'),
    fileFirstExampleEdited: firstExample.includes('(edytor)') && firstExample.includes('"user"'),
    fileYamlTaglineEdited: packYaml.includes('(edytor)'),
    backupDirs,
    backupHasOriginal: backupDirs.length > 0,
    reloadedPersonaHasMarker: reloadedPersona.includes('SEKCJA Z EDYTORA M3-02'),
    reloadedUserEdited: reloadedUser.includes('(edytor)'),
    modalText: textSaved,
  };
  log('[auto] persona summary:', JSON.stringify({ ...summary, modalText: undefined }));
  fs.writeFileSync(path.join(dir, 'persona_summary.json'), JSON.stringify(summary, null, 2));
  fs.writeFileSync(
    path.join(dir, 'events.json'),
    JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2),
  );
  panelWin.webContents.send('charmy:automation', { action: 'ui.close' });
  await sleep(300);
}

async function runAvatarScenario(client: AutoCoreClient, dir: string): Promise<void> {
  log('[auto] scenario: avatar');
  if (!panelWin) return;

  const js = async (code: string): Promise<any> => {
    try {
      return await panelWin!.webContents.executeJavaScript(code, true);
    } catch (err) {
      log('[auto] avatar js error:', String(err), '||', code.replace(/\s+/g, ' ').slice(0, 120));
      throw err;
    }
  };
  const modalText = async (): Promise<string> =>
    String(await js(`(() => { const m = document.querySelector('.modal-body'); return m ? m.innerText : ''; })()`));
  const waitForStatus = async (wantReady: boolean, timeoutMs = 45000): Promise<void> => {
    const deadline = Date.now() + timeoutMs;
    while (Date.now() < deadline) {
      const text = String(await js(`(() => { const el = document.querySelector('[data-avatar="status"]'); return el ? el.innerText : ''; })()`));
      if (wantReady ? text.includes('Podgląd gotowy') : text.includes('Ładowanie')) return;
      await sleep(250);
    }
    log(`[auto] avatar waitForStatus timeout (ready=${wantReady})`);
  };
  const clickSel = async (selector: string): Promise<boolean> => {
    const ok = await js(`(() => { const el = document.querySelector(${JSON.stringify(selector)}); if (el && !el.disabled) { el.click(); return true; } return false; })()`);
    log(`[auto] avatar click ${selector}: ${ok}`);
    return Boolean(ok);
  };
  const scrollTo = async (selector: string): Promise<void> => {
    await js(`(() => { const el = document.querySelector(${JSON.stringify(selector)}); if (el) el.scrollIntoView({ block: 'start' }); })()`);
    await sleep(500);
  };

  // 1) Kana -> Live2D (haru)
  panelWin.webContents.send('charmy:automation', { action: 'ui.companion', companionId: 'kana', tab: 'avatar' });
  await sleep(900);
  await waitForStatus(true);
  await sleep(700);
  await scrollTo('.modal-body');
  await js(`(() => { const m = document.querySelector('.modal-body'); if (m) m.scrollTop = 0; })()`);
  await sleep(300);
  await captureWindow(panelWin, dir, 'avatar-1-live2d.png');
  const textL2d = await modalText();
  const statusL2d = String(await js(`(() => { const el = document.querySelector('[data-avatar="status"]'); return el ? el.innerText : ''; })()`));
  const paramsL2d = await js(`(() => document.querySelectorAll('[data-avatar="params"] .pack-chip').length)()`);

  const clickedEmotion = await clickSel('[data-avatar-emotion="teasing"]');
  await sleep(450);
  const clickedMotion = await clickSel('[data-avatar-motion="nod"]');
  await sleep(550);
  await captureWindow(panelWin, dir, 'avatar-2-live2d-active.png');
  const activeL2d = String(await js(`(() => { const el = document.querySelector('[data-avatar="active"]'); return el ? el.innerText : ''; })()`));
  const targetsL2d = await js(`(() => Array.from(document.querySelectorAll('[data-avatar-target]')).map((el) => el.textContent))()`);

  // 2) mapping tables
  await scrollTo('[data-avatar="emotions-table"]');
  await captureWindow(panelWin, dir, 'avatar-3-mappings.png');
  const tablesInfo = await js(`(() => ({
    emotionsRows: document.querySelectorAll('[data-avatar="emotions-table"] tbody tr').length,
    motionsRows: document.querySelectorAll('[data-avatar="motions-table"] tbody tr').length,
    zonesRows: document.querySelectorAll('[data-avatar="zones-table"] tbody tr').length,
    hasLipSync: !!document.body.innerText.match(/Lip sync/i),
  }))()`);

  // 3) Shiori -> VRM (vrm-sample)
  panelWin.webContents.send('charmy:automation', { action: 'ui.companion', companionId: 'shiori', tab: 'avatar' });
  await sleep(1200);
  const deadline = Date.now() + 45000;
  let vrmReady = false;
  while (Date.now() < deadline) {
    const text = await modalText();
    const st = String(await js(`(() => { const el = document.querySelector('[data-avatar="status"]'); return el ? el.innerText : ''; })()`));
    if (text.includes('VRM 3D · vrm-sample') && st.includes('Podgląd gotowy')) {
      vrmReady = true;
      break;
    }
    await sleep(300);
  }
  await sleep(700);
  await js(`(() => { const m = document.querySelector('.modal-body'); if (m) m.scrollTop = 0; })()`);
  await sleep(300);
  await captureWindow(panelWin, dir, 'avatar-4-vrm.png');
  const textVrm = await modalText();
  const statusVrm = String(await js(`(() => { const el = document.querySelector('[data-avatar="status"]'); return el ? el.innerText : ''; })()`));
  const activeVrm = String(await js(`(() => { const el = document.querySelector('[data-avatar="active"]'); return el ? el.innerText : ''; })()`));
  const paramsVrm = await js(`(() => document.querySelectorAll('[data-avatar="params"] .pack-chip').length)()`);
  const clickedVrmEmotion = await clickSel('[data-avatar-emotion="happy"]');
  await sleep(600);
  const activeVrmHappy = String(await js(`(() => { const el = document.querySelector('[data-avatar="active"]'); return el ? el.innerText : ''; })()`));

  const summary = {
    statusL2d,
    loadedL2d: statusL2d.includes('Podgląd gotowy'),
    textHasLive2D: textL2d.includes('Live2D · haru'),
    paramsL2d,
    clickedEmotion,
    clickedMotion,
    activeL2d,
    targetsL2d,
    mappingTables: tablesInfo,
    vrmReady,
    statusVrm,
    textHasVrm: textVrm.includes('VRM 3D · vrm-sample'),
    paramsVrm,
    activeVrm,
    clickedVrmEmotion,
    activeVrmHappy,
    modalTextTail: textVrm.slice(0, 400),
  };
  log('[auto] avatar summary:', JSON.stringify({ ...summary, modalTextTail: undefined }));
  fs.writeFileSync(path.join(dir, 'avatar_summary.json'), JSON.stringify(summary, null, 2));
  fs.writeFileSync(
    path.join(dir, 'events.json'),
    JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2),
  );
  panelWin.webContents.send('charmy:automation', { action: 'ui.close' });
  await sleep(400);
}

async function runVoiceScenario(client: AutoCoreClient, dir: string): Promise<void> {
  log('[auto] scenario: voice');
  if (!panelWin) return;
  const js = async (code: string): Promise<any> => {
    try {
      return await panelWin!.webContents.executeJavaScript(code, true);
    } catch (err) {
      log('[auto] voice js error:', String(err), '||', code.replace(/\s+/g, ' ').slice(0, 120));
      throw err;
    }
  };
  const q = (sel: string): string =>
    `(() => { const el = document.querySelector(${JSON.stringify(sel)}); return el ? el.innerText : ''; })()`;
  const waitText = async (sel: string, needles: string[], timeoutMs: number, label: string): Promise<string> => {
    const deadline = Date.now() + timeoutMs;
    let text = '';
    while (Date.now() < deadline) {
      text = String(await js(q(sel)));
      if (needles.some((n) => text.includes(n))) return text;
      await sleep(300);
    }
    log(`[auto] voice timeout waiting for ${label}: ${text.slice(0, 160)}`);
    return text;
  };
  const scrollTo = async (sel: string, block: ScrollLogicalPosition = 'start'): Promise<void> => {
    await js(`(() => { const el = document.querySelector(${JSON.stringify(sel)}); if (el) el.scrollIntoView({ block: ${JSON.stringify(block)} }); })()`);
    await sleep(450);
  };

  panelWin.webContents.send('charmy:automation', { action: 'ui.companion', companionId: 'kana', tab: 'voice' });
  await sleep(1000);
  // góra zakładki Głos (silnik/tryb/test TTS) — kreator jest poniżej
  await js(`(() => { const m = document.querySelector('.modal-body'); if (m) m.scrollTop = 0; })()`);
  await sleep(300);
  await captureWindow(panelWin, dir, 'voice-1-tab.png');
  const tabText = String(await js(`(() => { const m = document.querySelector('.modal-body'); return m ? m.innerText : ''; })()`));

  // Krok 1: wgraj prawdziwy klip (placeholder ref_ja.wav, 8.3 s japońskiej mowy) przez <input type=file>
  await scrollTo('[data-voice="root"]');
  const clipPath = process.env.CHARMY_VOICE_CLIP || path.join(ROOT, 'data', 'voices', 'placeholder', 'ref_ja.wav');
  const clipB64 = fs.readFileSync(clipPath).toString('base64');
  const clipName = path.basename(clipPath);
  const injected = await js(`(() => {
    const input = document.querySelector('[data-voice="file"]');
    if (!input) return 'no-input';
    const bin = atob(${JSON.stringify(clipB64)});
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    const file = new File([bytes], ${JSON.stringify(clipName)}, { type: 'audio/wav' });
    const dt = new DataTransfer();
    dt.items.add(file);
    input.files = dt.files;
    input.dispatchEvent(new Event('change', { bubbles: true }));
    return 'injected:' + bytes.length;
  })()`);
  log(`[auto] voice clip ${injected} (${clipName})`);
  const status1 = await waitText('[data-voice="status"]', ['Klip gotowy', 'Błąd'], 120000, 'prepare');
  await sleep(600);
  await scrollTo('[data-voice="warnings"]', 'end').catch(() => undefined);
  await js(`(() => { const el = document.querySelector('[data-voice="root"]'); if (el) el.scrollIntoView({ block: 'start' }); })()`);
  await sleep(400);
  await captureWindow(panelWin, dir, 'voice-2-prepared.png');
  const prepared = await js(`(() => ({
    status: (document.querySelector('[data-voice="status"]') || {}).innerText || '',
    chips: Array.from(document.querySelectorAll('[data-voice="root"] .pack-chip')).map((el) => el.textContent),
    transcript: (document.querySelector('[data-voice="transcript"]') || {}).value || '',
    warnings: Array.from(document.querySelectorAll('[data-voice="warnings"] li')).map((el) => el.textContent),
    hasClipAudio: !!document.querySelector('[data-voice="clip-audio"]'),
    saveDisabledBefore: !!document.querySelector('[data-voice="save"]')?.disabled,
  }))()`);
  await captureWindow(panelWin, dir, 'voice-3-transcript.png');

  // Krok 3: synteza próbki prawdziwym workerem Qwen3-TTS (pierwsza synteza ładuje model)
  await scrollTo('[data-voice="test"]', 'center');
  const clickedTest = await js(`(() => { const b = document.querySelector('[data-voice="test"]'); if (b && !b.disabled) { b.click(); return true; } return false; })()`);
  log(`[auto] voice click test: ${clickedTest}`);
  const testStatus = await waitText('[data-voice="test-status"]', ['OK ·', 'Błąd syntezy'], 240000, 'test');
  await sleep(800);
  await js(`(() => { const b = document.querySelector('[data-voice="test"]'); if (b) b.scrollIntoView({ block: 'center' }); })()`);
  await sleep(400);
  await captureWindow(panelWin, dir, 'voice-4-tested.png');
  const testInfo = await js(`(() => ({
    status: (document.querySelector('[data-voice="test-status"]') || {}).innerText || '',
    hasTestAudio: !!document.querySelector('[data-voice="test-audio"]'),
    audioSrcBytes: ((document.querySelector('[data-voice="test-audio"]') || {}).src || '').length,
  }))()`);

  // Krok 4: zapis profilu i ustawienie dla postaci
  await scrollTo('[data-voice="save"]', 'center');
  const clickedSave = await js(`(() => { const b = document.querySelector('[data-voice="save"]'); if (b && !b.disabled) { b.click(); return true; } return false; })()`);
  log(`[auto] voice click save: ${clickedSave}`);
  const saveStatus = await waitText('[data-voice="save-status"]', ['Zapisano profil', 'Błąd zapisu'], 20000, 'save');
  await sleep(900);
  await js(`(() => { const el = document.querySelector('[data-voice="root"]'); const last = el ? el.lastElementChild : null; if (last) last.scrollIntoView({ block: 'end' }); })()`);
  await sleep(400);
  await captureWindow(panelWin, dir, 'voice-5-saved.png');
  const savedUi = await js(`(() => ({
    status: (document.querySelector('[data-voice="save-status"]') || {}).innerText || '',
    currentChips: Array.from(document.querySelectorAll('[data-voice="root"] .info-box .pack-chip')).map((el) => el.textContent),
  }))()`);

  // Weryfikacja plików i snapshotu
  const voiceDir = path.join(DATA_DIR, 'voices', 'kana-voice');
  const files = fs.existsSync(voiceDir) ? fs.readdirSync(voiceDir).sort() : [];
  let profile: any = null;
  try {
    profile = JSON.parse(fs.readFileSync(path.join(voiceDir, 'profile.json'), 'utf-8'));
  } catch {
    profile = null;
  }
  const kana = (client.snapshot?.companions || []).find((c: any) => c.id === 'kana');
  const summary = {
    tabHasWizard: tabText.includes('Kreator głosu (M3-04)'),
    injected,
    prepared: { status: prepared.status, chips: prepared.chips, transcript: prepared.transcript, warnings: prepared.warnings, hasClipAudio: prepared.hasClipAudio },
    prepareOk: status1.includes('Klip gotowy'),
    transcriptChars: String(prepared.transcript || '').length,
    clickedTest,
    testStatus,
    testOk: testStatus.includes('OK ·'),
    testInfo,
    clickedSave,
    saveStatus,
    saveOk: saveStatus.includes('Zapisano profil'),
    savedUi,
    files,
    profile: profile
      ? { id: profile.id, name: profile.name, engine: profile.engine, language: profile.language, durationS: profile.durationS, transcript: profile.transcript, sampleRate: profile.sampleRate, rmsDb: profile.rmsDb }
      : null,
    snapshotVoice: kana ? { mode: kana.voice.mode, profile: kana.voice.profile, engine: kana.voice.engine, refAudio: kana.voice.refAudio, refText: kana.voice.refText } : null,
  };
  log('[auto] voice summary:', JSON.stringify({ ...summary, prepared: { ...summary.prepared, transcript: `${summary.transcriptChars} chars` } }));
  fs.writeFileSync(path.join(dir, 'voice_summary.json'), JSON.stringify(summary, null, 2));
  fs.writeFileSync(path.join(dir, 'events.json'), JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2));
  panelWin.webContents.send('charmy:automation', { action: 'ui.close' });
  await sleep(400);
}

async function runMoodScenario(client: AutoCoreClient, dir: string): Promise<void> {
  log('[auto] scenario: mood');
  if (!panelWin) return;
  const js = async (code: string): Promise<any> => {
    try {
      return await panelWin!.webContents.executeJavaScript(code, true);
    } catch (err) {
      log('[auto] mood js error:', String(err), '||', code.replace(/\s+/g, ' ').slice(0, 120));
      throw err;
    }
  };
  const scrollTo = async (sel: string, block: ScrollLogicalPosition = 'center'): Promise<void> => {
    await js(`(() => { const el = document.querySelector(${JSON.stringify(sel)}); if (el) el.scrollIntoView({ block: ${JSON.stringify(block)} }); })()`);
    await sleep(400);
  };

  // 1) Zakładka Pamięć: paski stanu + karta nastroju (M2-04)
  panelWin.webContents.send('charmy:automation', { action: 'ui.companion', companionId: 'kana', tab: 'memory' });
  await sleep(1000);
  const deadline = Date.now() + 8000;
  let hasMood = false;
  while (Date.now() < deadline) {
    hasMood = Boolean(await js(`!!document.querySelector('[data-memory="mood"]')`));
    if (hasMood) break;
    await sleep(200);
  }
  await sleep(500);
  await scrollTo('[data-memory="mood"]', 'center');
  await sleep(500);
  await captureWindow(panelWin, dir, 'mood-1-memory-tab.png');
  const memoryInfo = await js(`(() => ({
    moodLabel: (document.querySelector('[data-memory="mood-label"]') || {}).innerText || '',
    moodCard: (document.querySelector('[data-memory="mood"]') || {}).innerText || '',
    bars: Array.from(document.querySelectorAll('.bar')).map((b) => (b.innerText || '').replace(/\\s+/g, ' ').trim()),
  }))()`);

  // 2) Zakładka Persona → Podgląd promptu: sekcja nastroju w promptcie systemowym
  panelWin.webContents.send('charmy:automation', { action: 'ui.companion', companionId: 'kana', tab: 'persona' });
  await sleep(1400);
  const clickedPreview = await js(`(() => {
    const b = Array.from(document.querySelectorAll('button')).find((x) => (x.textContent || '').includes('Podgląd promptu') && !x.disabled);
    if (b) { b.click(); return true; }
    return false;
  })()`);
  const pdeadline = Date.now() + 8000;
  let promptInfo: any = null;
  while (Date.now() < pdeadline) {
    promptInfo = await js(`(() => {
      const pre = document.querySelector('[data-persona="prompt"]');
      if (!pre) return null;
      const text = pre.innerText || '';
      const lines = text.split('\\n');
      const idx = lines.findIndex((l) => l.includes('Current mood:'));
      const lh = parseFloat(getComputedStyle(pre).lineHeight) || 17;
      if (idx >= 0) pre.scrollTop = Math.max(0, (idx - 3) * lh);
      const card = pre.closest('.persona-preview');
      if (card) card.scrollIntoView({ block: 'center' });
      return {
        idx,
        totalChars: text.length,
        moodBlock: idx >= 0 ? lines.slice(Math.max(0, idx - 1), idx + 6).join('\\n') : '',
      };
    })()`);
    if (promptInfo && promptInfo.idx >= 0) break;
    await sleep(300);
  }
  await sleep(900);
  // React potrafi przerysować podgląd po komunikacie statusu — przewiń pre jeszcze raz tuż przed zrzutem.
  const scrolled = await js(`(() => {
    const pre = document.querySelector('[data-persona="prompt"]');
    if (!pre) return { ok: false };
    const walker = document.createTreeWalker(pre, NodeFilter.SHOW_TEXT);
    let node = null;
    while ((node = walker.nextNode())) {
      const at = (node.textContent || '').indexOf('Current mood:');
      if (at >= 0) {
        const range = document.createRange();
        range.setStart(node, at);
        range.setEnd(node, Math.min((node.textContent || '').length, at + 1));
        const rect = range.getBoundingClientRect();
        const preRect = pre.getBoundingClientRect();
        pre.scrollTop = Math.max(0, pre.scrollTop + (rect.top - preRect.top) - 70);
        return { ok: true, scrollTop: pre.scrollTop, topDelta: rect.top - preRect.top };
      }
    }
    return { ok: false, reason: 'text-not-found' };
  })()`);
  log('[auto] mood prompt scroll:', JSON.stringify(scrolled));
  await sleep(350);
  await captureWindow(panelWin, dir, 'mood-2-prompt-preview.png');

  const summary = {
    hasMood,
    moodLabel: memoryInfo.moodLabel,
    moodCard: memoryInfo.moodCard,
    bars: memoryInfo.bars,
    clickedPreview,
    promptHasMoodSection: !!promptInfo && promptInfo.idx >= 0,
    promptMoodBlock: promptInfo ? promptInfo.moodBlock : '',
    promptChars: promptInfo ? promptInfo.totalChars : 0,
    promptScroll: scrolled,
  };
  log('[auto] mood summary:', JSON.stringify({ ...summary, moodCard: summary.moodCard.slice(0, 140) }));
  fs.writeFileSync(path.join(dir, 'mood_summary.json'), JSON.stringify(summary, null, 2));
  fs.writeFileSync(path.join(dir, 'events.json'), JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2));
  panelWin.webContents.send('charmy:automation', { action: 'ui.close' });
  await sleep(400);
}

async function runDesktopScenario(client: AutoCoreClient, dir: string): Promise<void> {
  log('[auto] scenario: desktop');
  if (!panelWin) return;
  const js = async (code: string): Promise<any> => {
    try {
      return await panelWin!.webContents.executeJavaScript(code, true);
    } catch (err) {
      log('[auto] desktop js error:', String(err), '||', code.replace(/\s+/g, ' ').slice(0, 120));
      throw err;
    }
  };
  const autoFile = autostartFilePath();
  const menuFile = menuEntryPath();

  panelWin.webContents.send('charmy:automation', { action: 'ui.global', tab: 'general' });
  await sleep(1000);
  const deadline = Date.now() + 8000;
  let ready = false;
  while (Date.now() < deadline) {
    ready = Boolean(await js(`!!document.querySelector('[data-autostart="card"] input[type="checkbox"]')`));
    if (ready) break;
    await sleep(150);
  }
  await sleep(300);
  await js(`(() => { const el = document.querySelector('[data-autostart="card"]'); if (el) el.scrollIntoView({ block: 'center' }); })()`);
  await sleep(450);
  await captureWindow(panelWin, dir, 'desktop-1-autostart-off.png');
  const before = await js(`(() => ({
    card: (document.querySelector('[data-autostart="card"]') || {}).innerText || '',
    exec: (document.querySelector('[data-autostart="exec"]') || {}).innerText || '',
    checked: !!document.querySelector('[data-autostart="card"] input[type="checkbox"]')?.checked,
  }))()`);

  const clickedOn = await js(`(() => {
    const el = document.querySelector('[data-autostart="card"] input[type="checkbox"]');
    if (el && !el.disabled && !el.checked) { el.click(); return true; }
    return false;
  })()`);
  let existsAfterOn = false;
  const d2 = Date.now() + 6000;
  while (Date.now() < d2) {
    existsAfterOn = fs.existsSync(autoFile);
    if (existsAfterOn) break;
    await sleep(150);
  }
  await sleep(700);
  await js(`(() => { const el = document.querySelector('[data-autostart="card"]'); if (el) el.scrollIntoView({ block: 'center' }); })()`);
  await sleep(350);
  await captureWindow(panelWin, dir, 'desktop-2-autostart-on.png');
  const afterOn = await js(`(() => ({
    card: (document.querySelector('[data-autostart="card"]') || {}).innerText || '',
    exec: (document.querySelector('[data-autostart="exec"]') || {}).innerText || '',
    checked: !!document.querySelector('[data-autostart="card"] input[type="checkbox"]')?.checked,
  }))()`);
  const entryText = existsAfterOn ? fs.readFileSync(autoFile, 'utf-8') : '';

  // wyłącz z powrotem przez ten sam przełącznik i sprawdź, że plik zniknął
  const clickedOff = await js(`(() => {
    const el = document.querySelector('[data-autostart="card"] input[type="checkbox"]');
    if (el && !el.disabled && el.checked) { el.click(); return true; }
    return false;
  })()`);
  await sleep(800);
  const removedAfterOff = !fs.existsSync(autoFile);
  const afterOff = await js(`(() => ({
    card: (document.querySelector('[data-autostart="card"]') || {}).innerText || '',
    checked: !!document.querySelector('[data-autostart="card"] input[type="checkbox"]')?.checked,
  }))()`);

  const summary = {
    ready,
    before,
    menuEntryInstalled: fs.existsSync(menuFile),
    menuEntryPath: menuFile,
    menuEntryText: fs.existsSync(menuFile) ? fs.readFileSync(menuFile, 'utf-8') : '',
    clickedOn,
    existsAfterOn,
    autoFile,
    afterOn,
    entryText,
    entryHasExec: entryText.includes('scripts/run.sh'),
    entryHasAutostartEnabled: entryText.includes('X-GNOME-Autostart-enabled=true'),
    clickedOff,
    removedAfterOff,
    afterOff,
  };
  log('[auto] desktop summary:', JSON.stringify({ ...summary, entryText: undefined, menuEntryText: undefined }));
  fs.writeFileSync(path.join(dir, 'desktop_summary.json'), JSON.stringify(summary, null, 2));
  fs.writeFileSync(path.join(dir, 'events.json'), JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2));
  panelWin.webContents.send('charmy:automation', { action: 'ui.close' });
  await sleep(400);
}

async function runMemoryV2Scenario(client: AutoCoreClient, dir: string): Promise<void> {
  log('[auto] scenario: memoryv2');
  if (!panelWin) return;
  const js = async (code: string): Promise<any> => {
    try {
      return await panelWin!.webContents.executeJavaScript(code, true);
    } catch (err) {
      log('[auto] memoryv2 js error:', String(err), '||', code.replace(/\s+/g, ' ').slice(0, 120));
      throw err;
    }
  };
  const textOf = async (sel: string): Promise<string> =>
    String(await js(`(() => { const el = document.querySelector(${JSON.stringify(sel)}); return el ? el.innerText : ''; })()`));
  const scrollTo = async (sel: string, block: ScrollLogicalPosition = 'start'): Promise<void> => {
    await js(`(() => { const el = document.querySelector(${JSON.stringify(sel)}); if (el) el.scrollIntoView({ block: ${JSON.stringify(block)} }); })()`);
    await sleep(400);
  };

  panelWin.webContents.send('charmy:automation', { action: 'ui.companion', companionId: 'kana', tab: 'memory' });
  await sleep(1000);
  const deadline = Date.now() + 8000;
  let ready = false;
  while (Date.now() < deadline) {
    ready = Boolean(await js(`!!document.querySelector('[data-memory="consolidation"]') && !!document.querySelector('[data-memory="consolidate"]')`));
    if (ready) break;
    await sleep(200);
  }
  await sleep(400);
  await scrollTo('[data-memory="consolidation"]', 'center');
  await sleep(400);
  await captureWindow(panelWin, dir, 'memoryv2-1-before.png');
  const before = {
    status: await textOf('[data-memory="consolidation-status"]'),
    report: await textOf('[data-memory="consolidation-report"]'),
    count: await textOf('[data-memory="consolidation-count"]'),
    contradictionChain: await textOf('[data-memory="contradiction-chain"]'),
    facts: await js(`(() => Array.from(document.querySelectorAll('[data-memory-fact]')).map((el) => (el.innerText || '').replace(/\\s+/g, ' ').trim()))()`),
  };

  const clicked = await js(`(() => {
    const b = document.querySelector('[data-memory="consolidate"]');
    if (b && !b.disabled) { b.click(); return true; }
    return false;
  })()`);
  let afterCount = '';
  const d2 = Date.now() + 12000;
  while (Date.now() < d2) {
    afterCount = (await textOf('[data-memory="consolidation-count"]')).trim();
    if (afterCount === '2') break;
    await sleep(200);
  }
  await sleep(900);
  await scrollTo('[data-memory="consolidation"]', 'center');
  await sleep(450);
  await captureWindow(panelWin, dir, 'memoryv2-2-consolidated.png');
  const after = {
    count: await textOf('[data-memory="consolidation-count"]'),
    status: await textOf('[data-memory="consolidation-status"]'),
    report: await textOf('[data-memory="consolidation-report"]'),
    contradictionChain: await textOf('[data-memory="contradiction-chain"]'),
    facts: await js(`(() => Array.from(document.querySelectorAll('[data-memory-fact]')).map((el) => (el.innerText || '').replace(/\\s+/g, ' ').trim()))()`),
  };

  await scrollTo('[data-memory="episodes"]', 'start');
  await sleep(450);
  await captureWindow(panelWin, dir, 'memoryv2-3-after-lists.png');
  const lists = {
    episodes: await js(`(() => Array.from(document.querySelectorAll('[data-memory="episodes"] .memory-item')).map((el) => (el.innerText || '').replace(/\\s+/g, ' ').trim()))()`),
    loops: await js(`(() => Array.from(document.querySelectorAll('[data-memory="loops"] .memory-item')).map((el) => (el.innerText || '').replace(/\\s+/g, ' ').trim()))()`),
  };

  // log konsolidacji zapisany przez rdzeń
  let logEntries: any[] = [];
  try {
    const logFile = path.join(LOGS_DIR, 'consolidation.jsonl');
    logEntries = fs
      .readFileSync(logFile, 'utf-8')
      .split('\n')
      .filter((line) => line.trim())
      .map((line) => JSON.parse(line));
  } catch {
    logEntries = [];
  }
  const manual = logEntries.find((e) => e.source === 'manual');

  const summary = {
    ready,
    clicked,
    before,
    afterCount,
    after,
    lists,
    manualLog: manual ? { companionId: manual.companionId, source: manual.source, report: manual.report } : null,
  };
  log('[auto] memoryv2 summary:', JSON.stringify({ ...summary, before: { ...before, facts: before.facts.length }, after: { ...after, facts: after.facts.length }, lists: { episodes: lists.episodes.length, loops: lists.loops.length } }));
  fs.writeFileSync(path.join(dir, 'memoryv2_summary.json'), JSON.stringify(summary, null, 2));
  fs.writeFileSync(path.join(dir, 'events.json'), JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2));
  panelWin.webContents.send('charmy:automation', { action: 'ui.close' });
  await sleep(400);
}

async function runAutonomyV2Scenario(client: AutoCoreClient, dir: string): Promise<void> {
  log('[auto] scenario: autonomyv2');
  if (!panelWin) return;
  const js = async (code: string): Promise<any> => {
    try {
      return await panelWin!.webContents.executeJavaScript(code, true);
    } catch (err) {
      log('[auto] autonomyv2 js error:', String(err), '||', code.replace(/\s+/g, ' ').slice(0, 120));
      throw err;
    }
  };
  const textOf = async (sel: string): Promise<string> =>
    String(await js(`(() => { const el = document.querySelector(${JSON.stringify(sel)}); return el ? el.innerText : ''; })()`));
  const scrollTo = async (sel: string, block: ScrollLogicalPosition = 'center'): Promise<void> => {
    await js(`(() => { const el = document.querySelector(${JSON.stringify(sel)}); if (el) el.scrollIntoView({ block: ${JSON.stringify(block)} }); })()`);
    await sleep(400);
  };

  // 1) Ustawienia globalne → Autonomia: tryb skupienia + minimalny odstęp
  panelWin.webContents.send('charmy:automation', { action: 'ui.global', tab: 'autonomy' });
  await sleep(1000);
  const deadline = Date.now() + 8000;
  let ready = false;
  while (Date.now() < deadline) {
    ready = Boolean(await js(`!!document.querySelector('[data-autonomy-focus="work"]')`));
    if (ready) break;
    await sleep(200);
  }
  await sleep(300);
  const before = {
    focusText: await textOf('[data-autonomy="focus-setting"]'),
    active: await js(
      `(() => Array.from(document.querySelectorAll('[data-autonomy-focus]')).filter((b) => b.getAttribute('aria-pressed') === 'true').map((b) => b.getAttribute('data-autonomy-focus')))()`,
    ),
  };
  const clicked = await js(`(() => {
    const b = document.querySelector('[data-autonomy-focus="work"]');
    if (b && !b.disabled) { b.click(); return true; }
    return false;
  })()`);
  let active = '';
  const d2 = Date.now() + 6000;
  while (Date.now() < d2) {
    active = String(
      await js(
        `(() => Array.from(document.querySelectorAll('[data-autonomy-focus]')).filter((b) => b.getAttribute('aria-pressed') === 'true').map((b) => b.getAttribute('data-autonomy-focus')).join(','))()`,
      ),
    );
    if (active === 'work') break;
    await sleep(150);
  }
  await sleep(600);
  await scrollTo('[data-autonomy="focus-setting"]', 'center');
  await sleep(400);
  await captureWindow(panelWin, dir, 'autonomyv2-1-focus-settings.png');
  const settingsInfo = await js(`(() => ({
    focusText: (document.querySelector('[data-autonomy="focus-setting"]') || {}).innerText || '',
    minGapValue: (document.querySelector('[data-autonomy="min-gap"] input') || {}).value || '',
    active: Array.from(document.querySelectorAll('[data-autonomy-focus]')).filter((b) => b.getAttribute('aria-pressed') === 'true').map((b) => b.getAttribute('data-autonomy-focus')),
  }))()`);

  // 2) Panel główny: karta Autonomia z badge trybu i historią decyzji (z autonomy.jsonl)
  panelWin.webContents.send('charmy:automation', { action: 'ui.close' });
  await sleep(800);
  const cardDeadline = Date.now() + 8000;
  let cardReady = false;
  while (Date.now() < cardDeadline) {
    cardReady = Boolean(await js(`!!document.querySelector('[data-autonomy="card"]')`));
    if (cardReady) break;
    await sleep(200);
  }
  await sleep(400);
  await scrollTo('[data-autonomy="card"]', 'center');
  await sleep(500);
  await captureWindow(panelWin, dir, 'autonomyv2-2-panel-history.png');
  const cardInfo = await js(`(() => ({
    badge: (document.querySelector('[data-autonomy="focus-badge"]') || {}).innerText || '',
    history: Array.from(document.querySelectorAll('[data-autonomy="history"] li')).map((el) => (el.innerText || '').replace(/\\s+/g, ' ').trim()),
    cardText: (document.querySelector('[data-autonomy="card"]') || {}).innerText || '',
  }))()`);

  const snapshot = client.snapshot || {};
  const summary = {
    ready,
    clicked,
    before,
    active,
    settingsInfo,
    cardReady,
    cardInfo,
    snapshotFocusMode: snapshot.autonomy?.focusMode ?? null,
    snapshotHistoryLen: Array.isArray(snapshot.autonomy?.history) ? snapshot.autonomy.history.length : 0,
  };
  log('[auto] autonomyv2 summary:', JSON.stringify({ ...summary, settingsInfo: { ...summary.settingsInfo, focusText: undefined }, cardInfo: { badge: cardInfo.badge, historyCount: cardInfo.history.length } }));
  fs.writeFileSync(path.join(dir, 'autonomyv2_summary.json'), JSON.stringify(summary, null, 2));
  fs.writeFileSync(path.join(dir, 'events.json'), JSON.stringify(client.events.map((ev) => ({ type: ev.type, payload: ev.payload })), null, 2));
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

    if (scenario === 'interact') {
      await runInteractionScenario(client, dir);
      return;
    }
    if (scenario === 'autonomy') {
      await runAutonomyScenario(client, dir);
      return;
    }
    if (scenario === 'ptt') {
      await runPttScenario(client, dir);
      return;
    }
    if (scenario === 'stream') {
      await runStreamScenario(client, dir);
      return;
    }
    if (scenario === 'diagnostics') {
      await runDiagnosticsScenario(client, dir);
      return;
    }
    if (scenario === 'packs') {
      await runPacksScenario(client, dir);
      return;
    }
    if (scenario === 'persona') {
      await runPersonaScenario(client, dir);
      return;
    }
    if (scenario === 'avatar') {
      await runAvatarScenario(client, dir);
      return;
    }
    if (scenario === 'voice') {
      await runVoiceScenario(client, dir);
      return;
    }
    if (scenario === 'mood') {
      await runMoodScenario(client, dir);
      return;
    }
    if (scenario === 'desktop') {
      await runDesktopScenario(client, dir);
      return;
    }
    if (scenario === 'memoryv2') {
      await runMemoryV2Scenario(client, dir);
      return;
    }
    if (scenario === 'autonomyv2') {
      await runAutonomyV2Scenario(client, dir);
      return;
    }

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
          (ev) => isLineAudioStart(ev, greetLine.payload.lineId),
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
        (ev) => isLineAudioStart(ev, lineId),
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
          (ev) => isLineAudioStart(ev, greetLine.payload.lineId),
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
    seedPackagedHome();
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
