# Louvor Player para Ubuntu

Aplicativo do **Louvor Player** para o Ubuntu (GNOME), ligado ao servidor
**https://play.israelborges.com.br**. Créditos: **Borges Tecnologias**.

- Pacote: `LouvorPlayer_1.0.7_amd64.deb` (nome do pacote no sistema: `louvor-player`)
- Versão: **1.0.7**, a mesma do servidor
- Feito para Ubuntu 24.04 ou mais novo (testado no Ubuntu 26.04)

## Como funciona

O app é uma janela nativa do Ubuntu (GTK 4 + libadwaita). Dentro dela fica a interface do próprio Louvor Player,
aberta do servidor com o WebKitGTK. Por isso o app tem **todas as funções do site** e recebe as novidades sozinho,
sempre que o servidor é atualizado. Não é preciso gerar um app novo a cada versão do site.

Por cima da interface do site, o app acrescenta o que é do computador:

| Recurso | Como fica no Ubuntu |
|---|---|
| **Músicas offline** | "Manter offline", "Salvar favoritas" e "Salvar toda a biblioteca" guardam as músicas (e as letras) no computador. Elas tocam sem internet, e o app abre mesmo sem conexão. |
| **Baixar MP3** | O arquivo vai para `~/Downloads/Louvor Player/` com o nome "Artista - Título.mp3". Aparece um aviso com o botão **Abrir pasta**. |
| **Minimizar para a barra de tarefas** | Minimizar ou clicar no **X** deixa o app na barra de tarefas, e a música continua. Na primeira vez o app pergunta "Fechar ou minimizar para a barra de tarefas?", com "Não exibir novamente esta mensagem". Para mudar depois: **Menu → Ao clicar no X**. **Ctrl+Q** sai de vez. |
| **Painel de mídia e teclas de mídia** | Nome, artista e capa aparecem no painel do relógio do Ubuntu e na tela de bloqueio. Tocar, pausar, próxima e anterior funcionam pelo painel e pelas teclas de mídia do teclado (MPRIS). |
| **Tela cheia** | **F11** (bom para o Modo Culto em projetor ou TV). **Esc** sai da tela cheia. |
| **Zoom** | Ctrl + / Ctrl − / Ctrl 0, lembrado para a próxima vez. |
| **Links externos** | YouTube, Google, WhatsApp etc. abrem no navegador do sistema. |
| **Sem internet** | Faixa avisando que está sem internet. Se o player nunca foi aberto com internet, aparece a tela "Sem conexão" com **Tentar de novo**. |
| **Menu (⋮)** | Tela cheia, zoom, Abrir pasta de downloads, **Trocar servidor**, **Limpar dados do app**, Atalhos de teclado, Sobre e Sair. |

Todas as demais funções vêm do player:
- Início com versículo do dia, Buscar (também dentro das letras), Biblioteca, playlists e favoritas;
- **Oração**: tempo de oração, metas, sequência e **Orar juntos**;
- **Modo Culto**, Modo Carro, letras e **Compartilhar trecho da letra** (a imagem também vai para Downloads/Louvor Player);
- Enviar músicas, Importar do YouTube, editar música e capa;
- Opções: tema de cor, equalizador, igualar volume, pular silêncio, transição suave e Diagnóstico;
- **Administração** completa para administradores.

## Instalar e desinstalar

```bash
sudo apt install ./LouvorPlayer_1.0.7_amd64.deb   # instala (e as dependências, se faltar alguma)
sudo apt remove louvor-player                     # desinstala
```

Depois de instalado, o Louvor Player aparece no menu de aplicativos. Pelo terminal, o comando é `louvor-player`.

Dependências (já vêm no Ubuntu com GNOME): `python3-gi`, `gir1.2-gtk-4.0`, `gir1.2-adw-1`, `gir1.2-webkit-6.0`
e os plugins do GStreamer para tocar MP3.

## Onde ficam os dados

| O quê | Pasta |
|---|---|
| Login, músicas offline, letras e o cache do player | `~/.local/share/louvor-player/` |
| Configurações (servidor, tamanho da janela, zoom) | `~/.config/louvor-player/config.json` |
| MP3 e imagens baixados | `~/Downloads/Louvor Player/` |

As músicas offline ficam em `~/.local/share` de propósito, e não em `~/.cache`. Programas de limpeza costumam apagar
o `~/.cache`, e isso apagaria as músicas salvas. "Limpar dados do app" (no menu) sai da conta e apaga as músicas
offline, mas não mexe na pasta Downloads.

## Estrutura do projeto

```
louvor-player              comando que inicia o app (instalado em /usr/bin)
louvorplayer/
  app.py                   janela, navegador interno, downloads, menu, atalhos, fechar com música tocando
  bridge.js                ponte com a página: estado de reprodução e nome dos downloads
  config.py                versão, servidor padrão, pastas e configurações
data/                      atalho do menu (.desktop), dados da loja (metainfo) e ícones
packaging/build-deb.sh     gera o pacote .deb
```

## Rodar sem instalar e gerar o pacote

```bash
./louvor-player                 # roda direto da pasta do projeto
./louvor-player --debug         # com o inspetor da página (botão direito → Inspecionar elemento)
packaging/build-deb.sh          # gera LouvorPlayer_<versão>_amd64.deb nesta pasta
```

Para lançar uma versão nova:
1. Mude `VERSION` em `louvorplayer/config.py` e a versão em `data/...metainfo.xml`.
2. Escreva no `CHANGELOG.md`.
3. Rode `packaging/build-deb.sh`.

O e-mail do campo "Maintainer" do pacote (`nao-responda@israelborges.com.br`) é só um marcador; troque em
`packaging/build-deb.sh` se quiser.

### Testes automáticos (desenvolvimento)

Com `LOUVOR_PLAYER_TEST=<pasta>`, o app usa o nome `br.com.borgestecnologias.LouvorPlayer.Teste` no D-Bus (pode rodar
junto com o app instalado aberto) e publica as ações `test-snapshot` (salva a imagem da janela), `test-eval` (roda
JavaScript na página e grava o resultado), `test-close` (clica no X), `test-respond` (responde à pergunta do X, por
exemplo `minimize|1`) e `test-state` (grava se a janela está minimizada e a escolha do X). Para não misturar com os
seus dados, rode com `XDG_DATA_HOME`, `XDG_CONFIG_HOME` e `XDG_CACHE_HOME` apontando para uma pasta temporária.
`LOUVOR_PLAYER_TEST_OFFLINE=1` simula falta de internet, só para o app. Sem essas variáveis, nada disso existe.

## Limites conhecidos

- O WebKitGTK tem um limite de espaço por site para as músicas offline, e o app não consegue mudá-lo. Nos testes
  foram salvas algumas músicas. Se ao salvar a biblioteca inteira alguma música não for salva, salve só as
  favoritas ou as playlists que mais usa.
- No painel de mídia do Ubuntu, o player aparece com o nome "Louvor Player", mas pode aparecer sem o ícone do app.
- Em computadores com placa NVIDIA, o WebKitGTK pode travar ao desenhar imagens grandes com a placa de vídeo. Por
  isso o cartão **Compartilhar trecho** é desenhado pelo processador. Se a página travar por outro motivo, o app mostra
  **"A página parou de responder"** com o botão **Recarregar**, e fechar a janela encerra tudo.
# louvor-player-ubuntu
