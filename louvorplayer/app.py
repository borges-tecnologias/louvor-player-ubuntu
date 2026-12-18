"""Louvor Player para Ubuntu.

Janela GTK 4 / libadwaita que abre o Louvor Player do servidor (play.israelborges.com.br) com o WebKitGTK,
e acrescenta o que é do computador: downloads na pasta Downloads, música tocando com a janela fechada,
controles no painel de mídia do Ubuntu (MPRIS), tela cheia, atalhos, zoom e troca de servidor.
Todas as funções do player (offline, Oração, Modo Culto, Administração...) vêm do próprio site.
"""

import json
import os
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("WebKit", "6.0")

from gi.repository import Adw, Gdk, Gio, GLib, Gtk, WebKit  # noqa: E402

from .config import (APP_ID, APP_NAME, DATA_DIR, DEFAULT_SERVER, VERSION, Config,  # noqa: E402
                     downloads_dir, host_of, normalize_server)

HERE = os.path.dirname(os.path.abspath(__file__))
ZOOM_STEPS = [0.67, 0.75, 0.8, 0.9, 1.0, 1.1, 1.25, 1.5, 1.75, 2.0]


def unique_path(folder: str, name: str) -> str:
    """'Artista - Título.mp3' → se já existir, 'Artista - Título (2).mp3'."""
    name = "".join("_" if c in '\\/:*?"<>|' else c for c in name).strip() or "arquivo"
    base, ext = os.path.splitext(name)
    path = os.path.join(folder, name)
    n = 2
    while os.path.exists(path):
        path = os.path.join(folder, f"{base} ({n}){ext}")
        n += 1
    return path


