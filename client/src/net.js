// Connexion WebSocket : messages JSON (« hello » = carte, « you », « players ») et snapshots binaires.
// Reconnexion automatique (le serveur renvoie alors un état complet).

export function connect({ room = '', onHello, onMessage, onSnapshot, onStatus, onGone }) {
  let ws = null;
  let closed = false;
  let retry = 0;

  function open() {
    const proto = location.protocol === 'https:' ? 'wss' : 'ws';
    ws = new WebSocket(`${proto}://${location.host}/ws${room ? `?room=${encodeURIComponent(room)}` : ''}`);
    ws.binaryType = 'arraybuffer';
    onStatus?.('connexion…');
    ws.onopen = () => { retry = 0; onStatus?.('connecté'); };
    ws.onmessage = (e) => {
      if (typeof e.data === 'string') {
        const msg = JSON.parse(e.data);
        if (msg.t === 'hello') onHello(msg);
        else onMessage?.(msg);
      } else {
        onSnapshot(e.data);
      }
    };
    ws.onclose = (e) => {
      if (closed) return;
      if (e.code === 4000) {          // notre commandant a été repris dans un autre onglet : on ne le reprend pas
        closed = true;
        onStatus?.('commandant repris dans un autre onglet');
        return;
      }
      if (e.code === 4004) {          // salon inconnu ou disparu : inutile de réessayer
        closed = true;
        onStatus?.('ce salon n’existe plus');
        onGone?.();
        return;
      }
      retry = Math.min(retry + 1, 5);
      onStatus?.('déconnecté, nouvel essai…');
      setTimeout(open, 500 * retry);
    };
  }

  open();
  return {
    send(obj) {
      if (ws?.readyState === WebSocket.OPEN) ws.send(JSON.stringify(obj));
    },
    close() { closed = true; ws?.close(); },
    get socket() { return ws; },
  };
}
