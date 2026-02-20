/**
 * WebSocket manager with auto-reconnect and exponential backoff.
 * Connects to /api/v1/ws?token=<JWT> for real-time server push.
 */

import Constants from 'expo-constants';
import { AppState, type AppStateStatus } from 'react-native';

export type WSEventType = 'task_dispatched' | 'task_updated';

export interface WSEvent {
  type: WSEventType;
  payload: Record<string, unknown>;
}

export type WSEventListener = (event: WSEvent) => void;

// Backoff delays in ms: 1s → 2s → 4s → 8s → 16s → 30s cap
const BACKOFF_DELAYS = [1000, 2000, 4000, 8000, 16000, 30000];
const PING_INTERVAL_MS = 25000;

function getWSUrl(): string {
  const httpUrl =
    Constants.expoConfig?.extra?.apiUrl || 'http://localhost:8000/api/v1';
  return httpUrl.replace(/^http/, 'ws') + '/ws';
}

class WebSocketManager {
  private ws: WebSocket | null = null;
  private listeners = new Set<WSEventListener>();
  private reconnectAttempt = 0;
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private pingTimer: ReturnType<typeof setInterval> | null = null;
  private getToken: (() => Promise<string | null>) | null = null;
  private isConnecting = false;
  private intentionalClose = false;
  private appStateSub: ReturnType<typeof AppState.addEventListener> | null =
    null;

  /**
   * Initialize with a token getter and connect.
   * Call once after successful authentication.
   */
  async start(getToken: () => Promise<string | null>): Promise<void> {
    this.getToken = getToken;
    this.intentionalClose = false;
    await this.connect();

    this.appStateSub = AppState.addEventListener(
      'change',
      this.handleAppState,
    );
  }

  /**
   * Disconnect and stop reconnection attempts. Call on logout.
   */
  stop(): void {
    this.intentionalClose = true;
    this.clearTimers();
    if (this.appStateSub) {
      this.appStateSub.remove();
      this.appStateSub = null;
    }
    if (this.ws) {
      this.ws.close(1000, 'Client logout');
      this.ws = null;
    }
    this.getToken = null;
    this.reconnectAttempt = 0;
  }

  /**
   * Subscribe to WebSocket events. Returns unsubscribe function.
   */
  addEventListener(listener: WSEventListener): () => void {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  get isConnected(): boolean {
    return this.ws?.readyState === WebSocket.OPEN;
  }

  // --- Private ---

  private handleAppState = (state: AppStateStatus) => {
    if (state === 'active' && !this.isConnected && !this.intentionalClose) {
      this.reconnectAttempt = 0;
      this.connect().catch(() => {});
    }
  };

  private async connect(): Promise<void> {
    if (this.isConnecting || this.intentionalClose) return;
    if (this.ws?.readyState === WebSocket.OPEN) return;

    this.isConnecting = true;

    try {
      const token = await this.getToken?.();
      if (!token) {
        this.isConnecting = false;
        return;
      }

      const url = `${getWSUrl()}?token=${encodeURIComponent(token)}`;
      this.ws = new WebSocket(url);

      this.ws.onopen = () => {
        this.isConnecting = false;
        this.reconnectAttempt = 0;
        this.startPing();
      };

      this.ws.onmessage = (event: MessageEvent) => {
        if (event.data === 'pong') return;
        try {
          const parsed: WSEvent = JSON.parse(event.data as string);
          this.emit(parsed);
        } catch {
          // Ignore malformed messages
        }
      };

      this.ws.onerror = () => {
        this.isConnecting = false;
      };

      this.ws.onclose = () => {
        this.isConnecting = false;
        this.stopPing();
        if (!this.intentionalClose) {
          this.scheduleReconnect();
        }
      };
    } catch {
      this.isConnecting = false;
      if (!this.intentionalClose) {
        this.scheduleReconnect();
      }
    }
  }

  private scheduleReconnect(): void {
    if (this.reconnectTimer) return;
    const delay =
      BACKOFF_DELAYS[
        Math.min(this.reconnectAttempt, BACKOFF_DELAYS.length - 1)
      ];
    this.reconnectAttempt++;
    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null;
      this.connect().catch(() => {});
    }, delay);
  }

  private startPing(): void {
    this.stopPing();
    this.pingTimer = setInterval(() => {
      if (this.ws?.readyState === WebSocket.OPEN) {
        this.ws.send('ping');
      }
    }, PING_INTERVAL_MS);
  }

  private stopPing(): void {
    if (this.pingTimer) {
      clearInterval(this.pingTimer);
      this.pingTimer = null;
    }
  }

  private clearTimers(): void {
    this.stopPing();
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
  }

  private emit(event: WSEvent): void {
    for (const listener of this.listeners) {
      try {
        listener(event);
      } catch {
        // Don't let listener errors break the WebSocket loop
      }
    }
  }
}

export const webSocketManager = new WebSocketManager();
