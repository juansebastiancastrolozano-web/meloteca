#!/usr/bin/env python3
"""
📥 DL WORKER v3 — Basado en qobuz-dl-clean.py (el que funciono).
API directa de Qobuz, track por track, sin CLI.
"""
import requests, time, os, sys, hashlib, json, logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(message)s', datefmt='%H:%M:%S')
log = logging.getLogger()

import os as _os
TOKEN = _os.environ.get("QOBUZ_TOKEN", "")
APP_ID = _os.environ.get("QOBUZ_APP_ID", "")
if not TOKEN or not APP_ID:
    log.error("Set QOBUZ_TOKEN and QOBUZ_APP_ID environment variables")
    sys.exit(1)
OUT = os.path.expanduser("~/mkadas/Música")
STATE_FILE = os.path.expanduser("~/meloteca/data/dl_state.json")
BASE = "https://www.qobuz.com/api.json/0.2"

s = requests.Session()
s.headers.update({"X-App-Id": APP_ID, "X-User-Auth-Token": TOKEN,
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:130.0) Gecko/20100101 Firefox/130.0"})

def api(path, **params):
    r = s.get(f"{BASE}/{path}", params=params)
    if r.status_code != 200:
        log.error(f"API {path}: {r.status_code}")
        return None
    return r.json()

# Get secret
sys.path.insert(0, os.path.expanduser("~/.local/share/qobuz-dl"))
from qobuz_dl.bundle import Bundle
SECRETS = [v for v in Bundle().get_secrets().values() if v]
SECRET = None
for sec in SECRETS:
    unix = time.time()
    sig = f"trackgetFileUrlformat_id6intentstreamtrack_id5966783{unix}{sec}"
    r = s.get(f"{BASE}/track/getFileUrl", params={
        "request_ts": unix, "request_sig": hashlib.md5(sig.encode("utf-8")).hexdigest(),
        "track_id": 5966783, "format_id": 6, "intent": "stream"
    })
    if r.status_code == 200:
        SECRET = sec; break
if not SECRET:
    log.error("No valid secret"); sys.exit(1)
log.info(f"🔑 Secret OK")

_id_cache = set()

def load_state():
    try:
        with open(STATE_FILE) as f: return json.load(f)
    except: return {"queue": [], "current": None, "history": []}

def save_state(state):
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, 'w') as f: json.dump(state, f)

def search_album(query):
    data = api("album/search", query=query, limit=5)
    if not data: return None
    items = data.get("albums", {}).get("items", [])
    if not items: return None
    album = items[0]
    for i in items:
        title = (i.get('title') or '').lower()
        version = (i.get('version') or '').lower()
        if 'remaster' in title or 'remaster' in version:
            album = i; break
    released = album.get("released_at")
    if released and isinstance(released, (int, float)) and released > 0:
        from datetime import datetime
        year = str(datetime.fromtimestamp(released).year)
    else:
        year = str(released)[:4] if released else "????"
    return {"id": album["id"], "title": album["title"], "artist": album["artist"]["name"],
            "year": year, "cover": album.get("image", {}).get("large"),
            "hires": album.get("hires_streamable", False)}

