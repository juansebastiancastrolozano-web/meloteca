"""
📚 MELOTECA LIBRARY v2 — Índice con paths reales, metadatos completos, búsqueda.
Cada álbum guarda su ruta real en disco. Búsqueda por género, artista, década, texto.
"""
import os, json, re, time
from datetime import datetime
from pathlib import Path
from collections import defaultdict
from typing import Optional
from dataclasses import dataclass, field, asdict

from core.config import get_config

def normalize(text: str) -> str:
    if not text: return ""
    reps = {'á':'a','é':'e','í':'i','ó':'o','ú':'u','à':'a','è':'e','ì':'i',
            'ò':'o','ù':'u','ä':'a','ë':'e','ï':'i','ö':'o','ü':'u','ñ':'n','ç':'c'}
    for k,v in reps.items(): text = text.lower().replace(k,v)
    return re.sub(r'[^\w\s]', '', text).strip()

def size_fmt(n: int) -> str:
    for u in ['B','KB','MB','GB']:
        if n < 1024: return f"{n:.0f}{u}"
        n /= 1024
    return f"{n:.1f}GB"

def fmt_duration(secs: int) -> str:
    m, s = divmod(secs, 60)
    return f"{m}:{s:02d}"

# ─── DATASTRUCTURES ─────────────────────────────────────────────

@dataclass
class Track:
    path: str
    title: str
    artist: str
    album: str
    duration: int = 0
    track_number: int = 0
    size: int = 0
    genre: str = ""
    year: int = 0

@dataclass 
class Album:
    artist: str
    album: str
    path: str = ""          # RUTA REAL en disco
    year: int = 0
    decade: str = ""
    genre: str = ""
    genres: list = field(default_factory=list)
    track_count: int = 0
    duration: int = 0       # segundos totales
    size: int = 0
    size_fmt: str = ""
    quality: str = ""       # "16-bit/44.1kHz", "24-bit/96kHz"
    tracks: list = field(default_factory=list)  # [{title, duration, track_number, path}]
    has_cover: bool = False
    cover_path: str = ""    # ruta al jpg/png de portada

# ─── LIBRARY ────────────────────────────────────────────────────

