// Bridge: Overwolf GEP -> local backend (ws://127.0.0.1:8765/ingest).
// It does not interpret data: raw objects are forwarded, all logic lives in the backend.
// The required features deliberately do NOT include "augments": Riot forbids using that data.
const TFT_ID = 28164;
const INGEST_URL = "ws://127.0.0.1:8765/ingest";
const FEATURES = ["me", "match_info", "roster", "store", "board", "bench", "game_info"];

let ws = null;
let retry = 500;
let overlayId = null;
let visible = true;

function send(msg) {
  if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(msg));
}

function connect() {
  ws = new WebSocket(INGEST_URL);
  ws.onopen = () => { retry = 500; requestInitialState(); };
  ws.onclose = () => { setTimeout(connect, retry); retry = Math.min(retry * 2, 8000); };
  ws.onerror = () => ws.close();
}

function registerFeatures() {
  overwolf.games.events.setRequiredFeatures(FEATURES, (r) => {
    if (!r.success) setTimeout(registerFeatures, 2000);   // GEP may not be ready right after the game starts
    else requestInitialState();
  });
}

function requestInitialState() {
  overwolf.games.events.getInfo((r) => {
    if (r && r.success && r.res) send({ kind: "snapshot", payload: r.res });
  });
}

overwolf.games.events.onInfoUpdates2.addListener((u) => send({ kind: "info", payload: u }));
overwolf.games.events.onNewEvents.addListener((e) => {
  (e.events || []).forEach((ev) => send({ kind: "event", payload: ev }));
});
overwolf.games.events.onError.addListener((e) => console.warn("GEP error", e));

// Overlay window: opened with the game, closed when it exits.
function openOverlay() {
  overwolf.windows.obtainDeclaredWindow("overlay", (r) => {
    if (!r.success) return;
    overlayId = r.window.id;
    overwolf.windows.restore(overlayId, () => {});
  });
}

overwolf.games.onGameInfoUpdated.addListener((u) => {
  const g = u.gameInfo;
  if (!g || g.classId !== TFT_ID) return;
  if (u.runningChanged || u.gameChanged) {
    if (g.isRunning) { registerFeatures(); openOverlay(); }
    else if (overlayId) overwolf.windows.close(overlayId);
  }
});

overwolf.settings.hotkeys.onPressed.addListener((e) => {
  if (e.name !== "toggle_overlay" || !overlayId) return;
  visible = !visible;
  visible ? overwolf.windows.restore(overlayId, () => {}) : overwolf.windows.minimize(overlayId, () => {});
});

connect();
overwolf.games.getRunningGameInfo((g) => {
  if (g && g.isRunning && g.classId === TFT_ID) { registerFeatures(); openOverlay(); }
});
