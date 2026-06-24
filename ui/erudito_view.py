"""
🧠 ERUDITO DJ — Tu DJ personal dentro de Meloteca.
Procesa queries localmente: busca por género, artista, década, mood.
Para consultas complejas, te dice que me preguntes a mí (opencode).
"""
import os, sys, json, re, random, time
from datetime import datetime
from collections import defaultdict
import gi
gi.require_version('Gtk', '4.0')
from gi.repository import Gtk, GLib, Pango

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.library import Library, normalize
from core.cover_art import get_cover_path

# ═══════════════ MOTOR DE BÚSQUEDA LOCAL ═══════════════

# Géneros canónicos y sus sinónimos para búsqueda flexible
GENRE_ALIASES = {
    'salsa': ['salsa', 'salsero', 'caribeño', 'latin jazz', 'bolero'],
    'rock': ['rock', 'rock progresivo', 'hard rock', 'pop/rock', 'punk', 'punk - new wave', 'grunge'],
    'rock argentino': ['rock', 'pop/rock', 'rock progresivo', 'punk - new wave'],
    'metal': ['metal', 'hard rock', 'thrash'],
    'jazz': ['jazz', 'jazz contemporáneo', 'jazz vocal', 'jazz fusión', 'latin jazz'],
    'electronica': ['electrónica', 'trip hop', 'dance', 'électronique', 'ambientes'],
    'hiphop': ['hip-hop/rap', 'rap', 'r&b'],
    'reggae': ['reggae', 'dancehall'],
    'soul': ['soul', 'funk', 'soul, funk, r&b', 'r&b'],
    'tango': ['tango'],
    'clasica': ['clásica', 'orquestal'],
    'latino': ['américa latina', 'reguetón', 'salsa', 'bolero', 'mpb', 'bossa nova', 'brasil', 'world music'],
    'indie': ['alternativa & indie', 'indie'],
    'folk': ['folk', 'world music', 'country'],
    'blues': ['blues'],
    'vallenato': ['américa latina', 'world music'],  # está dentro de estos géneros
    'cumbia': ['américa latina', 'world music'],
    'cuarteto': ['américa latina', 'world music'],
    'reggaeton': ['reguetón'],
    'bossanova': ['bossa nova', 'mpb', 'brasil'],
}

MOOD_KEYWORDS = {
    'tranqui': ['chill', 'tranqui', 'tranquilo', 'relax', 'suave', 'calma', 'acústico', 'ambient'],
    'estudiar': ['estudiar', 'estudio', 'concentrar', 'concentración', 'leer', 'fondo'],
    'fiesta': ['fiesta', 'bailar', 'baile', 'perreo', 'joda', 'rumba', 'energía', 'movido'],
    'cocinar': ['cocinar', 'cocina', 'cena', 'comida'],
    'intenso': ['intenso', 'pesado', 'fuerte', 'distorsión', 'agresivo', 'power'],
    'triste': ['triste', 'melancólico', 'nostalgia', 'depre', 'oscuro', 'nocturno'],
    'feliz': ['feliz', 'alegre', 'contento', 'arriba', 'buena onda', 'positivo'],
}

# Artistas argentinos conocidos (para búsquedas como "rock argentino")
ARTISTAS_ARGENTINOS = {
    'charly garcia', 'gustavo cerati', 'soda stereo', 'luis alberto spinetta',
    'fito paez', 'babasonicos', 'seru giran', 'los fabulosos cadillacs', 'sumo',
    'trueno', 'wos', 'ysy a', 'dillom', 'invisible', 'sui generis', 'almendra',
    'pescado rabioso', 'divididos', 'virus', 'patricio rey', 'los redondos',
    'andres calamaro', 'los abuelos de la nada', 'rata blanca', 'hermetica',
    'sandro', 'palito ortega', 'leo dan', 'mercedes sosa', 'atahualpa yupanqui',
    'astor piazzolla', 'osvaldo pugliese', 'carlos gardel', 'tita merello',
}

