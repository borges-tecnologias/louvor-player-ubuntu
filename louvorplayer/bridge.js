// Ponte entre a página do Louvor Player e o aplicativo do Ubuntu.
// Roda antes do código do site, só no quadro principal.
(() => {
  // O app já está "instalado": esconde o botão "Instalar o app" do site.
  try { Object.defineProperty(navigator, 'standalone', { get: () => true }); } catch (e) { /* ignore */ }

  const send = (msg) => {
    try { window.webkit.messageHandlers.louvor.postMessage(JSON.stringify(msg)); } catch (e) { /* fora do app */ }
  };

  // Downloads: o site escolhe o nome ("Artista - Título.mp3"); o app usa esse nome ao salvar.
  document.addEventListener('click', (e) => {
    const a = e.target && e.target.closest && e.target.closest('a[download]');
    if (a && a.download) send({ type: 'download-name', name: a.download });
  }, true);

  // Avisa o app quando a música toca ou pausa (para continuar tocando com a janela fechada
  // e mostrar o nome da música no título da janela).
  let last = null;
  const report = () => {
    const media = [...document.querySelectorAll('audio, video')];
    const playing = media.some((m) => !m.paused && !m.ended && m.readyState > 1);
    const md = navigator.mediaSession && navigator.mediaSession.metadata;
    const info = { type: 'state', playing, title: md ? md.title : '', artist: md ? md.artist : '' };
    const key = JSON.stringify(info);
    if (key !== last) { last = key; send(info); }
  };
  for (const ev of ['play', 'playing', 'pause', 'ended', 'emptied', 'loadedmetadata']) {
    document.addEventListener(ev, () => setTimeout(report, 50), true);
  }
  setInterval(report, 3000);
})();
