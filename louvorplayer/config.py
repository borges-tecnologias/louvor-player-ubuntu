"""Configurações do Louvor Player para Ubuntu (servidor, janela, zoom) e pastas usadas."""

import json
import os
from urllib.parse import urlparse

from gi.repository import GLib

APP_ID = "br.com.borgestecnologias.LouvorPlayer"
APP_NAME = "Louvor Player"
VERSION = "1.0.7"
DEFAULT_SERVER = "https://play.israelborges.com.br"

CONFIG_DIR = os.path.join(GLib.get_user_config_dir(), "louvor-player")
DATA_DIR = os.path.join(GLib.get_user_data_dir(), "louvor-player")
CACHE_DIR = os.path.join(GLib.get_user_cache_dir(), "louvor-player")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")


def downloads_dir() -> str:
    """Pasta onde ficam os MP3 baixados: ~/Downloads/Louvor Player (ou o nome traduzido da pasta)."""
    base = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD) or os.path.expanduser("~/Downloads")
    return os.path.join(base, APP_NAME)


def normalize_server(text: str) -> str:
    """Aceita 'play.exemplo.com', 'https://play.exemplo.com/' ou '.../index.php' e devolve 'https://play.exemplo.com'."""
    s = (text or "").strip().rstrip("/")
    if not s:
        return DEFAULT_SERVER
    if not s.startswith(("http://", "https://")):
        s = "https://" + s
    for suffix in ("/index.php", "/api.php"):
        if s.endswith(suffix):
            s = s[: -len(suffix)]
    return s.rstrip("/")


def host_of(url: str) -> str:
    return (urlparse(url).hostname or "").lower()


class Config:
    def __init__(self):
        self.data = {
            "server": DEFAULT_SERVER,
            "width": 1200,
            "height": 800,
            "maximized": False,
            "zoom": 1.0,
            # O que o X da janela faz: "ask" (pergunta), "minimize" (barra de tarefas) ou "close" (sai).
            "close_action": "ask",
        }
        try:
            with open(CONFIG_FILE, encoding="utf-8") as f:
                self.data.update(json.load(f))
        except (OSError, ValueError):
            pass

    def __getitem__(self, key):
        return self.data[key]

    def __setitem__(self, key, value):
        self.data[key] = value

    def save(self):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        tmp = CONFIG_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2, ensure_ascii=False)
        os.replace(tmp, CONFIG_FILE)
