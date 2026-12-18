# Changelog — Louvor Player para Ubuntu

Todas as mudanças importantes do Louvor Player para Ubuntu ficam registradas aqui.

## 1.0.7 — 18/12/2026

Primeira versão do Louvor Player para Ubuntu, com a mesma numeração do servidor.

### Aplicativo
- Aplicativo do Louvor Player para o Ubuntu, instalado pelo pacote `LouvorPlayer_1.0.7_amd64.deb`, com ícone no menu
  de aplicativos.
- Ligado ao servidor **play.israelborges.com.br**, que pode ser trocado em **Menu → Trocar servidor**.
- Traz todas as funções do player: Início, Buscar (também dentro das letras), Biblioteca, playlists, favoritas,
  **Oração** (tempo de oração, metas, sequência e Orar juntos), Modo Culto, Modo Carro, letras, Compartilhar trecho da
  letra, Enviar músicas, Importar do YouTube, editar música e capa, Opções e **Administração**.
- As novidades do servidor chegam sozinhas ao app, sem instalar uma versão nova.

### Músicas offline e downloads
- **Manter offline**, **Salvar favoritas** e **Salvar toda a biblioteca** guardam as músicas e as letras no computador,
  para ouvir sem internet. O app abre mesmo sem conexão.
- As músicas offline ficam em `~/.local/share/louvor-player`, protegidas dos programas de limpeza de cache.
- **Baixar MP3** salva o arquivo em `~/Downloads/Louvor Player/` com o nome "Artista - Título.mp3", com aviso e botão
  **Abrir pasta**. Um arquivo com o mesmo nome nunca é substituído: o novo ganha "(2)".

### Integração com o Ubuntu
- Ao minimizar ou clicar no **X**, o Louvor Player vai para a barra de tarefas e a música continua tocando. Na
  primeira vez, o app pergunta **"Fechar ou minimizar para a barra de tarefas?"**, com a opção **"Não exibir
  novamente esta mensagem"**. A escolha pode ser mudada em **Menu → Ao clicar no X** (Perguntar, Minimizar para a
  barra de tarefas ou Fechar o app). **Ctrl+Q** sai de vez.
- Nome, artista e capa aparecem no painel de mídia do Ubuntu e na tela de bloqueio. Tocar, pausar, próxima e
  anterior funcionam pelo painel e pelas teclas de mídia do teclado.
- O título da janela mostra a música que está tocando.
- Tela cheia com **F11** (ideal para o Modo Culto), zoom com **Ctrl +**, **Ctrl −** e **Ctrl 0**, recarregar com
  **Ctrl+R**, voltar com **Alt+←** e pasta de downloads com **Ctrl+J**.
- Links externos (YouTube, Google, WhatsApp) abrem no navegador do sistema.
- Aviso de "sem internet" e tela **Sem conexão** com **Tentar de novo**.
- Menu com **Limpar dados do app**, **Atalhos de teclado** e **Sobre**.

### Correções
- Ao fechar o **Compartilhar trecho** da letra, a tela ficava escura, o app travava e a música continuava tocando
  mesmo com o player fechado. O cartão da letra agora é desenhado sem a placa de vídeo, o que evita o travamento com
  placas NVIDIA.
- Se a página parar de responder, aparece o aviso **"A página parou de responder"** com o botão **Recarregar**.
- Fechar a janela com a página travada agora encerra o app e a música de vez.
- Ao sair do app, a parte que toca a música é encerrada junto, sem ficar tocando escondida.