class Library:
    def __init__(self, music_dir: str = ""):
        cfg = get_config()
        self.music_dir = music_dir or cfg.music_dir
        self.index_file = cfg.index_file
        self.playlog_file = cfg.playlog_file
        
        self.albums: dict[str, Album] = {}   # key → Album
        self._artists: dict[str, list] = {}   # artist → [album_keys]
        self._genres: dict[str, list] = {}    # genre → [album_keys]
        self._decades: dict[str, list] = {}   # decade → [album_keys]
        self._loaded = False
        self._load()
    
    # ─── PERSISTENCIA ─────────────────────────────────────
    
    def _load(self):
        if os.path.exists(self.index_file):
            try:
                with open(self.index_file) as f:
                    data = json.load(f)
                self.albums = {}
                for key, ad in data.get('albums', {}).items():
                    alb = Album(
                        artist=ad.get('artist', ''),
                        album=ad.get('album', ''),
                        path=ad.get('path', ''),
                        year=ad.get('year', 0),
                        decade=ad.get('decade', ''),
                        genre=ad.get('genre', ''),
                        genres=ad.get('genres', []),
                        track_count=ad.get('track_count', 0),
                        duration=ad.get('duration', 0),
                        size=ad.get('size', 0),
                        size_fmt=ad.get('size_fmt', ''),
                        quality=ad.get('quality', ''),
                        tracks=ad.get('tracks', []),
                        has_cover=ad.get('has_cover', False),
                        cover_path=ad.get('cover_path', ''),
                    )
                    self.albums[key] = alb
                self._rebuild_indices()
                self._loaded = True
            except Exception as e:
                print(f"⚠️ Error cargando índice: {e}")
                self.albums = {}
    
    def save(self):
        os.makedirs(os.path.dirname(self.index_file), exist_ok=True)
        data = {
            'albums': {k: asdict(a) for k, a in self.albums.items()},
            'updated': datetime.now().isoformat(),
            'stats': self.stats()
        }
        with open(self.index_file, 'w') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def _rebuild_indices(self):
        self._artists = defaultdict(list)
        self._genres = defaultdict(list)
        self._decades = defaultdict(list)
        for key, alb in self.albums.items():
            self._artists[normalize(alb.artist)].append(key)
            for g in alb.genres or [alb.genre]:
                if g: self._genres[normalize(g)].append(key)
            if alb.decade: self._decades[alb.decade].append(key)
        self._loaded = True
    
    # ─── BUILD ─────────────────────────────────────────────
    
    def build(self, progress_cb=None) -> tuple[int, int]:
        """Indexa toda la biblioteca desde cero con paths reales."""
        try:
            from mutagen.flac import FLAC
        except ImportError:
            print("❌ mutagen no instalado. pip install mutagen")
            return 0, 0
        
        self.albums = {}
        albums_raw = defaultdict(lambda: {
            'tracks': [], 'size': 0, 'genres': set(), 'year': None,
            'path': '', 'qualities': [], 'total_duration': 0
        })
        
        # Primera pasada: recolectar todos los FLACs
        flac_count = 0
        for root, dirs, files in os.walk(self.music_dir):
            for f in files:
                if not f.lower().endswith('.flac'): continue
                path = os.path.join(root, f)
                flac_count += 1
                try:
                    audio = FLAC(path)
                    artist = (audio.get('artist') or audio.get('albumartist') or ['Unknown'])[0]
                    album = (audio.get('album') or ['Unknown'])[0]
                    title = (audio.get('title') or [f.replace('.flac','')])[0]
                    genre = (audio.get('genre') or [''])[0]
                    date_str = (audio.get('date') or audio.get('year') or [''])[0]
                    
                    duration = int(audio.info.length) if audio.info else 0
                    size = os.path.getsize(path)
                    
                    # Sample rate y bits
                    sr = audio.info.sample_rate
                    bits = audio.info.bits_per_sample
                    quality = f"{bits}-bit/{sr/1000:.1f}kHz" if bits and sr else ""
                    
                    # Track number
                    tn = 0
                    tn_str = (audio.get('tracknumber') or ['0'])[0]
                    try: tn = int(tn_str.split('/')[0])
                    except: pass
                    
                    # Year
                    year = 0
                    if date_str:
                        try: year = int(str(date_str).strip()[:4])
                        except: pass
                    if year and (year < 1900 or year > 2030): year = 0
                    
                    # Key: artista|album (sin año)
                    key = f"{normalize(artist)}|{normalize(album)}"
                    
                    alb = albums_raw[key]
                    alb['artist'] = artist
                    alb['album'] = album
                    alb['path'] = root  # path de la carpeta
                    alb['size'] += size
                    alb['total_duration'] += duration
                    if genre: alb['genres'].add(genre)
                    if not alb['year'] and year: alb['year'] = year
                    if quality: alb['qualities'].append(quality)
                    
                    alb['tracks'].append({
                        'path': path, 'title': title,
                        'duration': duration, 'track_number': tn,
                        'size': size
                    })
                    
                except Exception as e:
                    continue
        
        # Segunda pasada: crear álbumes y detectar portadas
        for key, raw in albums_raw.items():
            if len(raw['tracks']) == 0: continue
            
            # Ordenar tracks por número
            raw['tracks'].sort(key=lambda t: t['track_number'])
            
            # Calcular decade
            year = raw['year'] or 0
            decade = f"{(year//10)*10}s" if year else ""
            
            # Calidad más común
            quality = ""
            if raw['qualities']:
                from collections import Counter
                quality = Counter(raw['qualities']).most_common(1)[0][0]
            
            # Detectar portada
            cover_path = self._find_cover(raw['path'], raw['tracks'])
            
            # Lista de géneros
            genre_list = sorted(raw['genres'])
            main_genre = genre_list[0] if genre_list else ""
            
            alb = Album(
                artist=raw['artist'],
                album=raw['album'],
                path=raw['path'],
                year=year,
                decade=decade,
                genre=main_genre,
                genres=genre_list,
                track_count=len(raw['tracks']),
                duration=raw['total_duration'],
                size=raw['size'],
                size_fmt=size_fmt(raw['size']),
                quality=quality,
                tracks=raw['tracks'],
                has_cover=bool(cover_path),
                cover_path=cover_path,
            )
            self.albums[key] = alb
        
        self._rebuild_indices()
        self.save()
        return len(self.albums), sum(a.track_count for a in self.albums.values())
    
    def _find_cover(self, album_dir: str, tracks: list) -> str:
        """Busca portada: 1. folder/cover.jpg 2. embedded FLAC 3. cualquier jpg/png"""
        if not os.path.isdir(album_dir):
            return ""
        
        # 1. Archivos de portada estándar
        for name in ['cover.jpg', 'folder.jpg', 'Cover.jpg', 'Folder.jpg',
                      'front.jpg', 'Front.jpg', 'cover.png', 'folder.png']:
            path = os.path.join(album_dir, name)
            if os.path.exists(path):
                return path
        
        # 2. Cualquier jpg/png
        for f in sorted(os.listdir(album_dir)):
            if f.lower().endswith(('.jpg', '.jpeg', '.png')):
                return os.path.join(album_dir, f)
        
        # 3. Extraer de FLAC embedded
        for t in tracks[:1]:
            try:
                from mutagen.flac import FLAC
                audio = FLAC(t['path'])
                if audio.pictures and len(audio.pictures) > 0:
                    import io
                    from PIL import Image
                    pic = audio.pictures[0]
                    img = Image.open(io.BytesIO(pic.data))
                    cover_path = os.path.join(album_dir, 'cover.jpg')
                    img.save(cover_path, 'JPEG', quality=90)
                    return cover_path
            except: pass
        
        return ""
    
    # ─── QUERIES ───────────────────────────────────────────
    
    def search(self, query: str) -> list[Album]:
        """Busca álbumes por texto (artista, álbum, género)."""
        q = normalize(query)
        if not q:
            return sorted(self.albums.values(), key=lambda a: a.artist.lower())
        results = []
        for alb in self.albums.values():
            if (q in normalize(alb.artist) or q in normalize(alb.album) or
                q in (normalize(alb.genre) or '') or
                any(q in normalize(g) for g in alb.genres)):
                results.append(alb)
        return sorted(results, key=lambda a: a.artist.lower())
    
    def by_genre(self, genre: str) -> list[Album]:
        keys = self._genres.get(normalize(genre), [])
        return sorted([self.albums[k] for k in keys if k in self.albums],
                     key=lambda a: a.artist.lower())
    
    def by_artist(self, artist: str) -> list[Album]:
        keys = self._artists.get(normalize(artist), [])
        return sorted([self.albums[k] for k in keys if k in self.albums],
                     key=lambda a: a.year or 0)
    
    def by_decade(self, decade: str) -> list[Album]:
        keys = self._decades.get(decade, [])
        return sorted([self.albums[k] for k in keys if k in self.albums],
                     key=lambda a: a.artist.lower())
    
    def artist_discography(self, artist: str) -> dict:
        """Devuelve info del artista + todos sus álbumes."""
        albums = self.by_artist(artist)
        if not albums: return {}
        total_tracks = sum(a.track_count for a in albums)
        total_size = sum(a.size for a in albums)
        genres = set()
        for a in albums:
            for g in a.genres or [a.genre]:
                if g: genres.add(g)
        return {
            'artist': albums[0].artist,
            'album_count': len(albums),
            'track_count': total_tracks,
            'size': size_fmt(total_size),
            'genres': sorted(genres),
            'albums': albums,
        }
    
    def album_info(self, artist: str, album: str) -> Optional[Album]:
        key = f"{normalize(artist)}|{normalize(album)}"
        return self.albums.get(key)
    
    def find_album_by_path(self, artist: str, album: str) -> Optional[str]:
        """Busca la carpeta real de un álbum en disco."""
        artist_dir = os.path.join(self.music_dir, artist)
        if not os.path.isdir(artist_dir):
            # Intentar encontrar el artista con normalización
            for d in os.listdir(self.music_dir):
                if normalize(d) == normalize(artist):
                    artist_dir = os.path.join(self.music_dir, d)
                    break
            else:
                return None
        
        for d in os.listdir(artist_dir):
            full = os.path.join(artist_dir, d)
            if os.path.isdir(full) and normalize(album) in normalize(d):
                return full
        return None
    
    # ─── STATS ─────────────────────────────────────────────
    
    def stats(self) -> dict:
        genre_counts = defaultdict(int)
        decade_counts = defaultdict(int)
        artist_counts = defaultdict(int)
        total_size = 0
        for alb in self.albums.values():
            for g in alb.genres or [alb.genre]:
                if g: genre_counts[g] += 1
            if alb.decade: decade_counts[alb.decade] += 1
            artist_counts[alb.artist] += 1
            total_size += alb.size
        return {
            'albums': len(self.albums),
            'tracks': sum(a.track_count for a in self.albums.values()),
            'artists': len(artist_counts),
            'size': size_fmt(total_size),
            'duration': sum(a.duration for a in self.albums.values()),
            'genres': dict(sorted(genre_counts.items(), key=lambda x: x[1], reverse=True)),
            'decades': dict(sorted(decade_counts.items())),
            'top_artists': dict(sorted(artist_counts.items(), key=lambda x: x[1], reverse=True)[:15]),
        }
    
    @property
    def all_genres(self) -> list[tuple[str, int]]:
        """Lista de géneros con conteo, ordenados por popularidad."""
        return sorted(self.stats()['genres'].items(), key=lambda x: x[1], reverse=True)
    
    @property
    def all_artists_sorted(self) -> list[tuple[str, int]]:
        """TODOS los artistas con conteo de álbumes, normalizados sin duplicados."""
        from collections import defaultdict
        groups = defaultdict(lambda: {'count': 0, 'names': []})
        for a in self.albums.values():
            key = normalize(a.artist)
            groups[key]['count'] += 1
            if a.artist not in groups[key]['names']:
                groups[key]['names'].append(a.artist)
        # Usar el nombre mas comun de cada grupo
        result = []
        for key, data in groups.items():
            best_name = max(data['names'], key=lambda n: len([a for a in self.albums.values() if a.artist == n]))
            result.append((best_name, data['count']))
        return sorted(result, key=lambda x: x[0].lower())
    
    @property
    def all_artists(self) -> list[tuple[str, int]]:
        """Lista de artistas con conteo de álbumes."""
        return sorted(self.stats()['top_artists'].items(), key=lambda x: x[1], reverse=True)
    
    # ─── PLAY LOG ───────────────────────────────────────────
    
    def _load_playlog(self) -> dict:
        if os.path.exists(self.playlog_file):
            with open(self.playlog_file) as f:
                return json.load(f)
        return {}
    
    def mark_played(self, artist: str, album: str):
        playlog = self._load_playlog()
        playlog[f"{artist}|{album}"] = datetime.now().timestamp()
        os.makedirs(os.path.dirname(self.playlog_file), exist_ok=True)
        with open(self.playlog_file, 'w') as f:
            json.dump(playlog, f)
    
    def not_played_since(self, days: int = 30) -> list[Album]:
        playlog = self._load_playlog()
        now = datetime.now().timestamp()
        threshold = now - (days * 86400)
        unplayed = []
        for alb in self.albums.values():
            key = f"{alb.artist}|{alb.album}"
            last = playlog.get(key, 0)
            if last < threshold:
                unplayed.append(alb)
        return sorted(unplayed, key=lambda a: a.artist.lower())
    
    def recently_played(self, limit: int = 10) -> list[Album]:
        playlog = self._load_playlog()
        sorted_plays = sorted(playlog.items(), key=lambda x: x[1], reverse=True)[:limit]
        results = []
        for key, ts in sorted_plays:
            if key in self.albums:
                results.append(self.albums[key])
        return results


