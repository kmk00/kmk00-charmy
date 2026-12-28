import type { AutostartInfo } from './protocol';

export {};

export interface RuntimeInfo {
  port: number;
  token: string;
  pid?: number;
}

export interface CursorInfo {
  x: number;
  y: number;
  inside: boolean;
}

export interface ContextInfo {
  idleSeconds: number;
  activeApp: string | null;
  activeTitle: string | null;
  music: null;
}

export interface AutomationMessage {
  action: string;
  [key: string]: unknown;
}

declare global {
  interface Window {
    charmy: {
      getRuntime(): Promise<RuntimeInfo | null>;
      onCoreStatus(cb: (online: boolean) => void): () => void;
      onCursor(cb: (info: CursorInfo) => void): () => void;
      overlaySetInteractive(interactive: boolean): void;
      overlayDrag(dx: number, dy: number): void;
      overlayDragEnd(): void;
      overlaySetFocusMode(enabled: boolean): void;
      onPtt(cb: (phase: 'down' | 'up') => void): () => void;
      registerPtt(hotkey: string): void;
      openPanel(): void;
      hidePanel(): void;
      openExternal(url: string): void;
      getContext(): Promise<ContextInfo>;
      getAutostart?(): Promise<AutostartInfo>;
      setAutostart?(enabled: boolean): Promise<AutostartInfo>;
      onAutomation(cb: (msg: AutomationMessage) => void): () => void;
      ready(channel: 'panel' | 'overlay'): void;
      log(message: string): void;
      saveOverlayPosition(): void;
      savePttDebug?(b64: string): void;
    };
  }
}
