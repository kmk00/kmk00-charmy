import type { ServerEvent } from './protocol';

export type ConnectionStatus = 'connecting' | 'online' | 'offline';

type EventListener = (event: ServerEvent) => void;
type StatusListener = (status: ConnectionStatus) => void;

/** Reconnecting WebSocket client for the local Charmy Core. */
export class CoreClient {
  private ws: WebSocket | null = null;
  private listeners = new Set<EventListener>();
  private statusListeners = new Set<StatusListener>();
  private retryTimer: number | null = null;
  private stopped = false;
  private _status: ConnectionStatus = 'connecting';

  get status(): ConnectionStatus {
    return this._status;
  }

  start(): void {
    this.stopped = false;
    void this.connect();
  }

  stop(): void {
    this.stopped = true;
    if (this.retryTimer) window.clearTimeout(this.retryTimer);
    this.ws?.close();
    this.ws = null;
  }

  onEvent(cb: EventListener): () => void {
    this.listeners.add(cb);
    return () => this.listeners.delete(cb);
  }

  onStatus(cb: StatusListener): () => void {
    this.statusListeners.add(cb);
    cb(this._status);
    return () => this.statusListeners.delete(cb);
  }

  send(type: string, payload: Record<string, unknown> = {}): boolean {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) return false;
    this.ws.send(JSON.stringify({ type, payload }));
    return true;
  }

  private setStatus(status: ConnectionStatus): void {
    if (this._status === status) return;
    this._status = status;
    for (const cb of this.statusListeners) cb(status);
  }

  private scheduleReconnect(delay = 1500): void {
    if (this.stopped) return;
    if (this.retryTimer) window.clearTimeout(this.retryTimer);
    this.retryTimer = window.setTimeout(() => void this.connect(), delay);
  }

  private async connect(): Promise<void> {
    if (this.stopped) return;
    this.setStatus(this._status === 'online' ? 'connecting' : this._status);
    const runtime = await window.charmy.getRuntime().catch(() => null);
    if (!runtime) {
      this.setStatus('offline');
      this.scheduleReconnect(1500);
      return;
    }
    let ws: WebSocket;
    try {
      ws = new WebSocket(`ws://127.0.0.1:${runtime.port}/ws`);
    } catch {
      this.setStatus('offline');
      this.scheduleReconnect();
      return;
    }
    this.ws = ws;
    let opened = false;

    ws.onopen = () => {
      opened = true;
      this.setStatus('online');
      ws.send(JSON.stringify({ type: 'hello', payload: { token: runtime.token, client: 'desktop', version: '0.1.0' } }));
    };
    ws.onmessage = (message) => {
      try {
        const event = JSON.parse(String(message.data)) as ServerEvent;
        if (event.type === 'pong') return;
        for (const cb of this.listeners) cb(event);
      } catch (err) {
        console.warn('[core] bad message', err);
      }
    };
    ws.onerror = () => {
      /* onclose handles reconnect */
    };
    ws.onclose = () => {
      if (this.ws === ws) this.ws = null;
      this.setStatus('offline');
      if (!opened) {
        // Core may still be starting; retry quickly.
        this.scheduleReconnect(1200);
      } else {
        this.scheduleReconnect(1500);
      }
    };
  }
}
