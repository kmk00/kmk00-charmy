import { contextBridge, ipcRenderer } from 'electron';

function subscribe<T>(channel: string, cb: (value: T) => void): () => void {
  const listener = (_event: unknown, value: T) => cb(value);
  ipcRenderer.on(channel, listener);
  return () => ipcRenderer.removeListener(channel, listener);
}

const api = {
  getRuntime: () => ipcRenderer.invoke('runtime:get'),
  onCoreStatus: (cb: (online: boolean) => void) => {
    // Reserved for future use; connection status is tracked by CoreClient.
    void cb;
    return () => undefined;
  },
  onCursor: (cb: (info: { x: number; y: number; inside: boolean }) => void) => subscribe('overlay:cursor', cb),
  overlaySetInteractive: (interactive: boolean) => ipcRenderer.send('overlay:interactive', interactive),
  overlayDrag: (dx: number, dy: number) => ipcRenderer.send('overlay:drag', dx, dy),
  overlayDragEnd: () => ipcRenderer.send('overlay:drag-end'),
  overlaySetFocusMode: (enabled: boolean) => ipcRenderer.send('overlay:focus-mode', enabled),
  onPtt: (cb: (phase: 'down' | 'up') => void) => subscribe('charmy:ptt', cb),
  registerPtt: (hotkey: string) => ipcRenderer.send('ptt:register', hotkey),
  openPanel: () => ipcRenderer.send('panel:open'),
  hidePanel: () => ipcRenderer.send('panel:hide'),
  openExternal: (url: string) => ipcRenderer.send('external:open', url),
  getContext: () => ipcRenderer.invoke('context:get'),
  getAutostart: () => ipcRenderer.invoke('autostart:get'),
  setAutostart: (enabled: boolean) => ipcRenderer.invoke('autostart:set', enabled),
  onAutomation: (cb: (msg: Record<string, unknown>) => void) => subscribe('charmy:automation', cb),
  ready: (channel: 'panel' | 'overlay') => ipcRenderer.send('window:ready', channel),
  log: (message: string) => ipcRenderer.send('app:log', message),
  saveOverlayPosition: () => ipcRenderer.send('overlay:save-position'),
  savePttDebug: (b64: string) => ipcRenderer.send('ptt:debug-save', b64),
};

contextBridge.exposeInMainWorld('charmy', api);
