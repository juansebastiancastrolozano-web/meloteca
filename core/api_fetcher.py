"""
🌐 MELOTECA API FETCHER — Last.fm + MusicBrainz para similitud social/colaborativa.
Cachea todo en disco. Sin API key, solo usa el índice acústico.
"""
import os, json, time, hashlib
from typing import Optional

CACHE_DIR = os.path.expanduser("~/.local/share/meloteca/recommender")
LASTFM_CACHE = os.path.join(CACHE_DIR, "lastfm_similar.json")

# Configurable via env var
LASTFM_API_KEY = os.environ.get("MELOTECA_LASTFM_KEY", "")

class APIFetcher:
    def __init__(self, api_key: str = ""):
        os.makedirs(CACHE_DIR, exist_ok=True)
        self.api_key = api_key or LASTFM_API_KEY
        self._lastfm_cache: dict[str, list] = {}
        self._load_cache()
    
    @property
    def lastfm_available(self) -> bool:
        return bool(self.api_key)
    
    def _load_cache(self):
        if os.path.exists(LASTFM_CACHE):
            try:
                with open(LASTFM_CACHE) as f:
                    self._lastfm_cache = json.load(f)
            except: pass
    
    def _save_cache(self):
        with open(LASTFM_CACHE, 'w') as f:
            json.dump(self._lastfm_cache, f, ensure_ascii=False)
    
    # ─── LAST.FM ──────────────────────────────────────────
    
    def get_similar_artists(self, artist: str, limit: int = 20) -> list[dict]:
        """Artistas similares según Last.fm. Cachea resultados."""
        key = artist.lower().strip()
        if key in self._lastfm_cache:
            return self._lastfm_cache[key][:limit]
        
        if not self.api_key:
            return []
        
        try:
            import urllib.request, urllib.parse
            params = urllib.parse.urlencode({
                'method': 'artist.getSimilar',
                'artist': artist,
                'api_key': self.api_key,
                'format': 'json',
                'limit': str(limit),
                'autocorrect': '1',
            })
            url = f"https://ws.audioscrobbler.com/2.0/?{params}"
            req = urllib.request.Request(url, headers={'User-Agent': 'Meloteca/3.0'})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read())
            
            artists = []
            for a in data.get('similarartists', {}).get('artist', []):
                artists.append({
                    'name': a['name'],
                    'match': float(a.get('match', 0)),
                    'mbid': a.get('mbid', ''),
                })
            
            self._lastfm_cache[key] = artists
            self._save_cache()
            time.sleep(0.25)  # Rate limit
            return artists[:limit]
        except Exception as e:
            print(f"⚠️ Last.fm error for '{artist}': {e}")
            return []
    
    def get_similar_artists_batch(self, artists: list[str]):
        """Consulta varios artistas en lote. Útil para indexado inicial."""
        for i, artist in enumerate(artists):
            if artist.lower().strip() not in self._lastfm_cache:
                self.get_similar_artists(artist)
                if (i + 1) % 10 == 0:
                    print(f"  Last.fm: {i+1}/{len(artists)} artistas...")
        self._save_cache()
    
    def artist_similarity_score(self, artist_a: str, artist_b: str) -> float:
        """Score de similitud entre dos artistas (0-1)."""
        similar = self.get_similar_artists(artist_a)
        for a in similar:
            if a['name'].lower() == artist_b.lower():
                return a['match']
        return 0.0

# Singleton
_fetcher: Optional[APIFetcher] = None

def get_fetcher(api_key: str = "") -> APIFetcher:
    global _fetcher
    if _fetcher is None:
        _fetcher = APIFetcher(api_key)
    return _fetcher