class Window(Adw.ApplicationWindow):
    def __init__(self, app: "LouvorApp"):
        super().__init__(application=app, title=APP_NAME)
        self.app = app
        self.cfg = app.cfg
        self.playing = False
        self.pending_names = []
        self.set_default_size(self.cfg["width"], self.cfg["height"])
        if self.cfg["maximized"]:
            self.maximize()
        self.set_icon_name(APP_ID)

        # --- Navegador interno -------------------------------------------------------
        os.makedirs(DATA_DIR, exist_ok=True)
        # As músicas salvas para ouvir offline ficam no "cache" do WebKit (Cache Storage). Por isso ele fica na
        # pasta de dados (~/.local/share), e não em ~/.cache, que programas de limpeza costumam apagar.
        self.session = WebKit.NetworkSession.new(os.path.join(DATA_DIR, "web"), os.path.join(DATA_DIR, "cache"))
        if os.environ.get("LOUVOR_PLAYER_TEST_OFFLINE"):
            # Teste: simula falta de internet desviando a conexão para um endereço que não responde.
            self.session.set_proxy_settings(WebKit.NetworkProxyMode.CUSTOM,
                                            WebKit.NetworkProxySettings.new("http://127.0.0.1:9", None))
        self.session.get_cookie_manager().set_persistent_storage(
            os.path.join(DATA_DIR, "cookies.sqlite"), WebKit.CookiePersistentStorage.SQLITE)
        self.session.connect("download-started", self.on_download)

        settings = WebKit.Settings(
            enable_media=True,
            enable_mediasource=True,
            enable_webaudio=True,
            enable_html5_local_storage=True,
            enable_developer_extras="--debug" in sys.argv,
            enable_back_forward_navigation_gestures=True,
            media_playback_requires_user_gesture=False,
            javascript_can_access_clipboard=True,
            # O cartão "Compartilhar trecho" desenha num canvas grande. Com aceleração por GPU,
            # o driver NVIDIA pode travar a página (tela escura, CPU a 100%). Desenhar na CPU é
            # rápido o bastante para um canvas 2D e evita o problema; o resto continua acelerado.
            enable_2d_canvas_acceleration=False,
        )
        settings.set_user_agent_with_application_details("LouvorPlayerDesktop", VERSION)

        ucm = WebKit.UserContentManager()
        with open(os.path.join(HERE, "bridge.js"), encoding="utf-8") as f:
            ucm.add_script(WebKit.UserScript.new(
                f.read(), WebKit.UserContentInjectedFrames.TOP_FRAME,
                WebKit.UserScriptInjectionTime.START, None, None))
        ucm.register_script_message_handler("louvor", None)
        ucm.connect("script-message-received::louvor", self.on_page_message)

        self.view = WebKit.WebView(
            network_session=self.session,
            settings=settings,
            user_content_manager=ucm,
            website_policies=WebKit.WebsitePolicies(autoplay=WebKit.AutoplayPolicy.ALLOW),
        )
        self.view.set_vexpand(True)
        self.view.set_zoom_level(self.cfg["zoom"])
        self.view.connect("decide-policy", self.on_decide_policy)
        self.view.connect("permission-request", self.on_permission)
        self.view.connect("load-failed", self.on_load_failed)
        self.view.connect("load-changed", self.on_load_changed)
        self.view.connect("notify::title", self.update_title)
        self.view.connect("web-process-terminated", self.on_crash)
        self.view.connect("notify::is-web-process-responsive", lambda *_: self.check_frozen())
        # Pulso: a cada 3 s pergunta algo simples à página; sem resposta em 6 s = travada.
        self.ping_sent = 0
        self.frozen_toast = None
        GLib.timeout_add_seconds(3, self.heartbeat)

        # --- Barra superior ------------------------------------------------------------
        header = Adw.HeaderBar()
        self.title_widget = Adw.WindowTitle(title=APP_NAME, subtitle="")
        header.set_title_widget(self.title_widget)

        back = Gtk.Button(icon_name="go-previous-symbolic", tooltip_text="Voltar (Alt+←)")
        back.set_action_name("win.back")
        header.pack_start(back)
        reload_btn = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text="Recarregar (Ctrl+R)")
        reload_btn.set_action_name("win.reload")
        header.pack_start(reload_btn)

        menu = Gio.Menu()
        sec1 = Gio.Menu()
        sec1.append("Tela cheia", "win.fullscreen")
        sec1.append("Aumentar zoom", "win.zoom-in")
        sec1.append("Diminuir zoom", "win.zoom-out")
        sec1.append("Zoom normal", "win.zoom-reset")
        menu.append_section(None, sec1)
        sec2 = Gio.Menu()
        close_menu = Gio.Menu()
        for label, value in (("Perguntar", "ask"), ("Minimizar para a barra de tarefas", "minimize"),
                             ("Fechar o app", "close")):
            item = Gio.MenuItem.new(label, None)
            item.set_action_and_target_value("win.close-action", GLib.Variant.new_string(value))
            close_menu.append_item(item)
        sec2.append_submenu("Ao clicar no X", close_menu)
        sec2.append("Abrir pasta de downloads", "win.open-downloads")
        sec2.append("Trocar servidor…", "win.server")
        sec2.append("Limpar dados do app…", "win.clear-data")
        menu.append_section(None, sec2)
        sec3 = Gio.Menu()
        sec3.append("Atalhos de teclado", "win.shortcuts")
        sec3.append("Sobre o Louvor Player", "app.about")
        sec3.append("Sair", "app.quit")
        menu.append_section(None, sec3)
        menu_btn = Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, tooltip_text="Menu")
        header.pack_end(menu_btn)

        # --- Avisos e tela de "sem conexão" -------------------------------------------
        self.banner = Adw.Banner(title="Sem internet: tocando as músicas salvas no computador.")
        self.toasts = Adw.ToastOverlay()

        self.offline_page = Adw.StatusPage(
            icon_name="network-offline-symbolic",
            title="Sem conexão com o servidor",
            description="Verifique a internet. As músicas salvas para ouvir offline continuam disponíveis "
                        "depois que o player abrir uma vez com internet.",
        )
        retry = Gtk.Button(label="Tentar de novo", halign=Gtk.Align.CENTER, css_classes=["pill", "suggested-action"])
        retry.connect("clicked", lambda *_: self.load_home())
        self.offline_page.set_child(retry)

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.stack.add_named(self.view, "web")
        self.stack.add_named(self.offline_page, "offline")
        self.toasts.set_child(self.stack)

        self.toolbar = Adw.ToolbarView()
        self.toolbar.add_top_bar(header)
        self.toolbar.add_top_bar(self.banner)
        self.toolbar.set_content(self.toasts)
        self.set_content(self.toolbar)

        self.setup_actions()
        self.connect("close-request", self.on_close_request)
        self.connect("notify::fullscreened", self.on_fullscreen_changed)

        self.monitor = Gio.NetworkMonitor.get_default()
        self.monitor.connect("network-changed", self.on_network_changed)
        self.on_network_changed(self.monitor, self.monitor.get_network_available())

        self.load_home()

    # --- Navegação ---------------------------------------------------------------------

    @property
    def server(self) -> str:
        return normalize_server(self.cfg["server"])

    def load_home(self):
        self.stack.set_visible_child_name("web")
        self.view.load_uri(self.server + "/")

    def on_decide_policy(self, view, decision, kind):
        if kind in (WebKit.PolicyDecisionType.NAVIGATION_ACTION, WebKit.PolicyDecisionType.NEW_WINDOW_ACTION):
            action = decision.get_navigation_action()
            uri = action.get_request().get_uri() or ""
            if uri.startswith(("http://", "https://")) and host_of(uri) != host_of(self.server):
                # Links de fora (YouTube, Google, WhatsApp...) abrem no navegador do sistema.
                Gtk.UriLauncher.new(uri).launch(self, None, None, None)
                decision.ignore()
                return True
            if kind == WebKit.PolicyDecisionType.NEW_WINDOW_ACTION:
                decision.ignore()
                view.load_uri(uri)
                return True
            if uri.startswith(("mailto:", "tel:", "whatsapp:")):
                Gtk.UriLauncher.new(uri).launch(self, None, None, None)
                decision.ignore()
                return True
        elif kind == WebKit.PolicyDecisionType.RESPONSE:
            if not decision.is_mime_type_supported():
                decision.download()
                return True
        return False

    def on_permission(self, view, request):
        allowed = (WebKit.NotificationPermissionRequest, WebKit.ClipboardPermissionRequest)
        if isinstance(request, allowed):
            request.allow()
        else:
            request.deny()
        return True

    def on_load_failed(self, view, event, uri, error):
        if error.matches(WebKit.NetworkError.quark(), WebKit.NetworkError.CANCELLED) or \
                error.matches(WebKit.PolicyError.quark(), WebKit.PolicyError.FRAME_LOAD_INTERRUPTED_BY_POLICY_CHANGE):
            return False
        if host_of(uri) == host_of(self.server):
            self.stack.set_visible_child_name("offline")
            return True
        return False

    def on_load_changed(self, view, event):
        if event == WebKit.LoadEvent.COMMITTED:
            self.stack.set_visible_child_name("web")

    def on_crash(self, view, reason):
        if self.app.quitting:
            return
        self.toast("A página parou de responder e foi recarregada.")
        GLib.timeout_add(500, lambda: (self.load_home(), False)[1])

    def heartbeat(self):
        now = GLib.get_monotonic_time()
        if self.ping_sent:
            self.check_frozen()
        else:
            self.ping_sent = now
            self.view.call_async_javascript_function("return 1;", -1, None, None, None, None, self.on_pong)
        return True

    def on_pong(self, view, res):
        try:
            view.call_async_javascript_function_finish(res)
        except GLib.Error:
            pass  # página recarregada ou processo encerrado: conta como resposta
        self.ping_sent = 0
        self.check_frozen()

    def is_frozen(self) -> bool:
        late = self.ping_sent and GLib.get_monotonic_time() - self.ping_sent > 6_000_000
        return bool(late) or not self.view.get_is_web_process_responsive()

    def check_frozen(self):
        """Mostra (ou tira) o aviso de página travada com o botão Recarregar."""
        if self.is_frozen():
            if not self.frozen_toast:
                t = Adw.Toast(title="A página parou de responder.", timeout=0)
                t.set_button_label("Recarregar")
                t.set_action_name("win.force-reload")
                t.connect("dismissed", lambda *_: setattr(self, "frozen_toast", None))
                self.frozen_toast = t
                self.toasts.add_toast(t)
        elif self.frozen_toast:
            self.frozen_toast.dismiss()

    def force_reload(self):
        # Encerra o processo travado; "web-process-terminated" recarrega a página.
        self.view.terminate_web_process()

    def update_title(self, *_):
        if self.playing and self.now_title:
            self.title_widget.set_subtitle(self.now_title)
        else:
            self.title_widget.set_subtitle("")

    now_title = ""
    pending_names: list = []

    def on_page_message(self, ucm, value):
        try:
            msg = json.loads(value.to_string())
        except (ValueError, AttributeError):
            return
        if msg.get("type") == "download-name":
            self.pending_names.append((GLib.get_monotonic_time(), str(msg.get("name") or "")))
            return
        if msg.get("type") == "state":
            self.playing = bool(msg.get("playing"))
            title = msg.get("title") or ""
            artist = msg.get("artist") or ""
            self.now_title = f"{title} — {artist}" if title and artist else title
            self.update_title()
            self.set_title(f"{self.now_title} · {APP_NAME}" if self.playing and self.now_title else APP_NAME)

    def on_network_changed(self, monitor, available):
        self.banner.set_revealed(not available)
        if available and self.stack.get_visible_child_name() == "offline":
            self.load_home()

    # --- Downloads -----------------------------------------------------------------------

    def on_download(self, session, download):
        download.set_allow_overwrite(False)
        state = {"failed": False, "path": None}

        def decide(dl, suggested):
            folder = downloads_dir()
            os.makedirs(folder, exist_ok=True)
            # Nome escolhido pelo site no clique (até 30 s antes); senão, o sugerido pelo servidor.
            now = GLib.get_monotonic_time()
            name = None
            while self.pending_names:
                t, n = self.pending_names.pop(0)
                if now - t < 30_000_000 and n:
                    name = n
                    break
            name = name or suggested or "musica.mp3"
            state["path"] = unique_path(folder, name)
            dl.set_destination(state["path"])
            return True

        def failed(dl, error):
            state["failed"] = True
            if not error.matches(WebKit.DownloadError.quark(), WebKit.DownloadError.CANCELLED_BY_USER):
                self.toast(f"Não foi possível baixar: {error.message}")

        def finished(dl):
            if state["failed"] or not state["path"]:
                return
            name = os.path.basename(state["path"])
            self.toast(f"“{name}” salvo em Downloads/{APP_NAME}.", "Abrir pasta", "win.open-downloads")

        download.connect("decide-destination", decide)
        download.connect("failed", failed)
        download.connect("finished", finished)

    # --- Ações e atalhos -------------------------------------------------------------------

    def add_action_cb(self, name, cb, accels=()):
        act = Gio.SimpleAction.new(name, None)
        act.connect("activate", lambda *_: cb())
        self.add_action(act)
        if accels:
            self.app.set_accels_for_action(f"win.{name}", list(accels))

    def setup_actions(self):
        self.add_action_cb("back", lambda: self.view.go_back() if self.view.can_go_back() else None, ["<Alt>Left"])
        self.add_action_cb("reload", self.view.reload, ["<Control>r", "F5"])
        self.add_action_cb("force-reload", self.force_reload)
        choice = self.cfg["close_action"] if self.cfg["close_action"] in ("ask", "minimize", "close") else "ask"
        self.close_action = Gio.SimpleAction.new_stateful(
            "close-action", GLib.VariantType.new("s"), GLib.Variant.new_string(choice))
        self.close_action.connect("change-state", lambda act, v: self.set_close_choice(v.get_string()))
        self.add_action(self.close_action)
        self.add_action_cb("fullscreen", self.toggle_fullscreen, ["F11"])
        self.add_action_cb("zoom-in", lambda: self.zoom(+1), ["<Control>plus", "<Control>equal", "<Control>KP_Add"])
        self.add_action_cb("zoom-out", lambda: self.zoom(-1), ["<Control>minus", "<Control>KP_Subtract"])
        self.add_action_cb("zoom-reset", lambda: self.zoom(0), ["<Control>0"])
        self.add_action_cb("open-downloads", self.open_downloads, ["<Control>j"])
        self.add_action_cb("server", self.ask_server)
        self.add_action_cb("clear-data", self.ask_clear_data)
        self.add_action_cb("shortcuts", self.show_shortcuts, ["<Control>question", "F1"])
        # Esc sai da tela cheia; fora dela a tecla vai para a página (fecha menus e o Modo Culto do site).
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.on_key)
        self.add_controller(keys)

    def on_key(self, ctrl, keyval, keycode, state):
        if keyval == Gdk.KEY_Escape and self.is_fullscreen():
            self.unfullscreen()
            return True
        return False

    def toggle_fullscreen(self):
        self.unfullscreen() if self.is_fullscreen() else self.fullscreen()

    def on_fullscreen_changed(self, *_):
        self.toolbar.set_reveal_top_bars(not self.is_fullscreen())

    def zoom(self, direction):
        cur = self.view.get_zoom_level()
        if direction == 0:
            new = 1.0
        elif direction > 0:
            new = next((z for z in ZOOM_STEPS if z > cur + 0.001), ZOOM_STEPS[-1])
        else:
            new = next((z for z in reversed(ZOOM_STEPS) if z < cur - 0.001), ZOOM_STEPS[0])
        self.view.set_zoom_level(new)
        self.cfg["zoom"] = new
        self.cfg.save()
        self.toast(f"Zoom: {round(new * 100)}%")

    def open_downloads(self):
        folder = downloads_dir()
        os.makedirs(folder, exist_ok=True)
        Gtk.FileLauncher.new(Gio.File.new_for_path(folder)).launch(self, None, None, None)

    def ask_server(self):
        dialog = Adw.AlertDialog(heading="Trocar servidor",
                                 body=f"Endereço do Louvor Player. O padrão é {host_of(DEFAULT_SERVER)}.")
        entry = Gtk.Entry(text=self.server.removeprefix("https://"), activates_default=True)
        dialog.set_extra_child(entry)
        dialog.add_response("cancel", "Cancelar")
        dialog.add_response("default", "Usar o padrão")
        dialog.add_response("ok", "Salvar")
        dialog.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("ok")

        def on_response(d, response):
            if response == "cancel":
                return
            self.cfg["server"] = DEFAULT_SERVER if response == "default" else normalize_server(entry.get_text())
            self.cfg.save()
            self.load_home()
            self.toast(f"Servidor: {host_of(self.server)}")

        dialog.connect("response", on_response)
        dialog.present(self)

    def ask_clear_data(self):
        dialog = Adw.AlertDialog(
            heading="Limpar dados do app?",
            body="Você sairá da conta e as músicas salvas para ouvir offline serão apagadas deste computador. "
                 "Os MP3 da pasta Downloads não são apagados.")
        dialog.add_response("cancel", "Cancelar")
        dialog.add_response("clear", "Limpar")
        dialog.set_response_appearance("clear", Adw.ResponseAppearance.DESTRUCTIVE)

        def on_response(d, response):
            if response != "clear":
                return
            mgr = self.session.get_website_data_manager()

            def done(m, res):
                try:
                    m.clear_finish(res)
                except GLib.Error:
                    pass
                self.load_home()
                self.toast("Dados do app apagados.")

            mgr.clear(WebKit.WebsiteDataTypes.ALL, 0, None, done)

        dialog.connect("response", on_response)
        dialog.present(self)

    def show_shortcuts(self):
        rows = [
            ("Tela cheia (bom para o Modo Culto)", "F11"),
            ("Recarregar", "Ctrl+R"),
            ("Voltar", "Alt+←"),
            ("Aumentar / diminuir / normal zoom", "Ctrl+ +  /  Ctrl+ −  /  Ctrl+0"),
            ("Abrir pasta de downloads", "Ctrl+J"),
            ("Tocar / pausar, próxima, anterior", "Teclas de mídia do teclado"),
            ("Sair de vez (para a música)", "Ctrl+Q"),
        ]
        dialog = Adw.AlertDialog(heading="Atalhos de teclado")
        box = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
        for label, keys in rows:
            row = Adw.ActionRow(title=label)
            row.add_suffix(Gtk.Label(label=keys, css_classes=["dim-label"]))
            box.append(row)
        dialog.set_extra_child(box)
        dialog.add_response("ok", "Fechar")
        dialog.present(self)

    def toast(self, text, button=None, action=None):
        t = Adw.Toast(title=text, timeout=4)
        if button:
            t.set_button_label(button)
            t.set_action_name(action)
        self.toasts.add_toast(t)

    # --- Fechar a janela -------------------------------------------------------------------

    def save_geometry(self):
        self.cfg["maximized"] = self.is_maximized()
        if not self.is_maximized() and not self.is_fullscreen():
            w, h = self.get_default_size()
            self.cfg["width"], self.cfg["height"] = w, h
        self.cfg.save()

    def on_close_request(self, *_):
        self.save_geometry()
        if self.is_frozen():
            # Página travada: não dá para controlar a música, então fechar encerra tudo.
            self.app.on_quit()
            return True
        if self.app.quitting:
            return False
        choice = self.cfg["close_action"]
        if choice == "minimize":
            self.minimize()
        elif choice == "close":
            self.app.on_quit()
        else:
            self.ask_close()
        return True

    def set_close_choice(self, choice):
        self.cfg["close_action"] = choice
        self.cfg.save()
        self.close_action.set_state(GLib.Variant.new_string(choice))

    def ask_close(self):
        """Primeira vez no X: pergunta se fecha ou minimiza para a barra de tarefas."""
        if getattr(self, "close_dialog", None):
            return
        d = Adw.AlertDialog(
            heading="Fechar ou minimizar para a barra de tarefas?",
            body="Minimizando, o Louvor Player fica na barra de tarefas e a música continua tocando. "
                 "Fechando, o app e a música param.\n\nVocê pode mudar isso depois em Menu → Ao clicar no X.")
        d.add_response("cancel", "Cancelar")
        d.add_response("close", "Fechar")
        d.add_response("minimize", "Minimizar")
        d.set_response_appearance("minimize", Adw.ResponseAppearance.SUGGESTED)
        d.set_default_response("minimize")
        d.set_close_response("cancel")
        check = Gtk.CheckButton(label="Não exibir novamente esta mensagem", halign=Gtk.Align.CENTER)
        d.set_extra_child(check)

        def on_response(_d, response):
            self.close_dialog = None
            if response not in ("close", "minimize"):
                return
            if check.get_active():
                self.set_close_choice(response)
            if response == "minimize":
                self.minimize()
            else:
                self.app.on_quit()

        d.connect("response", on_response)
        d.close_check = check
        self.close_dialog = d
        d.present(self)

    def bring_back(self):
        self.set_visible(True)
        self.present()  # também tira da barra de tarefas se estiver minimizada