# Filtro por artista para géneros que están dentro de categorías grandes
# (ej: vallenato está en "américa latina", esto filtra solo los artistas de vallenato)
GENRE_ARTIST_FILTER = {
    'vallenato': ['vallenato', 'diomedes', 'escalona', 'carlos vives', 'binomio', 'celedon',
                  'silvestre', 'villazon', 'betos', 'diablitos', 'rafael escalona', 'jorge celedon',
                  'ivan villazon', 'los betos', 'los diablitos', 'fiesta vallenata'],
    'cumbia': ['cumbia', 'toto', 'monterrosa', 'anibal', 'velasquez'],
    'cuarteto': ['cuarteto', 'cordoba', 'mona', 'jimenez', 'pelusa'],
    'tango': ['tango', 'piazzolla', 'gardel', 'pugliese', 'troilo', 'goyeneche'],
    'bossanova': ['bossa', 'gilberto', 'jobim', 'getz', 'brazil', 'brasil'],
}

def _is_argentine(alb) -> bool:
    """Determina si un álbum es de un artista argentino."""
    return normalize(alb.artist) in ARTISTAS_ARGENTINOS

def _find_albums_by_genre(lib: Library, genre_query: str, limit: int = 8) -> list:
    """Busca álbumes por género usando alias flexibles."""
    q = normalize(genre_query)
    matching_genres = set()
    
    # Buscar en alias
    for canonical, aliases in GENRE_ALIASES.items():
        if q in canonical or any(q in a for a in aliases):
            matching_genres.update(aliases)
    
    # Si no hay match en alias, buscar directamente en géneros de la biblioteca
    if not matching_genres:
        for genre, _ in lib.all_genres:
            if q in normalize(genre):
                matching_genres.add(genre.lower())
    
    if not matching_genres:
        return []
    
    # Colectar álbumes de esos géneros
    albums = []
    seen = set()
    for genre in matching_genres:
        for alb in lib.by_genre(genre):
            key = f"{normalize(alb.artist)}|{normalize(alb.album)}"
            if key not in seen:
                albums.append(alb)
                seen.add(key)
    
    random.shuffle(albums)
    return albums[:limit]


def _find_albums_by_artist(lib: Library, artist_query: str, limit: int = 6) -> list:
    """Busca álbumes de un artista o artistas similares (mismo género)."""
    q = normalize(artist_query)
    
    # 1. Match exacto de artista
    for key, alb in lib.albums.items():
        if q in normalize(alb.artist):
            return [alb] + _similar_artists_albums(lib, alb, limit - 1)
    
    # 2. Búsqueda parcial
    matches = []
    for key, alb in lib.albums.items():
        if q in key:  # key = "artista|album"
            matches.append(alb)
    if matches:
        return matches[:limit]
    
    return []


def _similar_artists_albums(lib: Library, seed_album, limit: int = 5) -> list:
    """Álbumes del mismo género que el seed, excluyendo al mismo artista."""
    if not seed_album.genre:
        return []
    
    seed_genre = seed_album.genre.lower()
    seed_artist = normalize(seed_album.artist)
    
    candidates = []
    for alb in lib.by_genre(seed_album.genre):
        if normalize(alb.artist) != seed_artist:
            candidates.append(alb)
    
    random.shuffle(candidates)
    return candidates[:limit]


def _find_albums_by_decade(lib: Library, decade: str, limit: int = 6) -> list:
    """Busca álbumes de una década (ej: '70s', '80', '1990')."""
    # Normalizar: "70" → "1970s", "80s" → "1980s", "1990" → "1990s"
    d = decade.strip().replace("'", "").replace("s", "").replace("S", "")
    if len(d) == 2:
        d = f"19{d}s" if int(d) >= 70 else f"20{d}s"
    elif len(d) == 3:
        d = f"{d}0s"
    elif len(d) == 4 and d.endswith('0'):
        d = f"{d}s"
    
    albums = lib.by_decade(d)
    random.shuffle(albums)
    return albums[:limit]


