// Connexion WebSocket : message JSON « hello » (carte), puis snapshots binaires. Reconnexion automatique
// (le serveur renvoie alors un état complet).

export function connect({ onHello, onSnapshot, onStatus }) {
  let ws = null;
  let closed = false;
  let retry = 0;

  function open() {
    const proto = location.protocol === 'https:' ? 'wss' : 'ws';
    ws = new WebSocket(`${proto}://${location.host}/ws`);
    ws.binaryType = 'arraybuffer';
    onStatus?.('connexion…');
    ws.onopen = () => { retry = 0; onStatus?.('connecté'); };
    ws.onmessage = (e) => {
      if (typeof e.data === 'string') {
        const msg = JSON.parse(e.data);
        if (msg.t === 'hello') onHello(msg);
      } else {
        onSnapshot(e.data);
      }
    };
    ws.onclose = () => {
      if (closed) return;
      retry = Math.min(retry + 1, 5);
      onStatus?.('déconnecté, nouvel essai…');
      setTimeout(open, 500 * retry);
    };
  }

  open();
  return {
    close() { closed = true; ws?.close(); },
    get socket() { return ws; },
  };
}