# ─── CLI ─────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    lib = Library()
    
    if len(sys.argv) < 2:
        print("Uso: python3 -m meloteca.core.library [build|stats|search|genres|artist <name>]")
        sys.exit(1)
    
    cmd = sys.argv[1]
    
    if cmd == "build":
        albums, tracks = lib.build()
        print(f"✅ Indexados {albums} álbumes, {tracks} tracks")
    
    elif cmd == "stats":
        s = lib.stats()
        print(f"📀 {s['tracks']} tracks | 💿 {s['albums']} álbumes | 🎤 {s['artists']} artistas | 💾 {s['size']}")
        h = s['duration'] // 3600
        m = (s['duration'] % 3600) // 60
        print(f"⏱️  {h}h {m}m de música")
        print(f"\n🎵 Top Géneros:")
        for g, n in list(s['genres'].items())[:15]:
            print(f"   {g}: {n}")
        print(f"\n📅 Décadas:")
        for d, n in s['decades'].items():
            print(f"   {d}: {n}")
    
    elif cmd == "search":
        q = sys.argv[2] if len(sys.argv) > 2 else ""
        for alb in lib.search(q):
            cov = "🖼️" if alb.has_cover else "📀"
            print(f"   {cov} {alb.artist} — {alb.album} ({alb.year}) | {alb.genre} | {alb.size_fmt} | {alb.quality}")
    
    elif cmd == "genres":
        for genre, count in lib.all_genres:
            print(f"   {genre}: {count} álbumes")
    
    elif cmd == "artist":
        name = sys.argv[2] if len(sys.argv) > 2 else ""
        disco = lib.artist_discography(name)
        if disco:
            print(f"🎤 {disco['artist']}: {disco['album_count']} álbumes, {disco['track_count']} tracks, {disco['size']}")
            for a in disco['albums']:
                print(f"   💿 {a.album} ({a.year}) — {a.track_count} tracks — {a.size_fmt}")
        else:
            print(f"Artista '{name}' no encontrado.")
    
    else:
        print(f"Comando no reconocido: {cmd}")