def _find_albums_by_mood(lib: Library, mood: str, playlog: dict, limit: int = 8) -> list:
    """Recomendaciones basadas en mood (tranqui, estudiar, fiesta, etc.)."""
    q = normalize(mood)
    
    # Determinar categoría de mood
    matched_mood = None
    for category, keywords in MOOD_KEYWORDS.items():
        for kw in keywords:
            if kw in q or q in kw:
                matched_mood = category
                break
        if matched_mood:
            break
    
    if not matched_mood:
        return []
    
    # Mapear mood a géneros preferidos
    mood_genres = {
        'tranqui': ['jazz', 'ambientes', 'trip hop', 'bossa nova', 'soul', 'blues', 'mpb'],
        'estudiar': ['jazz', 'ambientes', 'trip hop', 'clásica', 'post-rock', 'electrónica'],
        'fiesta': ['reguetón', 'salsa', 'electrónica', 'funk', 'hip-hop/rap', 'dance'],
        'cocinar': ['salsa', 'soul', 'funk', 'bossa nova', 'mpb', 'bolero', 'jazz'],
        'intenso': ['metal', 'hard rock', 'punk - new wave', 'rock'],
        'triste': ['blues', 'trip hop', 'alternativa & indie', 'soul', 'tango'],
        'feliz': ['soul', 'funk', 'salsa', 'pop', 'reggae', 'mpb'],
    }
    
    preferred = mood_genres.get(matched_mood, [])
    
    # Colectar álbumes de géneros preferidos, excluyendo escuchados recientemente
    recent_keys = set()
    if playlog:
        sorted_log = sorted(playlog.items(), key=lambda x: x[1], reverse=True)
        recent_keys = {k for k, _ in sorted_log[:10]}
    
    candidates = []
    seen = set()
    for genre in preferred:
        for alb in lib.by_genre(genre):
            key = f"{normalize(alb.artist)}|{normalize(alb.album)}"
            if key not in recent_keys and key not in seen:
                candidates.append(alb)
                seen.add(key)
    
    random.shuffle(candidates)
    return candidates[:limit]


def _find_albums_by_text(lib: Library, query: str, limit: int = 8) -> list:
    """Búsqueda textual libre en artista y álbum."""
    q = normalize(query)
    results = []
    for key, alb in lib.albums.items():
        if q in key:
            results.append(alb)
    results.sort(key=lambda a: a.artist.lower())
    return results[:limit]


def _get_surprise_queue(lib: Library, playlog: dict, limit: int = 6) -> list:
    """Arma una cola variada: diferentes géneros, décadas, sin repetir historial reciente."""
    recent_keys = set()
    if playlog:
        sorted_log = sorted(playlog.items(), key=lambda x: x[1], reverse=True)
        recent_keys = {k for k, _ in sorted_log[:15]}
    
    # Elegir géneros diversos
    all_genres = [g for g, c in lib.all_genres if c >= 2]
    random.shuffle(all_genres)
    
    queue = []
    used_genres = set()
    
    for genre in all_genres:
        if len(queue) >= limit:
            break
        if genre in used_genres:
            continue
        
        genre_albums = lib.by_genre(genre)
        random.shuffle(genre_albums)
        
        for alb in genre_albums:
            key = f"{normalize(alb.artist)}|{normalize(alb.album)}"
            if key not in recent_keys:
                queue.append(alb)
                used_genres.add(genre)
                break
    
    return queue[:limit]


