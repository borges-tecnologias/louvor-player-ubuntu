#!/bin/bash
# Gera LouvorPlayer_<versão>_amd64.deb na pasta do projeto.
set -euo pipefail
umask 022
cd "$(dirname "$0")/.."
VERSION=$(python3 -c "import re;print(re.search(r'VERSION = \"([^\"]+)\"', open('louvorplayer/config.py').read()).group(1))")
PKG=LouvorPlayer_${VERSION}_amd64
ROOT=$(mktemp -d)
trap 'rm -rf "$ROOT"' EXIT
chmod 755 "$ROOT"

install -d "$ROOT/DEBIAN" "$ROOT/usr/bin" "$ROOT/usr/lib/louvor-player/louvorplayer" \
  "$ROOT/usr/share/applications" "$ROOT/usr/share/metainfo" "$ROOT/usr/share/doc/louvor-player"
install -m 755 louvor-player "$ROOT/usr/bin/louvor-player"
install -m 644 louvorplayer/*.py louvorplayer/bridge.js "$ROOT/usr/lib/louvor-player/louvorplayer/"
install -m 644 data/br.com.borgestecnologias.LouvorPlayer.desktop "$ROOT/usr/share/applications/"
install -m 644 data/br.com.borgestecnologias.LouvorPlayer.metainfo.xml "$ROOT/usr/share/metainfo/"
for s in 16 24 32 48 64 128 256 512; do
  install -D -m 644 "data/icons/$s.png" "$ROOT/usr/share/icons/hicolor/${s}x${s}/apps/br.com.borgestecnologias.LouvorPlayer.png"
done
install -m 644 README.md CHANGELOG.md "$ROOT/usr/share/doc/louvor-player/"

SIZE=$(du -sk "$ROOT/usr" | cut -f1)
cat > "$ROOT/DEBIAN/control" <<CTRL
Package: louvor-player
Version: ${VERSION}
Section: sound
Priority: optional
Architecture: amd64
Installed-Size: ${SIZE}
Depends: python3 (>= 3.10), python3-gi, gir1.2-gtk-4.0, gir1.2-adw-1, gir1.2-webkit-6.0, gstreamer1.0-plugins-base, gstreamer1.0-plugins-good, gstreamer1.0-libav | gstreamer1.0-plugins-ugly
Recommends: xdg-desktop-portal-gnome | xdg-desktop-portal-gtk
Maintainer: Borges Tecnologias <nao-responda@israelborges.com.br>
Homepage: https://play.israelborges.com.br
Description: Louvor Player para Ubuntu
 Tocador de louvores ligado ao servidor play.israelborges.com.br, com
 músicas offline, download do MP3, tempo de oração, Orar juntos, Modo Culto,
 Modo Carro, Administração e controles no painel de mídia do Ubuntu.
CTRL

cat > "$ROOT/DEBIAN/postinst" <<'POST'
#!/bin/sh
set -e
if [ "$1" = "configure" ]; then
  command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t /usr/share/icons/hicolor || true
  command -v update-desktop-database >/dev/null && update-desktop-database -q /usr/share/applications || true
fi
POST
cp "$ROOT/DEBIAN/postinst" "$ROOT/DEBIAN/postrm"
sed -i 's/if \[ "$1" = "configure" \]; then/if [ "$1" = "remove" ] || [ "$1" = "purge" ]; then/' "$ROOT/DEBIAN/postrm"
chmod 755 "$ROOT/DEBIAN/postinst" "$ROOT/DEBIAN/postrm"

find "$ROOT" -name __pycache__ -prune -exec rm -rf {} +
dpkg-deb --root-owner-group --build "$ROOT" "${PKG}.deb" >/dev/null
echo "Pacote criado: $(pwd)/${PKG}.deb ($(du -h "${PKG}.deb" | cut -f1))"
