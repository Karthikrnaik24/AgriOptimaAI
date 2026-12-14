const RAW_WS_BASE = (import.meta.env.VITE_WS_BASE_URL || '').trim().replace(/\/+$/, '');

export function buildWsUrl(path = '/ws/simulate') {
  const normalized = path.startsWith('/') ? path : `/${path}`;
  if (RAW_WS_BASE) {
    const wsBase = RAW_WS_BASE.replace(/^https:\/\//i, 'wss://').replace(/^http:\/\//i, 'ws://');
    return `${wsBase}${normalized}`;
  }
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${protocol}//${window.location.host}${normalized}`;
}

const KEEPALIVE_INTERVAL_MS = 20000;

export class SimulationSocketClient {
  constructor({ onFrame, onStatusChange, onError }) {
    this.onFrame = onFrame;
    this.onStatusChange = onStatusChange;
    this.onError = onError;
    this.ws = null;
    this.manualClose = false;
    this.reconnectAttempts = 0;
    this.reconnectTimer = null;
    this.keepaliveTimer = null;
  }

  _startKeepalive() {
    this._stopKeepalive();
    this.keepaliveTimer = setInterval(() => {
      if (this.ws && this.ws.readyState === WebSocket.OPEN) {
        try {
          this.ws.send(JSON.stringify({ action: 'PING' }));
        } catch {
          // Ignore keepalive send errors; onclose handles reconnect
        }
      }
    }, KEEPALIVE_INTERVAL_MS);
  }

  _stopKeepalive() {
    if (this.keepaliveTimer) {
      clearInterval(this.keepaliveTimer);
      this.keepaliveTimer = null;
    }
  }

  connect() {
    if (this.ws && (this.ws.readyState === WebSocket.OPEN || this.ws.readyState === WebSocket.CONNECTING)) {
      return;
    }

    this.manualClose = false;
    this.onStatusChange?.('connecting');

    const socket = new WebSocket(buildWsUrl('/ws/simulate'));
    this.ws = socket;

    socket.onopen = () => {
      if (this.manualClose || this.ws !== socket) return;
      this.reconnectAttempts = 0;
      this.onError?.(null);
      this.onStatusChange?.('connected');
      this._startKeepalive();
    };

    socket.onmessage = (event) => {
      if (this.manualClose || this.ws !== socket) return;
      try {
        const frame = JSON.parse(event.data);
        if (frame?.type === 'pong' || frame?.type === 'heartbeat') {
          return;
        }
        this.onFrame?.(frame);
      } catch {
        this.onError?.('Received malformed WebSocket message from server.');
      }
    };

    socket.onerror = () => {
      if (this.manualClose || this.ws !== socket) return;
      this.onError?.('WebSocket transport error.');
    };

    socket.onclose = () => {
      this._stopKeepalive();
      if (this.ws === socket) {
        this.ws = null;
      }
      if (this.manualClose) {
        this.onStatusChange?.('disconnected');
        return;
      }
      this.onStatusChange?.('reconnecting');
      const delay = Math.min(3000, 400 * Math.pow(1.6, this.reconnectAttempts));
      this.reconnectAttempts += 1;
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = setTimeout(() => {
        if (!this.manualClose) {
          this.connect();
        }
      }, delay);
    };
  }

  sendCommand(command) {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
      throw new Error('WebSocket is not connected.');
    }
    this.ws.send(JSON.stringify(command));
  }

  disconnect() {
    this.manualClose = true;
    clearTimeout(this.reconnectTimer);
    this._stopKeepalive();
    const socket = this.ws;
    this.ws = null;
    if (socket) {
      socket.onopen = null;
      socket.onmessage = null;
      socket.onerror = null;
      socket.onclose = null;
      if (socket.readyState === WebSocket.OPEN) {
        try {
          socket.send(JSON.stringify({ action: 'DISCONNECT' }));
        } catch {
          // Ignore send errors while closing
        }
        socket.close();
      } else if (socket.readyState === WebSocket.CONNECTING) {
        // Detach handlers and allow handshake to settle before closing cleanly
        socket.onopen = () => socket.close();
      }
    }
    this.onStatusChange?.('disconnected');
  }
}
