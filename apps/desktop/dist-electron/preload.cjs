"use strict";

// src/main/preload.ts
var import_electron = require("electron");
function subscribe(channel, cb) {
  const listener = (_event, value) => cb(value);
  import_electron.ipcRenderer.on(channel, listener);
  return () => import_electron.ipcRenderer.removeListener(channel, listener);
}
var api = {
  getRuntime: () => import_electron.ipcRenderer.invoke("runtime:get"),
  onCoreStatus: (cb) => {
    void cb;
    return () => void 0;
  },
  onCursor: (cb) => subscribe("overlay:cursor", cb),
  overlaySetInteractive: (interactive) => import_electron.ipcRenderer.send("overlay:interactive", interactive),
  overlayDrag: (dx, dy) => import_electron.ipcRenderer.send("overlay:drag", dx, dy),
  overlayDragEnd: () => import_electron.ipcRenderer.send("overlay:drag-end"),
  overlaySetFocusMode: (enabled) => import_electron.ipcRenderer.send("overlay:focus-mode", enabled),
  onPtt: (cb) => subscribe("charmy:ptt", cb),
  registerPtt: (hotkey) => import_electron.ipcRenderer.send("ptt:register", hotkey),
  openPanel: () => import_electron.ipcRenderer.send("panel:open"),
  hidePanel: () => import_electron.ipcRenderer.send("panel:hide"),
  openExternal: (url) => import_electron.ipcRenderer.send("external:open", url),
  getContext: () => import_electron.ipcRenderer.invoke("context:get"),
  getAutostart: () => import_electron.ipcRenderer.invoke("autostart:get"),
  setAutostart: (enabled) => import_electron.ipcRenderer.invoke("autostart:set", enabled),
  onAutomation: (cb) => subscribe("charmy:automation", cb),
  ready: (channel) => import_electron.ipcRenderer.send("window:ready", channel),
  log: (message) => import_electron.ipcRenderer.send("app:log", message),
  saveOverlayPosition: () => import_electron.ipcRenderer.send("overlay:save-position"),
  savePttDebug: (b64) => import_electron.ipcRenderer.send("ptt:debug-save", b64)
};
import_electron.contextBridge.exposeInMainWorld("charmy", api);