def download_album(query, artist_override=None, album_override=None):
    global _id_cache
    info = search_album(query)
    if not info:
        log.error(f"❌ No encontrado: {query}")
        return False
    if info["id"] in _id_cache:
        log.info(f"⏭️ Ya descargado: {info['artist']} — {info['title']}")
        return True
    _id_cache.add(info["id"])
    
    artist = artist_override or info["artist"]
    album = album_override or info["title"]
    year = info["year"]
    hires = info["hires"]
    
    log.info(f"📀 {artist} — {album} ({year}) {'[24bit]' if hires else '[16bit]'}")
    
    data = api("album/get", album_id=info["id"])
    if not data: return False
    tracks = data.get("tracks", {}).get("items", [])
    
    album_dir = os.path.join(OUT, artist, f'{album} ({year})')
    os.makedirs(album_dir, exist_ok=True)
    
    if info["cover"]:
        try:
            r = s.get(info["cover"])
            with open(os.path.join(album_dir, "cover.jpg"), 'wb') as f: f.write(r.content)
        except: pass
    
    quality = 27 if hires else 6
    ok = 0
    
    disc_tracks = {}
    for t in tracks:
        disc_tracks.setdefault(t.get("media_number", 1), []).append(t)
    main_tracks = disc_tracks.get(1, tracks)
    
    for t in main_tracks:
        tnum = t["track_number"]
        tname = t["title"].replace('/', '_')
        fname = f"{tnum:02d} - {tname}.flac"
        fpath = os.path.join(album_dir, fname)
        
        if os.path.exists(fpath) and os.path.getsize(fpath) > 50000:
            ok += 1; continue
        
        # Actualizar estado con track actual
        state = load_state()
        state['current'] = {"query": f"{artist} - {album}", "status": "Descargando",
                           "progress": ok / len(main_tracks),
                           "detail": f"Track {tnum}/{len(main_tracks)}: {tname}",
                           "track": tname, "track_num": tnum, "total": len(main_tracks),
                           "done": ok}
        save_state(state)
        
        for q in [quality, 7, 6]:
            try:
                unix = time.time()
                sig_str = f"trackgetFileUrlformat_id{q}intentstreamtrack_id{t['id']}{unix}{SECRET}"
                sig = hashlib.md5(sig_str.encode("utf-8")).hexdigest()
                url_data = api("track/getFileUrl", track_id=t["id"], format_id=q,
                               request_ts=unix, request_sig=sig, intent="stream")
                if url_data and url_data.get("url"):
                    r = s.get(url_data["url"], stream=True, timeout=120)
                    r.raise_for_status()
                    with open(fpath, 'wb') as f:
                        for chunk in r.iter_content(65536): f.write(chunk)
                    
                    try:
                        from mutagen.flac import FLAC, Picture
                        audio = FLAC(fpath)
                        audio["title"] = tname; audio["artist"] = artist
                        audio["album"] = album; audio["albumartist"] = artist
                        audio["date"] = year; audio["tracknumber"] = str(tnum)
                        audio["tracktotal"] = str(len(main_tracks))
                        genre = data.get("genre", {}).get("name", "")
                        if genre: audio["genre"] = genre
                        cover_path = os.path.join(album_dir, "cover.jpg")
                        if os.path.exists(cover_path):
                            with open(cover_path, 'rb') as cf:
                                pic = Picture(); pic.type=3; pic.mime='image/jpeg'
                                pic.desc='Cover'; pic.data=cf.read()
                                audio.add_picture(pic)
                        audio.save()
                    except: pass
                    
                    log.info(f"   ✅ {fname} ({os.path.getsize(fpath)/1024/1024:.0f}MB)")
                    ok += 1; break
            except: continue
        else:
            log.warning(f"   ⚠️ {fname}")
        
        time.sleep(1.5)
    
    log.info(f"   🏁 {ok}/{len(main_tracks)} tracks")
    
    # Actualizar estado
    state = load_state()
    state['history'] = state.get('history', []) + [{
        "query": query, "status": "Completado" if ok > 0 else "Error",
        "detail": f"{ok}/{len(main_tracks)} tracks"
    }]
    state['history'] = state['history'][-50:]
    state['current'] = None
    save_state(state)
    
    return ok > 0

def process_queue():
    state = load_state()
    queue = state.get('queue', [])
    if not queue:
        log.info("Cola vacia. python3 dl_worker.py add 'Artista Album'")
        return
    
    log.info(f"📋 {len(queue)} albums")
    for i, album in enumerate(queue):
        state['current'] = {"query": album, "status": "Descargando", "progress": 0, "detail": ""}
        save_state(state)
        
        try:
            download_album(album)
        except Exception as e:
            log.error(f"❌ {album}: {e}")
        
        state = load_state()
        state['queue'] = state.get('queue', [])[1:]
        save_state(state)
        time.sleep(5)
    
    # Reindexar
    os.system(f'cd ~/meloteca && python3 -m core.library build 2>/dev/null')
    log.info("✅ Cola completada")

if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'add':
        query = ' '.join(sys.argv[2:])
        state = load_state()
        state.setdefault('queue', []).append(query)
        save_state(state)
        print(f"Agregado: {query}")
    elif len(sys.argv) > 1 and sys.argv[1] == 'download':
        # add + start atomico
        query = ' '.join(sys.argv[2:])
        state = load_state()
        state.setdefault('queue', []).append(query)
        save_state(state)
        process_queue()
    elif len(sys.argv) > 1 and sys.argv[1] == 'start':
        process_queue()
    else:
        print("Uso: python3 dl_worker.py add 'Artista Album'")
        print("     python3 dl_worker.py download 'Artista Album'")
        print("     python3 dl_worker.py start")