class LouvorApp(Adw.Application):
    def __init__(self):
        # No modo de teste usa outro nome no D-Bus para rodar junto com o app instalado aberto.
        app_id = APP_ID + ".Teste" if os.environ.get("LOUVOR_PLAYER_TEST") else APP_ID
        super().__init__(application_id=app_id, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        GLib.set_application_name(APP_NAME)
        GLib.set_prgname(APP_ID)  # o painel de mídia do Ubuntu usa para achar o ícone do app
        self.cfg = Config()
        self.win = None
        self.quitting = False

    def do_startup(self):
        Adw.Application.do_startup(self)
        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
        for name, cb, accels in (("quit", self.on_quit, ["<Control>q"]), ("about", self.on_about, [])):
            act = Gio.SimpleAction.new(name, None)
            act.connect("activate", lambda *_a, f=cb: f())
            self.add_action(act)
            if accels:
                self.set_accels_for_action(f"app.{name}", accels)
        self.setup_test_hooks()

    def setup_test_hooks(self):
        """Só com LOUVOR_PLAYER_TEST=<pasta>: ações por D-Bus para testes automáticos (print da janela e JS)."""
        out = os.environ.get("LOUVOR_PLAYER_TEST")
        if not out:
            return
        os.makedirs(out, exist_ok=True)

        def snapshot(_a, param):
            win = self.win
            paintable = Gtk.WidgetPaintable.new(win)
            snap = Gtk.Snapshot()
            paintable.snapshot(snap, win.get_width(), win.get_height())
            node = snap.to_node()
            if node is None:
                # Janela minimizada ou escondida: não há o que desenhar.
                print(f"test-snapshot: nada para desenhar (visível={win.get_visible()}, "
                      f"minimizada={win.is_suspended()})", file=sys.stderr, flush=True)
                return
            tex = win.get_native().get_renderer().render_texture(node, None)
            tex.save_to_png(os.path.join(out, param.get_string() + ".png"))

        def evaluate(_a, param):
            name, code = param.get_string().split("|", 1)

            def done(view, res):
                try:
                    val = view.call_async_javascript_function_finish(res)
                    text = val.to_json(2) if val is not None else "null"
                except GLib.Error as e:
                    text = "ERRO: " + e.message
                with open(os.path.join(out, name + ".txt"), "w", encoding="utf-8") as f:
                    f.write(text or "")

            self.win.view.call_async_javascript_function("return await (" + code + ");", -1, None, None, None, None, done)

        def close(_a, _param):
            self.win.close()

        def respond(_a, param):
            # "minimize|1": escolhe a resposta na pergunta do X (1 = marca "Não exibir novamente").
            answer, never = (param.get_string().split("|") + ["0"])[:2]
            d = getattr(self.win, "close_dialog", None)
            if d:
                d.close_check.set_active(never == "1")
                d.emit("response", answer)
                d.force_close()

        def state(_a, _param):
            w = self.win
            with open(os.path.join(out, "estado.txt"), "w", encoding="utf-8") as f:
                f.write(f"visivel={w.get_visible()} minimizada={w.is_suspended()} "
                        f"escolha={self.cfg['close_action']} pergunta={bool(getattr(w, 'close_dialog', None))}")

        for name, cb in (("test-snapshot", snapshot), ("test-eval", evaluate), ("test-close", close),
                         ("test-respond", respond), ("test-state", state)):
            act = Gio.SimpleAction.new(name, GLib.VariantType.new("s"))
            act.connect("activate", cb)
            self.add_action(act)

    def do_activate(self):
        if self.win is None:
            self.win = Window(self)
            self.win.present()
        else:
            self.win.bring_back()

    def on_quit(self):
        self.quitting = True
        if self.win:
            self.win.save_geometry()
            # Encerra o processo da página junto: se ele estiver travado, não fica órfão tocando.
            self.win.view.terminate_web_process()
            self.win.destroy()
        self.quit()

    def on_about(self):
        about = Adw.AboutDialog(
            application_name=APP_NAME,
            application_icon=APP_ID,
            version=VERSION,
            developer_name="Borges Tecnologias",
            copyright="© 2026 Borges Tecnologias",
            website=normalize_server(self.cfg["server"]),
            comments="Tocador de louvores para Ubuntu, ligado ao servidor do Louvor Player: "
                     "músicas offline, download do MP3, tempo de oração, Modo Culto e muito mais.",
        )
        about.present(self.win)


def main():
    app = LouvorApp()
    return app.run([a for a in sys.argv if a != "--debug"])