class EruditoDJ:
    """Motor de búsqueda y recomendación local."""
    
    def __init__(self, lib: Library):
        self.lib = lib
        self._playlog = self._load_playlog()
    
    def _load_playlog(self) -> dict:
        try:
            if self.lib.playlog_file and os.path.exists(self.lib.playlog_file):
                with open(self.lib.playlog_file) as f:
                    return json.load(f)
        except:
            pass
        return {}
    
    def process(self, query: str) -> tuple[str, list]:
        """Procesa una query y devuelve (respuesta_texto, lista_de_albums).
        Soporta queries compuestas: 'rock argentino 70s', 'salsa colombiana', etc."""
        q = query.strip()
        ql = q.lower()
        
        # ─── Detectar componentes de la query ───
        genre_q = None
        decade_q = None
        artist_q = None
        mood_q = None
        country_q = None
        
        # Detectar país
        if any(w in ql for w in ['argentino', 'argentina', 'argento', 'nacional']):
            country_q = 'argentina'
        
        # Detectar década
        decade_match = re.search(r'(\d{2,4})\s*[sS]?(?:\b|$)', q)
        decade_words = re.search(r'\b(setenta|ochenta|noventa|dos mil)\b', ql)
        if decade_match:
            d = decade_match.group(1)
            if len(d) == 2: d = f"19{d}" if int(d) >= 70 else f"20{d}"
            elif len(d) == 3: d = f"{d}0"
            decade_q = f"{d}s"
        elif decade_words:
            word = decade_words.group(1)
            decade_map = {'setenta': '70', 'ochenta': '80', 'noventa': '90', 'dos mil': '00'}
            decade_q = f"19{decade_map[word]}s" if word != 'dos mil' else '2000s'
        
        # Detectar género
        for canonical, aliases in GENRE_ALIASES.items():
            if canonical in ql or any(a in ql for a in aliases if len(a) > 3):
                genre_q = canonical
                break
        
        # Detectar mood
        for category, keywords in MOOD_KEYWORDS.items():
            if any(kw in ql for kw in keywords):
                mood_q = category
                break
        
        # Detectar artista ("algo como X")
        artist_match = re.search(r'(?:como|parecido a|estilo|tipo)\s+([a-zA-ZáéíóúñÁÉÍÓÚÑ\s]{3,30})', ql)
        if artist_match:
            artist_q = artist_match.group(1).strip()
        
        # ─── QUERIES ESPECIALES (no dependen de filtros) ───
        
        # SORPRENDEME
        if any(w in ql for w in ['sorprendeme', 'sorpréndeme', 'aleatorio', 'random', 'lo que quieras', 'variado']):
            albums = _get_surprise_queue(self.lib, self._playlog, limit=8)
            if albums:
                return (f"Te armé una cola bien variada. {len(albums)} álbumes de {len(set(a.genre for a in albums if a.genre))} géneros distintos.", albums)
            return ("No encontré suficientes álbumes variados.", [])
        
        # CAMBIAR DE AIRE
        if any(w in ql for w in ['cambiar', 'distinto', 'diferente', 'opuesto', 'cambiá', 'otra onda']):
            recent_genres = set()
            if self._playlog:
                sorted_log = sorted(self._playlog.items(), key=lambda x: x[1], reverse=True)
                for key, _ in sorted_log[:10]:
                    if '|' in key:
                        alb = self.lib.album_info(*key.split('|', 1))
                        if alb and alb.genre:
                            recent_genres.add(alb.genre.lower())
            all_genres_list = [g for g, c in self.lib.all_genres if c >= 2]
            fresh_genres = [g for g in all_genres_list if g.lower() not in recent_genres]
            random.shuffle(fresh_genres)
            albums = []
            for genre in fresh_genres[:5]:
                genre_albums = self.lib.by_genre(genre)
                if genre_albums:
                    albums.append(random.choice(genre_albums))
            if albums:
                return (f"Cambio de aire total. {len(albums)} álbumes de géneros que no tocaste.", albums)
            return ("No pude encontrar algo distinto.", [])
        
        # ─── QUERY COMPUESTA: género + década + país + mood ───
        if genre_q or decade_q or country_q or mood_q:
            # Colectar candidatos base
            if genre_q:
                # Si hay filtro de artista, necesitamos más candidatos
                fetch_limit = 200 if genre_q in GENRE_ARTIST_FILTER else 50
                candidates = _find_albums_by_genre(self.lib, genre_q, limit=fetch_limit)
            elif mood_q:
                candidates = _find_albums_by_mood(self.lib, mood_q, self._playlog, limit=50)
            else:
                candidates = list(self.lib.albums.values())
            
            # Si hay género Y mood, intersectar
            if genre_q and mood_q:
                mood_albums = _find_albums_by_mood(self.lib, mood_q, self._playlog, limit=50)
                mood_keys = {f"{normalize(a.artist)}|{normalize(a.album)}" for a in mood_albums}
                candidates = [a for a in candidates if f"{normalize(a.artist)}|{normalize(a.album)}" in mood_keys]
            
            # Si el género tiene filtro por artista (ej: vallenato), aplicarlo
            if genre_q and genre_q in GENRE_ARTIST_FILTER:
                keywords = GENRE_ARTIST_FILTER[genre_q]
                candidates = [a for a in candidates if any(
                    kw in normalize(a.artist) or kw in normalize(a.album)
                    for kw in keywords
                )]
            
            # Filtrar por década
            if decade_q:
                candidates = [a for a in candidates if a.decade == decade_q]
            
            # Filtrar por país
            if country_q == 'argentina':
                candidates = [a for a in candidates if _is_argentine(a)]
            
            if candidates:
                random.shuffle(candidates)
                albums = candidates[:8]
                desc_parts = []
                if genre_q: desc_parts.append(genre_q.title())
                if mood_q:
                    mood_labels = {'tranqui': 'chill', 'estudiar': 'para estudiar', 'fiesta': 'fiesta',
                                  'cocinar': 'pa cocinar', 'intenso': 'intenso', 'triste': 'melancólico',
                                  'feliz': 'alegre'}
                    desc_parts.append(mood_labels.get(mood_q, ''))
                if country_q: desc_parts.append('argentino')
                if decade_q: desc_parts.append(decade_q)
                return (f"{' '.join(desc_parts)}: {len(albums)} álbumes.", albums)
            
            return ("No encontré álbumes con esos filtros.", [])
        
        # ─── ARTISTA ───
        if artist_q:
            albums = _find_albums_by_artist(self.lib, artist_q, limit=6)
            if albums:
                return (f"En la onda de {artist_q.title()}: {len(albums)} álbumes.", albums)
        
        # ─── BÚSQUEDA POR TEXTO LIBRE ───
        albums = _find_albums_by_text(self.lib, q, limit=8)
        if albums:
            artists = list(set(a.artist for a in albums))[:5]
            return (f"Encontré {len(albums)} álbumes: {', '.join(artists)}.", albums)
        
        return (
            "No encontré nada. Probá: género (salsa, rock, jazz), artista (Cerati, Dillom), década (70s, 90s), o mood (estudiar, cocinar, fiesta).",
            []
        )


