#!/usr/bin/env python3
"""Qobuz downloader - direct API, no buggy forks."""
import requests, time, os, sys, hashlib, re, shutil, logging, subprocess

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(message)s', datefmt='%H:%M:%S')
log = logging.getLogger()

import os as _os
TOKEN = _os.environ.get("QOBUZ_TOKEN", "")
APP_ID = _os.environ.get("QOBUZ_APP_ID", "")
if not TOKEN or not APP_ID:
    log.error("Set QOBUZ_TOKEN and QOBUZ_APP_ID environment variables")
    sys.exit(1)
OUT = os.path.expanduser("~/mkadas/Música")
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

# Get secrets from bundle
sys.path.insert(0, os.path.expanduser('~/.local/share/qobuz-dl'))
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
        SECRET = sec
        break
log.info(f"🔑 Secret: {'OK' if SECRET else 'FAIL'}")
if not SECRET:
    sys.exit(1)

_downloaded_ids = set()  # anti-duplicate

def search_album(query):
    data = api("album/search", query=query, limit=5)
    if not data:
        log.warning(f"   API search failed for: {query}")
        return None
    items = data.get("albums", {}).get("items", [])
    if not items:
        log.warning(f"   No results for: {query}")
        return None
    # Prefer remaster/remastered version
    album = items[0]
    for i in items:
        title = (i.get('title') or '').lower()
        version = (i.get('version') or '').lower()
        if 'remaster' in title or 'remaster' in version:
            album = i; break
    # Parse year from Unix timestamp
    released = album.get("released_at")
    if released and isinstance(released, (int, float)) and released > 0:
        from datetime import datetime
        year = str(datetime.fromtimestamp(released).year)
    else:
        year = str(released)[:4] if released else "????"
    return {
        "id": album["id"],
        "title": album["title"],
        "artist": album["artist"]["name"],
        "year": year,
        "cover": album.get("image", {}).get("large"),
        "hires": album.get("hires_streamable", False),
    }

def download_album(query, artist_override=None, album_override=None):
    global _downloaded_ids
    info = search_album(query)
    if not info:
        log.error(f"❌ No encontrado: {query}")
        return False
    
    # Anti-duplicate
    if info["id"] in _downloaded_ids:
        log.info(f"⏭️ Ya descargado: {info['artist']} — {info['title']}")
        return True
    _downloaded_ids.add(info["id"])
    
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
            with open(os.path.join(album_dir, "cover.jpg"), 'wb') as f:
                f.write(r.content)
        except: pass
    
    quality = 27 if hires else 6
    ok = 0
    
    # Only take disc 1 (skip bonus discs)
    disc_tracks = {}
    for t in tracks:
        disc = t.get("media_number", 1)
        disc_tracks.setdefault(disc, []).append(t)
    main_tracks = disc_tracks.get(1, tracks)
    
    for t in main_tracks:
        tnum = t["track_number"]
        tname = t["title"].replace('/', '_')
        fname = f"{tnum:02d} - {tname}.flac"
        fpath = os.path.join(album_dir, fname)
        
        if os.path.exists(fpath) and os.path.getsize(fpath) > 50000:
            ok += 1
            continue
        
        for q in [quality, 7, 6]:
            try:
                unix = time.time()
                sig_str = f"trackgetFileUrlformat_id{q}intentstreamtrack_id{t['id']}{unix}{SECRET}"
                sig = hashlib.md5(sig_str.encode("utf-8")).hexdigest()
                url_data = api("track/getFileUrl", track_id=t["id"], format_id=q,
                               request_ts=unix, request_sig=sig, intent="stream")
                if url_data and url_data.get("url"):
                    url = url_data["url"]
                    r = s.get(url, stream=True, timeout=120)
                    r.raise_for_status()
                    with open(fpath, 'wb') as f:
                        for chunk in r.iter_content(65536):
                            f.write(chunk)
                    size_mb = os.path.getsize(fpath) / 1024 / 1024
                    
                    # Embed metadata
                    try:
                        from mutagen.flac import FLAC, Picture
                        audio = FLAC(fpath)
                        audio["title"] = tname
                        audio["artist"] = artist
                        audio["album"] = album
                        audio["albumartist"] = artist
                        audio["date"] = year
                        audio["tracknumber"] = str(tnum)
                        audio["tracktotal"] = str(len(main_tracks))
                        genre_name = data.get("genre", {}).get("name", "")
                        if genre_name: audio["genre"] = genre_name
                        cover_path = os.path.join(album_dir, "cover.jpg")
                        if os.path.exists(cover_path):
                            with open(cover_path, 'rb') as cf:
                                pic = Picture(); pic.type=3; pic.mime='image/jpeg'
                                pic.desc='Cover'; pic.data=cf.read()
                                audio.add_picture(pic)
                        audio.save()
                    except Exception as e:
                        log.warning(f"   meta: {e}")
                    
                    log.info(f"   ✅ {fname} ({size_mb:.0f}MB)")
                    ok += 1
                    break
            except Exception as e:
                continue
        else:
            log.warning(f"   ⚠️ {fname} - sin URL")
        
        time.sleep(1)
    
    log.info(f"   🏁 {ok}/{len(main_tracks)} tracks")
    return ok > 0

