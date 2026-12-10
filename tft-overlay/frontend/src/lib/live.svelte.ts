import type { Snapshot } from './types';

const WS_URL = new URLSearchParams(location.search).get('ws') ?? 'ws://127.0.0.1:8765/ui';

class Live {
  snap = $state<Snapshot | null>(null);
  online = $state(false);
  #ws: WebSocket | null = null;
  #retry = 500;

  connect() {
    const ws = new WebSocket(WS_URL);
    this.#ws = ws;
    ws.onopen = () => { this.online = true; this.#retry = 500; };
    ws.onmessage = (e) => {
      const m = JSON.parse(e.data);
      if (m.type === 'snapshot') this.snap = m;
    };
    ws.onclose = () => {
      this.online = false;
      setTimeout(() => this.connect(), this.#retry);
      this.#retry = Math.min(this.#retry * 2, 8000);
    };
    ws.onerror = () => ws.close();
  }

  /** The only user action: pick a comp (null = clear the selection). */
  select(id: string | null) {
    if (this.#ws?.readyState === WebSocket.OPEN) this.#ws.send(JSON.stringify({ type: 'select_comp', id }));
  }
}

export const live = new Live();