# ═══════════════ UI ═══════════════

class EruditoView(Gtk.Box):
    def __init__(self, library=None, player=None, on_queue_loaded=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.lib = library
        self.player = player
        self.on_queue_loaded = on_queue_loaded
        self._dj = EruditoDJ(library) if library else None
        
        # ─── HEADER ───
        hdr = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        hdr.set_margin_start(20); hdr.set_margin_top(16); hdr.set_margin_bottom(4)
        title = Gtk.Label()
        title.set_markup('<span size="x-large" fgcolor="#a855f7" weight="bold">🧠 Erudito DJ</span>')
        title.set_halign(Gtk.Align.START)
        hdr.append(title)
        sub = Gtk.Label(label='Tu DJ personal. Pedime: "salsa pa cocinar", "rock argentino 70s", "algo como Cerati", "sorprendeme"...')
        sub.set_css_classes(['home-subtitle']); sub.set_halign(Gtk.Align.START)
        hdr.append(sub)
        self.append(hdr)
        
        # ─── BOTONES RÁPIDOS ───
        quick_box = Gtk.Box(spacing=6)
        quick_box.set_margin_start(20); quick_box.set_margin_end(20); quick_box.set_margin_top(8)
        for label, cmd in [
            ('🎲 Sorprendeme', 'Sorprendeme con algo variado'),
            ('🍳 Pa cocinar', 'Musica para cocinar'),
            ('📚 Estudiar', 'Para estudiar concentrado'),
            ('🔄 Cambiá el aire', 'Algo completamente distinto a lo que escucho'),
            ('🎸 Rock argento', 'Rock argentino'),
            ('💃 Salsa', 'Salsa'),
        ]:
            btn = Gtk.Button(label=label)
            btn.set_css_classes(['filter-chip'])
            btn.connect('clicked', lambda b, c=cmd: self._quick_send(c))
            quick_box.append(btn)
        self.append(quick_box)
        
        # ─── CHAT ───
        self.chat_buffer = Gtk.TextBuffer()
        self.chat_buffer.create_tag('user', foreground='#a855f7', weight=Pango.Weight.BOLD)
        self.chat_buffer.create_tag('erudito', foreground='#ccc')
        self.chat_buffer.create_tag('system', foreground='#555', style=Pango.Style.ITALIC, scale=0.9)
        self.chat_buffer.create_tag('queue_tag', foreground='#c084fc', scale=0.95)
        self.chat_buffer.create_tag('timestamp', foreground='#444', scale=0.8)
        
        chat_view = Gtk.TextView()
        chat_view.set_buffer(self.chat_buffer)
        chat_view.set_editable(False)
        chat_view.set_cursor_visible(False)
        chat_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        chat_view.set_margin_start(20); chat_view.set_margin_end(20)
        chat_view.set_css_classes(['chat-view'])
        
        chat_scroll = Gtk.ScrolledWindow()
        chat_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        chat_scroll.set_vexpand(True)
        chat_scroll.set_child(chat_view)
        self.append(chat_scroll)
        self.chat_view = chat_view
        self.chat_scroll = chat_scroll
        
        # ─── INPUT ───
        input_box = Gtk.Box(spacing=8)
        input_box.set_margin_start(20); input_box.set_margin_end(20)
        input_box.set_margin_top(8); input_box.set_margin_bottom(12)
        
        self.entry = Gtk.Entry()
        self.entry.set_placeholder_text('Escribime... ("rock argentino 70s", "algo como Dillom", "salsa pa cocinar")')
        self.entry.set_css_classes(['search-entry'])
        self.entry.set_hexpand(True)
        self.entry.connect('activate', lambda e: self._send())
        input_box.append(self.entry)
        
        send_btn = Gtk.Button(label='▶', css_classes=['play-btn-violet'])
        send_btn.connect('clicked', lambda b: self._send())
        input_box.append(send_btn)
        self.append(input_box)
        
        self._add_message('system', '🧠 Erudito DJ listo. Pedime géneros, artistas, décadas o moods.')
        self._add_message('system', 'Probá los botones rápidos o escribime en el chat.')
    
    def _quick_send(self, text):
        self.entry.set_text(text)
        self._send()
    
    def _add_message(self, role, text):
        end = self.chat_buffer.get_end_iter()
        now = datetime.now().strftime('%H:%M')
        self.chat_buffer.insert_with_tags_by_name(end, f'{now}  ', 'timestamp')
        
        if role == 'user':
            self.chat_buffer.insert_with_tags_by_name(end, 'Vos\n', 'user')
            self.chat_buffer.insert_with_tags_by_name(end, f'{text}\n\n', 'erudito')
        elif role == 'erudito':
            self.chat_buffer.insert_with_tags_by_name(end, 'Erudito\n', 'user')
            self.chat_buffer.insert_with_tags_by_name(end, f'{text}\n\n', 'erudito')
        elif role == 'queue':
            self.chat_buffer.insert_with_tags_by_name(end, f'{text}\n\n', 'queue_tag')
        else:
            self.chat_buffer.insert_with_tags_by_name(end, f'{text}\n\n', 'system')
        
        GLib.idle_add(lambda: self.chat_view.scroll_to_iter(self.chat_buffer.get_end_iter(), 0, False, 0, 0))
    
    def _send(self):
        text = self.entry.get_text().strip()
        if not text: return
        self.entry.set_text('')
        
        self._add_message('user', text)
        
        if not self._dj or not self.lib:
            self._add_message('erudito', 'No tengo acceso a la biblioteca. ¿Está Meloteca configurada?')
            return
        
        # Procesar localmente (instantáneo)
        response, albums = self._dj.process(text)
        self._add_message('erudito', response)
        
        if albums:
            self._load_albums(albums)
    
    def _load_albums(self, albums: list):
        """Carga álbumes en la cola del reproductor."""
        if not self.player or not albums:
            return
        
        queue_msg = f'🎵 {len(albums)} álbumes en cola:\n'
        loaded = 0
        first = True
        
        for alb in albums[:12]:
            if first:
                self.player.stop()
                time.sleep(0.02)
                self.player.play_album(alb)
                if self.lib:
                    self.lib.mark_played(alb.artist, alb.album)
                first = False
                loaded += 1
                queue_msg += f'  ▶ {alb.artist} — {alb.album} ({alb.genre or "?"})\n'
            else:
                self.player.add_to_queue(alb)
                loaded += 1
                queue_msg += f'  · {alb.artist} — {alb.album} ({alb.genre or "?"})\n'
        
        self._add_message('queue', queue_msg)
        
        if loaded > 0 and self.on_queue_loaded:
            self.on_queue_loaded(loaded)
