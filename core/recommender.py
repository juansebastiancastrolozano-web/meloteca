"""
🧠 MELOTECA RECOMMENDER — Motor de recomendación híbrido 5-capas.
Combina: acústica (Essentia) + social (Last.fm) + comportamiento (playlog) + contexto + diversidad.
"""
import os, json, time, math, random
from datetime import datetime
from typing import Optional
from collections import defaultdict

from core.library import normalize, Library
from core.config import get_config
from core.acoustic_indexer import get_indexer, AcousticIndexer
from core.api_fetcher import get_fetcher, APIFetcher

STATE_FILE = os.path.expanduser("~/.local/share/meloteca/recommender/recommender_state.json")
DISCOVER_HISTORY_FILE = os.path.expanduser("~/.local/share/meloteca/recommender/discover_history.json")

class MelotecaRecommender:
    def __init__(self, library: Library, indexer: AcousticIndexer = None, fetcher: APIFetcher = None):
        self.lib = library
        self.indexer = indexer or get_indexer()
        self.fetcher = fetcher or get_fetcher()
        self._state = self._load_state()
        self._playlog_cache = None
        self._discover_history: list[dict] = self._load_discover_history()
    
    # ── ESTADO ───────────────────────────────────────────
    
    def _load_state(self) -> dict:
        if os.path.exists(STATE_FILE):
            try:
                with open(STATE_FILE) as f:
                    return json.load(f)
            except: pass
        return {
            'recently_recommended': [],  # últimas 50 keys recomendadas
            'genre_streak': {},          # racha por género
            'dislike_albums': [],        # álbumes con skip rápido
            'session_start': None,
            '_discover_strategy': 0,     # rota entre 5 estrategias (0-4)
            '_session_recommended': [],  # no repetir en la misma sesión
        }
    
    def _save_state(self):
        os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
        with open(STATE_FILE, 'w') as f:
            json.dump(self._state, f)
    
    # ── RECOMENDACIÓN PRINCIPAL ─────────────────────────
    
    def recommend(self, seed_album_key: str = None, limit: int = 20) -> list[dict]:
        """
        Recomienda álbumes. Indexa incrementalmente el seed si es necesario.
        """
        acoustic_ready = self.indexer.is_ready
        
        # Determinar seed e indexarlo si falta
        if not seed_album_key:
            seed_album_key = self._get_best_seed()
        if seed_album_key and acoustic_ready:
            alb = self.lib.albums.get(seed_album_key)
            if alb:
                self.indexer.ensure_indexed(alb)  # indexar al vuelo si falta
        if not seed_album_key:
            return self._fallback_random(limit)
        
        # ─── CAPA 1: Similitud acústica (si está disponible) ───
        acoustic_candidates = []
        if acoustic_ready:
            acoustic_candidates = self.indexer.get_similar_albums(seed_album_key, limit=100)
        
        # ─── CAPA 2: Last.fm similitud de artistas ───
        lastfm_boost = {}
        if self.fetcher.lastfm_available:
            seed_info = self._key_to_info(seed_album_key)
            if seed_info:
                similar_artists = self.fetcher.get_similar_artists(seed_info['artist'])
                for sa in similar_artists:
                    for key, alb in self.lib.albums.items():
                        if normalize(sa['name']) == normalize(alb.artist):
                            lastfm_boost[key] = sa['match'] * (0.55 if not acoustic_ready else 0.30)
        
        # ─── CAPA 3: Comportamiento ───
        behavior_scores = self._get_behavior_scores()
        
        # ─── CAPA 4: Contexto ───
        hour = datetime.now().hour
        context_profile = self._get_context_profile(hour)
        
        # ─── SCORE COMBINADO ───
        final_candidates = []
        seen = {seed_album_key}
        
        if acoustic_ready and acoustic_candidates:
            # Pipeline completo: acústica + Last.fm + comportamiento
            for key, ac_score in acoustic_candidates:
                if key in seen or not self.lib.albums.get(key):
                    continue
                seen.add(key)
                score = ac_score * 0.40
                if key in lastfm_boost:
                    score += lastfm_boost[key] * 0.20
                if key in behavior_scores:
                    score += behavior_scores[key] * 0.15
                recency = self._get_recency(key)
                score += (1.0 - min(recency, 1.0)) * 0.10
                if key in self._state['recently_recommended']:
                    score *= 0.5
                if key in self._state['dislike_albums']:
                    score *= 0.2
                final_candidates.append((key, score))
            
            # Behavior-only candidates
            for key, bh_score in behavior_scores.items():
                if key in seen or not self.lib.albums.get(key): continue
                seen.add(key)
                if bh_score > 0.3:
                    final_candidates.append((key, bh_score * 0.30))
        else:
            # Modo Last.fm + comportamiento (sin índice acústico todavía)
            # 1. Álbumes de artistas similares (Last.fm)
            for key, lf_score in sorted(lastfm_boost.items(), key=lambda x: x[1], reverse=True):
                if key in seen or not self.lib.albums.get(key):
                    continue
                seen.add(key)
                score = lf_score * 0.45
                if key in behavior_scores:
                    score += behavior_scores[key] * 0.25
                recency = self._get_recency(key)
                score += (1.0 - min(recency, 1.0)) * 0.15
                if key in self._state['dislike_albums']:
                    score *= 0.2
                final_candidates.append((key, score))
            
            # 2. Álbumes del historial que no estén cubiertos
            for key, bh_score in behavior_scores.items():
                if key in seen or not self.lib.albums.get(key): continue
                seen.add(key)
                if bh_score > 0.2:
                    final_candidates.append((key, bh_score * 0.35))
        
        # Ordenar por score
        final_candidates.sort(key=lambda x: x[1], reverse=True)
        
        # ─── CAPA 5: MMR Diversity Re-rank ───
        diverse = self._mmr_rerank(final_candidates, limit=limit, lambda_param=0.65)
        
        # Trackear recomendados
        for key, _ in diverse:
            if key not in self._state['recently_recommended']:
                self._state['recently_recommended'].append(key)
        self._state['recently_recommended'] = self._state['recently_recommended'][-50:]
        self._save_state()
        
        return self._format_results(diverse)
    
    # ── RECOMENDACIÓN "MODO DESCUBRIMIENTO" ──────────────
    
    def discover(self, limit: int = 12) -> list[dict]:
        """
        Modo descubrimiento CON ROTACIÓN DE ESTRATEGIAS.
        Cada vez que se llama, usa una estrategia diferente para máxima variedad.
        
        Estrategias (rotan en orden):
        0: Desde lo último escuchado
        1: Desde tus favoritos
        2: Contraste — género OPUESTO al último escuchado
        3: Desde tus mejor puntuados
        4: Aventura — década/género inexplorado
        """
        results = []
        seen = set()
        
        # ─── Estrategia rotativa ───
        strategy = self._state.get('_discover_strategy', 0)
        self._state['_discover_strategy'] = (strategy + 1) % 5
        
        # Álbumes ya recomendados en esta sesión (evitar repetir)
        session_recs = set(self._state.get('_session_recommended', []))
        
        # ─── HISTORIAL PERSISTENTE: keys recomendadas ALGUNA VEZ ───
        all_time_recs = self.get_all_recommended_keys()
        # Si ya recomendamos >60% de la biblioteca, resetear historial antiguo
        if len(all_time_recs) > len(self.lib.albums) * 0.6:
            # Mantener solo las últimas 200 del historial persistente
            self._discover_history = self._discover_history[-200:]
            self._save_discover_history()
            all_time_recs = self.get_all_recommended_keys()
        
        # Determinar seeds según estrategia (con fallback a la siguiente si falla)
        seeds = []
        strategy_label = ''
        
        for attempt in range(5):  # intentar hasta 5 estrategias
            current = (strategy + attempt) % 5
            
            if current == 0:
                strategy_label = 'Desde lo último que escuchaste'
                last = self._get_last_played()
                if last: seeds = [last]
            elif current == 1:
                strategy_label = 'Desde tus favoritos'
                seeds = self._get_favorite_seeds(2)
            elif current == 2:
                strategy_label = 'Algo completamente distinto'
                seeds = self._get_contrast_seeds()
            elif current == 3:
                strategy_label = 'Desde tus mejor puntuados'
                seeds = self._get_rated_seeds(2)
            else:
                strategy_label = 'Modo aventura'
                seeds = self._get_adventure_seeds()
            
            if seeds:  # encontramos seeds, salir del loop
                # Si la estrategia no fue la original, avanzar el contador a esta
                if attempt > 0:
                    self._state['_discover_strategy'] = (current + 1) % 5
                break
        
        # Si después de todo no hay seeds, usar cualquiera
        if not seeds:
            last = self._get_last_played()
            if last:
                seeds = [last]
                strategy_label = 'Desde lo último (fallback)'
            else:
                all_keys = list(self.lib.albums.keys())
                if all_keys:
                    seeds = [random.choice(all_keys)]
                    strategy_label = 'Aleatorio'
        
        # ─── Generar candidatos de cada seed ───
        # Determinar el género del seed principal para forzar diversidad
        seed_genre = None
        if seeds:
            seed_alb = self.lib.albums.get(seeds[0])
            if seed_alb:
                seed_genre = seed_alb.genre
        
        for seed_key in seeds:
            if not seed_key: continue
            # Limitar candidatos por seed para que la variedad de seeds tenga efecto
            per_seed_limit = max(4, limit // max(len(seeds), 1))
            recs = self.recommend(seed_album_key=seed_key, limit=per_seed_limit + 5)
            
            # Filtrar: no repetidos de sesión NI del historial persistente
            fresh_recs = [r for r in recs if r['key'] not in session_recs and r['key'] not in all_time_recs]
            
            # Si no hay suficientes frescos, incluir los de sesión pero seguir excluyendo históricos
            if len(fresh_recs) < 3:
                fresh_recs = [r for r in recs if r['key'] not in all_time_recs]
            
            # ─── Forzar diversidad de género vs el seed ───
            if seed_genre and strategy == 2:
                # En modo contraste, PRIORIZAR géneros diferentes
                same_genre = [r for r in fresh_recs if r.get('genre') == seed_genre]
                diff_genre = [r for r in fresh_recs if r.get('genre') != seed_genre]
                fresh_recs = diff_genre + same_genre  # diferentes primero
            
            for r in fresh_recs:
                if r['key'] not in seen and len(results) < limit:
                    results.append(r)
                    seen.add(r['key'])
        
        # ─── Completar con no-escuchados (priorizando variedad) ───
        if len(results) < limit:
            unplayed = self._get_unplayed(14)  # 2 semanas en vez de 30 días
            random.shuffle(unplayed)
            
            # Ordenar por diferencia de género vs seed_genre
            if seed_genre:
                diff_first = [(k, a) for k, a in unplayed if a.genre != seed_genre]
                same_later = [(k, a) for k, a in unplayed if a.genre == seed_genre]
                unplayed = diff_first + same_later
            
            for key, alb in unplayed:
                if key not in seen and key not in all_time_recs and len(results) < limit:
                    genre_str = f' · {alb.genre}' if alb.genre else ''
                    results.append(self._album_to_result(key, alb, score=0.45, 
                        reason=f'No lo escuchaste hace rato{genre_str}'))
                    seen.add(key)
        
        # ─── Completar con random (también variado) ───
        if len(results) < limit:
            all_keys = list(self.lib.albums.keys())
            random.shuffle(all_keys)
            for key in all_keys:
                if key not in seen and key not in all_time_recs and len(results) < limit:
                    alb = self.lib.albums.get(key)
                    if alb and alb.track_count >= 3:
                        results.append(self._album_to_result(key, alb, score=0.25, 
                            reason='Descubrí algo nuevo'))
                        seen.add(key)
        
        # ─── Guardar en sesión y en historial persistente ───
        for r in results:
            if r['key'] not in self._state['_session_recommended']:
                self._state['_session_recommended'].append(r['key'])
        self._state['_session_recommended'] = self._state['_session_recommended'][-100:]
        
        # Guardar en historial persistente (sobrevive a reinicios)
        self._add_to_history(results, strategy_label)
        
        # Guardar estrategia usada para mostrar en la UI
        for r in results:
            r['reason'] = f'{strategy_label} · {r["reason"]}'
            # Marcar si este álbum YA fue recomendado antes (estaba en histórico)
            r['is_repeat'] = r['key'] in all_time_recs
        
        self._save_state()
        return results[:limit]
    
    # ── SEED GENERATORS ──────────────────────────────────
    
    def _get_favorite_seeds(self, n: int = 2) -> list[str]:
        """N favoritos aleatorios como seeds. Las keys ya vienen normalizadas."""
        try:
            from core.userdata import get_userdata
            ud = get_userdata()
            favs = ud.get_favorites()  # list[str] — keys como "artista|album"
            if favs:
                sample = random.sample(favs, min(n, len(favs)))
                return sample  # ya vienen normalizadas del userdata
        except: pass
        return []
    
    def _get_contrast_seeds(self) -> list[str]:
        """Busca álbumes de géneros DIFERENTES al último escuchado."""
        last_key = self._get_last_played()
        if not last_key:
            return []
        
        last_alb = self.lib.albums.get(last_key)
        if not last_alb or not last_alb.genre:
            return []
        
        last_genre = last_alb.genre
        
        # Agrupar álbumes del playlog por género (excluyendo el mismo)
        playlog = self._load_playlog_dict()
        genre_albums = defaultdict(list)
        for key in playlog:
            alb = self.lib.albums.get(key)
            if alb and alb.genre and alb.genre != last_genre:
                genre_albums[alb.genre].append(key)
        
        # Elegir 1-2 géneros diferentes, priorizando los que más escuchaste
        if genre_albums:
            # Ordenar géneros por cantidad de álbumes
            sorted_genres = sorted(genre_albums.items(), key=lambda x: len(x[1]), reverse=True)
            seeds = []
            for genre, keys in sorted_genres[:3]:
                if keys:
                    seeds.append(random.choice(keys))
            return seeds[:2]
        
        return []
    
    def _get_rated_seeds(self, n: int = 2) -> list[str]:
        """Álbumes con rating ≥4 como seeds."""
        try:
            from core.userdata import get_userdata
            ud = get_userdata()
            top = ud.get_top_rated(limit=10)
            if top:
                high_rated = [k for k, stars in top if stars >= 4]
                if high_rated:
                    sample = random.sample(high_rated, min(n, len(high_rated)))
                    return sample
        except: pass
        return []
    
    def _get_adventure_seeds(self) -> list[str]:
        """Explora géneros o décadas que casi no tocaste."""
        playlog = self._load_playlog_dict()
        
        # Contar escuchas por género
        genre_counts = defaultdict(int)
        for key in playlog:
            alb = self.lib.albums.get(key)
            if alb and alb.genre:
                genre_counts[alb.genre] += 1
        
        # Contar escuchas por década
        decade_counts = defaultdict(int)
        for key in playlog:
            alb = self.lib.albums.get(key)
            if alb and alb.decade:
                decade_counts[alb.decade] += 1
        
        # Encontrar géneros en tu biblioteca que NO has escuchado (o muy poco)
        all_library_genres = defaultdict(list)
        for key, alb in self.lib.albums.items():
            if alb.genre:
                all_library_genres[alb.genre].append(key)
        
        unexplored_genres = []
        for genre, keys in all_library_genres.items():
            if genre_counts.get(genre, 0) <= 1:  # 0 o 1 escucha
                unexplored_genres.append((genre, keys))
        
        # Elegir 1-2 géneros inexplorados
        seeds = []
        if unexplored_genres:
            random.shuffle(unexplored_genres)
            for genre, keys in unexplored_genres[:2]:
                if keys:
                    seeds.append(random.choice(keys))
        
        # Si no hay géneros inexplorados, elegir décadas inexploradas
        if not seeds:
            all_decades = defaultdict(list)
            for key, alb in self.lib.albums.items():
                if alb.decade:
                    all_decades[alb.decade].append(key)
            
            unexplored_decades = []
            for decade, keys in all_decades.items():
                if decade_counts.get(decade, 0) <= 0:
                    unexplored_decades.append((decade, keys))
            
            if unexplored_decades:
                random.shuffle(unexplored_decades)
                for decade, keys in unexplored_decades[:2]:
                    if keys:
                        seeds.append(random.choice(keys))
        
        return seeds[:2]
    
    # ── HISTORIAL PERSISTENTE DE DESCUBRIMIENTOS ─────────
    
    def _load_discover_history(self) -> list[dict]:
        """Carga el historial persistente de recomendaciones."""
        if os.path.exists(DISCOVER_HISTORY_FILE):
            try:
                with open(DISCOVER_HISTORY_FILE) as f:
                    return json.load(f)
            except: pass
        return []
    
    def _save_discover_history(self):
        os.makedirs(os.path.dirname(DISCOVER_HISTORY_FILE), exist_ok=True)
        # Mantener últimas 500 recomendaciones
        self._discover_history = self._discover_history[-500:]
        with open(DISCOVER_HISTORY_FILE, 'w') as f:
            json.dump(self._discover_history, f, indent=2, ensure_ascii=False)
    
    def _add_to_history(self, results: list[dict], strategy_label: str):
        """Registra recomendaciones en el historial persistente."""
        now = datetime.now().timestamp()
        for r in results:
            self._discover_history.append({
                'key': r['key'],
                'artist': r['artist'],
                'album': r['album'],
                'strategy': strategy_label,
                'timestamp': now,
                'genre': r.get('genre', ''),
            })
        self._save_discover_history()
    
    def get_discover_history(self, limit: int = 100) -> list[dict]:
        """Devuelve el historial de descubrimientos (más recientes primero)."""
        return sorted(self._discover_history, key=lambda x: x.get('timestamp', 0), reverse=True)[:limit]
    
    def get_all_recommended_keys(self) -> set[str]:
        """Todas las keys recomendadas ALGUNA VEZ (sesión + histórico)."""
        all_keys = set(self._state.get('_session_recommended', []))
        for entry in self._discover_history:
            all_keys.add(entry['key'])
        return all_keys
    
    def mark_dislike(self, album_key: str):
        """Registrar skip/dislike para no recomendar de nuevo."""
        if album_key not in self._state['dislike_albums']:
            self._state['dislike_albums'].append(album_key)
        self._state['dislike_albums'] = self._state['dislike_albums'][-100:]
        self._save_state()
    
    def mark_like(self, album_key: str):
        """Quitar de dislikes si el usuario dio like."""
        if album_key in self._state['dislike_albums']:
            self._state['dislike_albums'].remove(album_key)
            self._save_state()
    
    # ── HELPERS ─────────────────────────────────────────
    
    def _load_playlog_dict(self) -> dict[str, float]:
        """Carga el playlog. Formato real: {"artist|album": timestamp_float}.
        Normaliza las keys para que coincidan con las de la biblioteca."""
        if self.lib.playlog_file and os.path.exists(self.lib.playlog_file):
            try:
                with open(self.lib.playlog_file) as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    # Normalizar keys para que coincidan con library.albums
                    normalized = {}
                    for key, ts in data.items():
                        if '|' in key:
                            artist, album = key.split('|', 1)
                            nkey = f"{normalize(artist)}|{normalize(album)}"
                        else:
                            nkey = normalize(key)
                        normalized[nkey] = max(normalized.get(nkey, 0), ts)
                    return normalized
                # Compatibilidad con formato antiguo (lista de entries)
                if isinstance(data, list) and data:
                    result = {}
                    for entry in data:
                        key = f"{normalize(entry.get('artist',''))}|{normalize(entry.get('album',''))}"
                        ts = entry.get('timestamp', 0)
                        if isinstance(ts, str):
                            try:
                                ts = datetime.fromisoformat(ts).timestamp() if 'T' in ts else datetime.strptime(ts, '%Y-%m-%d %H:%M:%S').timestamp()
                            except: ts = 0
                        result[key] = max(result.get(key, 0), ts)
                    return result
            except: pass
        return {}
    
    def _get_best_seed(self) -> Optional[str]:
        """Mejor seed: último escuchado > más escuchado > favorito > random."""
        # Último escuchado
        last = self._get_last_played()
        if last: return last
        
        # Álbum más frecuente en playlog
        playlog = self._load_playlog_dict()
        if playlog:
            counts = defaultdict(int)
            for key in playlog:
                counts[key] += 1
            if counts:
                return max(counts, key=counts.get)
        
        # Random de la biblioteca
        keys = list(self.lib.albums.keys())
        return random.choice(keys) if keys else None
    
    def _get_last_played(self) -> Optional[str]:
        """Devuelve la key del último álbum escuchado (mayor timestamp)."""
        playlog = self._load_playlog_dict()
        if playlog:
            latest_key = max(playlog, key=playlog.get)
            return latest_key
        return None
    
    def _get_behavior_scores(self) -> dict[str, float]:
        """Analiza playlog para generar scores de comportamiento.
        Formato real del playlog: {"artist|album": timestamp_float}.
        """
        scores = {}
        playlog = self._load_playlog_dict()
        if not playlog:
            return scores
        
        # Frecuencia normalizada
        counts = defaultdict(int)
        for key in playlog:
            counts[key] += 1
        
        max_count = max(counts.values()) if counts else 1
        for key, count in counts.items():
            scores[key] = (count / max_count) * 0.5  # 0 to 0.5
        
        # Recencia (exponential decay, half-life = 14 días)
        now = datetime.now()
        for key, ts in playlog.items():
            if not ts: continue
            try:
                dt = datetime.fromtimestamp(ts)
                days = (now - dt).days
                decay = 0.5 ** (days / 14)
                if key in scores:
                    scores[key] += decay * 0.3
            except: pass
        
        # Clamp
        return {k: min(v, 1.0) for k, v in scores.items()}
    
    def _get_recency(self, album_key: str) -> float:
        """0 = nunca escuchado, 1 = escuchado hace muy poco."""
        playlog = self._load_playlog_dict()
        if not playlog:
            return 0.0
        
        now = datetime.now()
        best = 0.0
        for key, ts in playlog.items():
            if key == album_key and ts:
                try:
                    dt = datetime.fromtimestamp(ts)
                    days = (now - dt).days
                    best = max(best, 0.5 ** (days / 14))
                except: pass
        return best
    
    def _get_context_profile(self, hour: int) -> dict:
        """Perfil de features deseables según la hora."""
        if 6 <= hour < 12:   # Mañana: chill
            return {'energy': -0.5, 'danceability': -0.3, 'acousticness': 0.5}
        elif 12 <= hour < 17: # Tarde: activo
            return {'energy': 0.3, 'danceability': 0.3}
        elif 17 <= hour < 22: # Noche: intenso
            return {'energy': 0.5, 'danceability': 0.2, 'loudness': 0.3}
        else:                  # Madrugada: oscuro/introspectivo
            return {'energy': -0.2, 'valence': -0.3, 'acousticness': 0.3}
    
    def _get_unplayed(self, days: int = 30) -> list:
        """Álbumes no escuchados en N días."""
        playlog = self._load_playlog_dict()
        cutoff = datetime.now().timestamp() - days * 86400
        
        # Álbumes escuchados recientemente
        recently_played = set()
        for key, ts in playlog.items():
            if ts and ts > cutoff:
                recently_played.add(key)
        
        unplayed = []
        for key, alb in self.lib.albums.items():
            if key not in recently_played:
                unplayed.append((key, alb))
        return unplayed
    
    def _mmr_rerank(self, candidates: list, limit: int, lambda_param: float = 0.65) -> list:
        """Maximal Marginal Relevance re-ranking para diversidad."""
        if len(candidates) <= limit:
            return candidates
        
        selected = []
        remaining = list(candidates)
        
        while remaining and len(selected) < limit:
            best_idx = 0
            best_score = -999
            
            for i, (key, relevance) in enumerate(remaining):
                # Penalizar similitud con ya seleccionados
                diversity_penalty = 0
                for sel_key, _ in selected:
                    sim = self._quick_similarity(key, sel_key)
                    diversity_penalty = max(diversity_penalty, sim)
                
                mmr = lambda_param * relevance - (1 - lambda_param) * diversity_penalty
                
                # Bonus por género diferente
                if selected and self._different_genre(key, selected):
                    mmr += 0.05
                
                if mmr > best_score:
                    best_score = mmr
                    best_idx = i
            
            selected.append(remaining.pop(best_idx))
        
        return selected
    
    def _quick_similarity(self, key_a: str, key_b: str) -> float:
        """Similitud rápida entre dos álbumes (basada en features acústicas)."""
        if not self.indexer.is_ready:
            return 0.0
        vec_a = self.indexer.get_features(key_a)
        vec_b = self.indexer.get_features(key_b)
        if vec_a is None or vec_b is None:
            return 0.0
        # Coseno simple
        dot = np.dot(vec_a, vec_b)
        norm = np.linalg.norm(vec_a) * np.linalg.norm(vec_b)
        return dot / norm if norm > 0 else 0.0
    
    def _different_genre(self, key: str, selected: list) -> bool:
        """¿El álbum es de un género distinto a los seleccionados?"""
        alb = self.lib.albums.get(key)
        if not alb: return True
        for sel_key, _ in selected:
            sel_alb = self.lib.albums.get(sel_key)
            if sel_alb and alb.genre and sel_alb.genre:
                if alb.genre == sel_alb.genre:
                    return False
        return True
    
    def _key_to_info(self, key: str) -> Optional[dict]:
        alb = self.lib.albums.get(key)
        if alb:
            return {'artist': alb.artist, 'album': alb.album}
        return None
    
    def _album_to_result(self, key: str, alb, score: float, reason: str = '') -> dict:
        return {
            'key': key,
            'artist': alb.artist,
            'album': alb.album,
            'path': alb.path,
            'score': round(score, 3),
            'reason': reason,
            'genre': alb.genre or '',
            'decade': alb.decade or '',
            'quality': alb.quality or '',
            'has_cover': alb.has_cover,
        }
    
    def _format_results(self, candidates: list) -> list[dict]:
        results = []
        for key, score in candidates:
            alb = self.lib.albums.get(key)
            if alb:
                # Determinar "razón"
                reason = f'Similar acústicamente ({score:.0%})'
                if score > 0.7:
                    reason = 'Muy similar a lo que escuchás'
                elif score > 0.5:
                    reason = 'Te podría gustar'
                results.append(self._album_to_result(key, alb, score, reason))
        return results
    
    def _fallback_random(self, limit: int) -> list[dict]:
        """Fallback cuando el índice acústico no está listo."""
        keys = list(self.lib.albums.keys())
        random.shuffle(keys)
        results = []
        for key in keys[:limit]:
            alb = self.lib.albums.get(key)
            if alb:
                results.append(self._album_to_result(key, alb, 0.0, 'Aleatorio (indexá para mejores resultados)'))
        return results


# Import numpy aquí para evitar dependencia circular
import numpy as np

# Singleton
_recommender: Optional[MelotecaRecommender] = None

def get_recommender(library: Library = None) -> MelotecaRecommender:
    global _recommender
    if _recommender is None:
        if library is None:
            library = Library()
        _recommender = MelotecaRecommender(library)
    return _recommender
