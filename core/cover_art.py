"""
🖼️ MELOTECA COVER ART — Extracción, caché y descarga de portadas.
- Extrae de FLAC embebido
- Busca folder.jpg/cover.jpg en carpeta
- Cachea thumbnails redimensionados para UI rápida
- Fallback: descarga de Cover Art Archive (MusicBrainz)
- Fallback último: genera placeholder visual
"""
import os, io, hashlib, json
from pathlib import Path
from typing import Optional

from core.config import get_config

COVER_CACHE = get_config().cache_dir
THUMB_SIZE = (300, 300)   # tamaño de thumbnail cacheado
FULL_SIZE = (800, 800)    # tamaño de portada "grande"

def _cache_key(artist: str, album: str) -> str:
    raw = f"{artist.lower()}|{album.lower()}"
    return hashlib.md5(raw.encode()).hexdigest()

def get_cover_path(artist: str, album: str, album_path: str = "", 
                   flac_path: str = "") -> Optional[str]:
    """
    Devuelve la ruta a un thumbnail cacheado de la portada.
    Si no existe en caché, lo genera desde:
    1. Archivo cover.jpg/folder.jpg en album_path
    2. Imagen embebida en FLAC
    3. Cualquier jpg/png en la carpeta
    4. Descarga de Cover Art Archive
    5. None (la UI usará placeholder)
    """
    key = _cache_key(artist, album)
    cached = os.path.join(COVER_CACHE, f"{key}.jpg")
    
    # Si ya existe en caché, devolverlo
    if os.path.exists(cached) and os.path.getsize(cached) > 0:
        return cached
    
    os.makedirs(COVER_CACHE, exist_ok=True)
    
    # 1. Buscar en carpeta
    if album_path and os.path.isdir(album_path):
        for name in ['cover.jpg', 'folder.jpg', 'Cover.jpg', 'Folder.jpg',
                      'front.jpg', 'Front.jpg', 'cover.png', 'folder.png']:
            fp = os.path.join(album_path, name)
            if os.path.exists(fp):
                _resize_and_cache(fp, cached)
                return cached
        # Cualquier jpg/png
        for f in sorted(os.listdir(album_path)):
            if f.lower().endswith(('.jpg', '.jpeg', '.png')):
                _resize_and_cache(os.path.join(album_path, f), cached)
                return cached
    
    # 2. Extraer de FLAC embebido
    if flac_path and os.path.exists(flac_path):
        extracted = _extract_embedded(flac_path, cached)
        if extracted:
            return extracted
    
    # Si tenemos album_path, buscar el primer FLAC
    if album_path and os.path.isdir(album_path):
        for f in sorted(os.listdir(album_path)):
            if f.lower().endswith('.flac'):
                fp = os.path.join(album_path, f)
                extracted = _extract_embedded(fp, cached)
                if extracted:
                    return extracted
                break
    
    # 3. Descargar de Cover Art Archive (MusicBrainz)
    downloaded = _download_cover(artist, album, cached)
    if downloaded:
        return downloaded
    
    return None

def get_cover_full(artist: str, album: str, album_path: str = "",
                   flac_path: str = "") -> Optional[str]:
    """Como get_cover_path pero devuelve imagen a tamaño completo (800px)."""
    key = _cache_key(artist, album)
    full_cached = os.path.join(COVER_CACHE, f"{key}_full.jpg")
    
    if os.path.exists(full_cached) and os.path.getsize(full_cached) > 0:
        return full_cached
    
    # Primero intentamos conseguir la fuente original
    source = None
    if album_path and os.path.isdir(album_path):
        for name in ['cover.jpg', 'folder.jpg', 'Cover.jpg', 'Folder.jpg', 'front.jpg']:
            fp = os.path.join(album_path, name)
            if os.path.exists(fp):
                source = fp
                break
        if not source:
            for f in sorted(os.listdir(album_path)):
                if f.lower().endswith(('.jpg', '.jpeg', '.png')):
                    source = os.path.join(album_path, f)
                    break
    
    if source:
        _resize_and_cache(source, full_cached, FULL_SIZE)
        return full_cached
    
    # Fallback al thumbnail
    thumb = get_cover_path(artist, album, album_path, flac_path)
    return thumb

