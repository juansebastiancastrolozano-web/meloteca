"""
💾 MELOTECA USERDATA — Favoritos, ratings, listas personalizadas.
Persiste en ~/.local/share/meloteca/userdata.json
Clave de álbum: "artista_normalizado|album_normalizado"

Uso:
    from core.userdata import get_userdata
    ud = get_userdata()
    ud.toggle_favorite(album)       # True = favorito, False = no
    ud.is_favorite(album)           # True/False
    ud.set_rating(album, 4)         # 1-5 estrellas
    ud.get_rating(album)            # 0-5
    ud.create_list("Para viajar")   # crea lista vacía
    ud.add_to_list("Para viajar", album)
    ud.remove_from_list("Para viajar", album)
    ud.get_list("Para viajar")      # [album_keys]
    ud.all_lists                    # {"nombre": [keys]}
"""

import os, json, re
from typing import Optional

from core.config import get_config

USERDATA_FILE = None  # se inicializa lazy


def _get_path() -> str:
    global USERDATA_FILE
    if USERDATA_FILE is None:
        cfg = get_config()
        USERDATA_FILE = os.path.join(cfg.data_dir, "userdata.json")
    return USERDATA_FILE


def _normalize(text: str) -> str:
    """Normaliza texto para keys: sin tildes, minúsculas, sin puntuación."""
    if not text:
        return ""
    reps = {'á':'a','é':'e','í':'i','ó':'o','ú':'u','à':'a','è':'e','ì':'i',
            'ò':'o','ù':'u','ä':'a','ë':'e','ï':'i','ö':'o','ü':'u','ñ':'n','ç':'c'}
    for k, v in reps.items():
        text = text.lower().replace(k, v)
    return re.sub(r'[^\w\s]', '', text).strip()


def album_key(artist: str, album: str) -> str:
    """Genera la clave canónica para un álbum."""
    return f"{_normalize(artist)}|{_normalize(album)}"


class UserData:
    """Singleton. Datos de usuario: favoritos, ratings, listas."""
    _instance = None

    def __init__(self):
        self._favorites: set = set()
        self._ratings: dict[str, int] = {}      # key → 1-5
        self._lists: dict[str, list] = {}       # nombre → [keys]
        self._load()

    def _load(self):
        path = _get_path()
        if os.path.exists(path):
            try:
                with open(path) as f:
                    data = json.load(f)
                self._favorites = set(data.get("favorites", []))
                self._ratings = data.get("ratings", {})
                self._lists = data.get("lists", {})
            except (json.JSONDecodeError, IOError):
                pass

    def save(self):
        path = _get_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            json.dump({
                "favorites": sorted(self._favorites),
                "ratings": self._ratings,
                "lists": self._lists,
            }, f, indent=2, ensure_ascii=False)

    # ─── FAVORITOS ────────────────────────────────────────

    def is_favorite(self, artist: str = "", album: str = "", key: str = "") -> bool:
        """¿Es favorito? Acepta key o artista+album."""
        if not key:
            key = album_key(artist, album)
        return key in self._favorites

    def toggle_favorite(self, artist: str = "", album: str = "", key: str = "") -> bool:
        """Alterna favorito. Devuelve el nuevo estado (True = favorito)."""
        if not key:
            key = album_key(artist, album)
        if key in self._favorites:
            self._favorites.discard(key)
            self.save()
            return False
        else:
            self._favorites.add(key)
            self.save()
            return True

    def get_favorites(self) -> list[str]:
        """Devuelve todas las keys de favoritos."""
        return sorted(self._favorites)

    @property
    def favorite_count(self) -> int:
        return len(self._favorites)

    # ─── RATINGS ──────────────────────────────────────────

    def set_rating(self, artist: str = "", album: str = "", key: str = "", stars: int = 0):
        """Asigna rating 0-5. 0 = sin rating."""
        if not key:
            key = album_key(artist, album)
        if stars <= 0 or stars > 5:
            self._ratings.pop(key, None)
        else:
            self._ratings[key] = min(5, max(1, stars))
        self.save()

    def get_rating(self, artist: str = "", album: str = "", key: str = "") -> int:
        """Devuelve rating 0-5."""
        if not key:
            key = album_key(artist, album)
        return self._ratings.get(key, 0)

    def get_top_rated(self, limit: int = 20) -> list[tuple[str, int]]:
        """Devuelve los álbumes mejor puntuados [(key, stars), ...]."""
        return sorted(self._ratings.items(), key=lambda x: x[1], reverse=True)[:limit]

    @property
    def rated_count(self) -> int:
        return len(self._ratings)

    # ─── LISTAS ───────────────────────────────────────────

    def create_list(self, name: str):
        """Crea una lista vacía."""
        if name not in self._lists:
            self._lists[name] = []
            self.save()

    def delete_list(self, name: str):
        """Elimina una lista."""
        self._lists.pop(name, None)
        self.save()

    def rename_list(self, old_name: str, new_name: str):
        """Renombra una lista."""
        if old_name in self._lists and new_name not in self._lists:
            self._lists[new_name] = self._lists.pop(old_name)
            self.save()

    def add_to_list(self, list_name: str, artist: str = "", album: str = "", key: str = ""):
        """Agrega un álbum a una lista."""
        if not key:
            key = album_key(artist, album)
        if list_name in self._lists and key not in self._lists[list_name]:
            self._lists[list_name].append(key)
            self.save()

    def remove_from_list(self, list_name: str, artist: str = "", album: str = "", key: str = ""):
        """Quita un álbum de una lista."""
        if not key:
            key = album_key(artist, album)
        if list_name in self._lists and key in self._lists[list_name]:
            self._lists[list_name].remove(key)
            self.save()

    def get_list(self, name: str) -> list[str]:
        """Devuelve las keys de una lista."""
        return self._lists.get(name, [])

    def is_in_list(self, list_name: str, artist: str = "", album: str = "", key: str = "") -> bool:
        """¿Está el álbum en esta lista?"""
        if not key:
            key = album_key(artist, album)
        return key in self._lists.get(list_name, [])

    @property
    def all_lists(self) -> dict[str, list]:
        return dict(self._lists)

    @property
    def list_names(self) -> list[str]:
        return sorted(self._lists.keys())


def get_userdata() -> UserData:
    """Singleton de UserData."""
    if UserData._instance is None:
        UserData._instance = UserData()
    return UserData._instance
