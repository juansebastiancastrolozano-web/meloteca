"""
⚙️ MELOTECA CONFIG — Configuración persistente, cero hardcodeos.
XDG-based: ~/.config/meloteca/ para config, ~/.local/share/meloteca/ para datos,
~/.cache/meloteca/ para caché.

Uso:
    from core.config import get_config
    cfg = get_config()
    print(cfg.user_name)     # "Sebastián"
    print(cfg.music_dir)     # "/home/sebastian/mkadas/Música"
    print(cfg.data_dir)      # "/home/sebastian/.local/share/meloteca"
    print(cfg.cache_dir)     # "/home/sebastian/.cache/meloteca/covers"
"""

import os, json

# ─── Paths XDG ─────────────────────────────────────────────────
CONFIG_DIR = os.path.expanduser("~/.config/meloteca")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")
DATA_DIR = os.path.expanduser("~/.local/share/meloteca")
CACHE_DIR = os.path.expanduser("~/.cache/meloteca/covers")

# ─── Defaults ─────────────────────────────────────────────────
DEFAULTS = {
    "user": {
        "name": "",
    },
    "library": {
        "music_dir": "",           # vacío = sin configurar (dispara onboarding)
    },
    "downloads": {
        "quality": 27,             # 27 = 24-bit Hi-Res FLAC (Qobuz)
    }
}


class Config:
    """Singleton de configuración. Se carga del disco al instanciarse."""
    _instance = None

    def __init__(self):
        self._data = dict(DEFAULTS)  # copia superficial (suficiente para 2 niveles)
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE) as f:
                    loaded = json.load(f)
                # Merge superficial: solo pisa lo que existe en loaded
                for section in self._data:
                    if section in loaded:
                        self._data[section].update(loaded[section])
            except (json.JSONDecodeError, IOError):
                pass  # archivo corrupto → usar defaults

    # ─── Properties ───────────────────────────────────────

    @property
    def is_configured(self) -> bool:
        """¿Ya pasó el onboarding? (nombre + carpeta de música configurados)."""
        return bool(self._data["user"]["name"] and self._data["library"]["music_dir"])

    @property
    def user_name(self) -> str:
        return self._data["user"]["name"] or ""

    @property
    def music_dir(self) -> str:
        """Directorio de música, expandido (sin ~)."""
        raw = self._data["library"]["music_dir"]
        return os.path.expanduser(raw) if raw else ""

    @property
    def music_dir_raw(self) -> str:
        """Directorio de música tal como fue guardado (para mostrar en UI)."""
        return self._data["library"]["music_dir"] or ""

    @property
    def download_quality(self) -> int:
        return self._data["downloads"]["quality"]

    @property
    def data_dir(self) -> str:
        """Directorio de datos: library.json, playlog.json."""
        os.makedirs(DATA_DIR, exist_ok=True)
        return DATA_DIR

    @property
    def index_file(self) -> str:
        return os.path.join(self.data_dir, "library.json")

    @property
    def playlog_file(self) -> str:
        return os.path.join(self.data_dir, "playlog.json")

    @property
    def cache_dir(self) -> str:
        os.makedirs(CACHE_DIR, exist_ok=True)
        return CACHE_DIR

    @property
    def lock_file(self) -> str:
        return os.path.join(self.data_dir, "meloteca.lock")

    # ─── Methods ──────────────────────────────────────────

    def set_onboarding(self, name: str, music_dir: str):
        """Guarda la configuración inicial después del onboarding."""
        self._data["user"]["name"] = name
        self._data["library"]["music_dir"] = music_dir
        self.save()

    def save(self):
        """Persiste la configuración a disco."""
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(CONFIG_FILE, "w") as f:
            json.dump(self._data, f, indent=2, ensure_ascii=False)

    def reload(self):
        """Recarga desde disco (útil si se editó externamente)."""
        self.__init__()


def get_config() -> Config:
    """Devuelve la instancia singleton de Config."""
    if Config._instance is None:
        Config._instance = Config()
    return Config._instance