def _resize_and_cache(src_path: str, dst_path: str, size=THUMB_SIZE):
    """Redimensiona imagen y guarda en caché."""
    try:
        from PIL import Image
        img = Image.open(src_path)
        img = img.convert('RGB')
        img.thumbnail(size, Image.LANCZOS)
        img.save(dst_path, 'JPEG', quality=85)
    except Exception:
        # Si falla PIL, copiar directamente
        try:
            import shutil
            shutil.copy2(src_path, dst_path)
        except: pass

def _extract_embedded(flac_path: str, dst_path: str) -> Optional[str]:
    """Extrae portada embebida de un FLAC."""
    try:
        from mutagen.flac import FLAC
        from PIL import Image
        audio = FLAC(flac_path)
        if audio.pictures and len(audio.pictures) > 0:
            pic = audio.pictures[0]
            img = Image.open(io.BytesIO(pic.data))
            img = img.convert('RGB')
            img.thumbnail(THUMB_SIZE, Image.LANCZOS)
            img.save(dst_path, 'JPEG', quality=85)
            # También guardar en la carpeta del álbum
            album_dir = os.path.dirname(flac_path)
            cover_dst = os.path.join(album_dir, 'cover.jpg')
            if not os.path.exists(cover_dst):
                try:
                    img_full = Image.open(io.BytesIO(pic.data))
                    img_full.save(cover_dst, 'JPEG', quality=90)
                except: pass
            return dst_path
    except Exception:
        pass
    return None

def _download_cover(artist: str, album: str, dst_path: str) -> Optional[str]:
    """Intenta descargar portada de Cover Art Archive."""
    try:
        import urllib.request
        import urllib.parse
        
        # Cover Art Archive API (parte de MusicBrainz)
        # Primero buscar release MBID
        query = urllib.parse.quote(f"{artist} {album}")
        url = f"https://musicbrainz.org/ws/2/release/?query={query}&fmt=json&limit=1"
        
        req = urllib.request.Request(url, headers={'User-Agent': 'Meloteca/2.0'})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read())
        
        releases = data.get('releases', [])
        if not releases:
            return None
        
        mbid = releases[0]['id']
        cover_url = f"https://coverartarchive.org/release/{mbid}/front"
        
        req2 = urllib.request.Request(cover_url, headers={'User-Agent': 'Meloteca/2.0'})
        with urllib.request.urlopen(req2, timeout=10) as resp:
            img_data = resp.read()
        
        from PIL import Image
        img = Image.open(io.BytesIO(img_data))
        img = img.convert('RGB')
        img.thumbnail(THUMB_SIZE, Image.LANCZOS)
        img.save(dst_path, 'JPEG', quality=85)
        return dst_path
        
    except Exception:
        return None

def clear_cache():
    """Limpia el caché de portadas."""
    import shutil
    if os.path.isdir(COVER_CACHE):
        shutil.rmtree(COVER_CACHE)
        os.makedirs(COVER_CACHE, exist_ok=True)

def cache_stats() -> dict:
    """Estadísticas del caché."""
    if not os.path.isdir(COVER_CACHE):
        return {'files': 0, 'size': 0}
    files = os.listdir(COVER_CACHE)
    size = sum(os.path.getsize(os.path.join(COVER_CACHE, f)) for f in files)
    sfmt = _get_size_fmt()
    return {'files': len(files), 'size': sfmt(size)}

# size_fmt importado desde library si se necesita
def _get_size_fmt():
    try:
        from .library import size_fmt
        return size_fmt
    except ImportError:
        from meloteca.core.library import size_fmt
        return size_fmt