ALBUMS = [
    ("The Beatles Sgt Pepper Lonely Hearts Club Band", "", ""),
    ("The Beatles White Album", "", ""),
    ("The Beatles Rubber Soul", "", ""),
    ("Led Zeppelin Led Zeppelin II", "", ""),
    ("Led Zeppelin Physical Graffiti", "", ""),
    ("Nirvana In Utero", "", ""),
    ("Nirvana MTV Unplugged in New York", "", ""),
    ("David Bowie Hunky Dory", "", ""),
    ("David Bowie Blackstar", "", ""),
    ("The Rolling Stones Sticky Fingers", "", ""),
    ("The Rolling Stones Let It Bleed", "", ""),
    ("Bob Dylan Highway 61 Revisited", "", ""),
    ("Bob Dylan Blood on the Tracks", "", ""),
    ("The Clash London Calling", "", ""),
    ("Pixies Doolittle", "", ""),
    ("Talking Heads Remain in Light", "", ""),
    ("The Velvet Underground and Nico", "", ""),
    ("R.E.M. Automatic for the People", "", ""),
    ("Television Marquee Moon", "", ""),
    ("Prince Purple Rain", "", ""),
    ("Prince 1999", "", ""),
    ("Red Hot Chili Peppers Californication", "", ""),
    ("Red Hot Chili Peppers Blood Sugar Sex Magik", "", ""),
    ("Foo Fighters The Colour and the Shape", "", ""),
    ("Green Day American Idiot", "", ""),
    ("Green Day Dookie", "", ""),
    ("Weezer Weezer Blue Album", "", ""),
    ("Smashing Pumpkins Siamese Dream", "", ""),
    ("Smashing Pumpkins Mellon Collie and the Infinite Sadness", "", ""),
    ("Blur Parklife", "", ""),
    ("The Strokes Room on Fire", "", ""),
    ("Arcade Fire The Suburbs", "", ""),
    ("The White Stripes Elephant", "", ""),
    ("The Black Keys Brothers", "", ""),
    ("Queens of the Stone Age Songs for the Deaf", "", ""),
    ("Pearl Jam Vs", "", ""),
    ("Alice in Chains Jar of Flies", "", ""),
    ("Stone Temple Pilots Core", "", ""),
    ("Stone Temple Pilots Purple", "", ""),
    ("Audioslave Audioslave", "", ""),
    ("Muse Origin of Symmetry", "", ""),
    ("Muse Black Holes and Revelations", "", ""),
    ("The Killers Hot Fuss", "", ""),
    ("The National Boxer", "", ""),
    ("Bon Iver Bon Iver", "", ""),
    ("Sufjan Stevens Illinois", "", ""),
    ("Radiohead OK Computer", "", ""),
    ("Tool 10000 Days", "", ""),
    ("A Perfect Circle Mer de Noms", "", ""),
    ("Korn Korn", "", ""),
    ("Korn Life is Peachy", "", ""),
    ("Limp Bizkit Chocolate Starfish", "", ""),
    ("Slipknot Vol 3 The Subliminal Verses", "", ""),
    ("System of a Down Mesmerize", "", ""),
    ("Papa Roach Infest", "", ""),
    ("Disturbed The Sickness", "", ""),
    ("Mudvayne LD 50", "", ""),
    ("Evanescence Fallen", "", ""),
    ("Static-X Wisconsin Death Trip", "", ""),
    ("Godsmack Awake", "", ""),
    ("Incubus Morning View", "", ""),
    ("Incubus Make Yourself", "", ""),
    ("P.O.D. Satellite", "", ""),
    ("Chevelle Wonder Whats Next", "", ""),
    ("Three Days Grace One-X", "", ""),
    ("Breaking Benjamin Phobia", "", ""),
    ("Shinedown Leave a Whisper", "", ""),
    ("Seether Disclaimer", "", ""),
    ("Ismael Rivera Esto Fue lo Que Trajo el Barco", "", ""),
    ("Cheo Feliciano Cheo", "", ""),
    ("Fania All Stars Live at the Cheetah Vol 1", "", ""),
    ("El Gran Combo de Puerto Rico Aqui No Se Sienta Nadie", "", ""),
    ("Roberto Roena Apollo Sound 5", "", ""),
    ("Bobby Valentin Rey del Bajo", "", ""),
    ("Sonora Poncena Desde Puerto Rico a Nueva York", "", ""),
    ("Oscar DLeon y Su Salsa Mayor", "", ""),
    ("Joe Arroyo Fuego en Mi Mente", "", ""),
    ("Ruben Blades Buscando America", "", ""),
    ("Ray Barretto Indestructible", "", ""),
    ("Celia Cruz y Johnny Pacheco Celia y Johnny", "", ""),
    ("Tito Puente Dance Mania", "", ""),
    ("Marc Anthony Contra la Corriente", "", ""),
    ("Frankie Ruiz Solista Pero No Solo", "", ""),
    ("El Gran Combo de Puerto Rico 30 Aniversario", "", ""),
    ("Rafael Escalona El Maestro", "", ""),
    ("Carlos Vives Clasicos de la Provincia", "", ""),
    ("Carlos Vives La Tierra del Olvido", "", ""),
    ("Los Betos Lo Mejor del Vallenato", "", ""),
    ("Binomio de Oro Clasicos del Vallenato", "", ""),
    ("Los Diablitos Vallenatos Fiesta Vallenata", "", ""),
    ("Jorge Celedon Que Bonita es Esta Vida", "", ""),
    ("Silvestre Dangond Y Ahi Te Voy", "", ""),
    ("Ivan Villazon El Cantante", "", ""),
    ("Soda Stereo Dynamo", "", ""),
    ("Luis Alberto Spinetta Kamikaze", "", ""),
    ("Luis Alberto Spinetta El Jardin de los Presentes", "", ""),
    ("Sui Generis Pequenas Anecdotas sobre las Instituciones", "", ""),
    ("Patricio Rey y Los Redonditos de Ricota Oktubre", "", ""),
    ("Patricio Rey y Los Redonditos de Ricota Luzbelito", "", ""),
    ("Almendra Almendra", "", ""),
    ("Pescado Rabioso Desatormentandonos", "", ""),
    ("Invisible Durazno Sangrando", "", ""),
    ("Divididos La Era de la Boludez", "", ""),
    ("Virus Relax", "", ""),
    ("Burial Untrue", "", ""),
    ("Flying Lotus Cosmogramma", "", ""),
    ("Jon Hopkins Immunity", "", ""),
    ("Kendrick Lamar good kid mAAd city", "", ""),
    ("Kendrick Lamar GNX", "", ""),
    ("Kanye West The College Dropout", "", ""),
    ("Kanye West Late Registration", "", ""),
    ("Kanye West Graduation", "", ""),
    ("Lauryn Hill The Miseducation of Lauryn Hill", "", ""),
    ("Mos Def Black on Both Sides", "", ""),
    ("Mobb Deep The Infamous", "", ""),
    ("Madvillain Madvillainy", "", ""),
    ("Outkast Stankonia", "", ""),
    ("Wu Tang Clan Enter the Wu Tang 36 Chambers", "", ""),
    ("Jay Z Reasonable Doubt", "", ""),
    ("2Pac Me Against the World", "", ""),
    ("Eminem The Slim Shady LP", "", ""),
    ("Stevie Wonder Innervisions", "", ""),
    ("Marvin Gaye Lets Get It On", "", ""),
    ("Sade Diamond Life", "", ""),
    ("DAngelo Black Messiah", "", ""),
    ("Janelle Monae The ArchAndroid", "", ""),
    ("Miles Davis In a Silent Way", "", ""),
    ("John Coltrane My Favorite Things", "", ""),
    ("Billie Holiday Lady in Satin", "", ""),
    ("Duke Ellington Ellington at Newport", "", ""),
    ("Sonny Rollins Saxophone Colossus", "", ""),
    ("Alice Coltrane Journey in Satchidananda", "", ""),
    ("Pharoah Sanders Karma", "", ""),
    ("J Balvin Vibras", "", ""),
    ("Tainy Data", "", ""),
    ("Sigur Ros Agaetis byrjun", "", ""),
    ("Post Malone Beerbongs and Bentleys", "", ""),
    ("The Weeknd After Hours", "", ""),
    ("Tyler the Creator Call Me If You Get Lost", "", ""),
    ("Black Sabbath Master of Reality", "", ""),
    ("Iron Maiden Powerslave", "", ""),
    ("Iron Maiden Seventh Son of a Seventh Son", "", ""),
    ("Judas Priest Painkiller", "", ""),
    ("Judas Priest British Steel", "", ""),
    ("Motorhead Ace of Spades", "", ""),
    ("Sepultura Roots", "", ""),
    ("Dream Theater Images and Words", "", ""),
    ("Meshuggah Destroy Erase Improve", "", ""),
    ("Lamb of God Ashes of the Wake", "", ""),
    ("Trivium Ascendancy", "", ""),
    ("Bullet For My Valentine The Poison", "", ""),
    ("Avenged Sevenfold City of Evil", "", ""),
]

for query, artist, album in ALBUMS:
    try:
        download_album(query, artist, album)
        time.sleep(3)
        # Reindexar despues de cada album
        subprocess.run(['python3', '-m', 'core.library', 'build'], 
                       cwd=os.path.expanduser('~/meloteca'),
                       capture_output=True)
    except Exception as e:
        log.error(f"❌ {query}: {e}")
        time.sleep(5)

# Cleanup
for root, dirs, files in os.walk(OUT):
    for f in files:
        if not f.endswith('.flac') and f != 'cover.jpg':
            os.remove(os.path.join(root, f))
for root, dirs, files in os.walk(OUT, topdown=False):
    if root != OUT:
        try:
            if not os.listdir(root):
                os.rmdir(root)
        except: pass

total = sum(1 for _,_,fs in os.walk(OUT) for f in fs if f.endswith('.flac'))
log.info(f"🏁 {total} tracks FLAC en ~/mkadas/Música/")

# Reindexar Meloteca
log.info("📊 Reindexando biblioteca...")
subprocess.run(['python3', '-m', 'core.library', 'build'], 
               cwd=os.path.expanduser('~/meloteca'))
log.info("✅ Reindexado")
