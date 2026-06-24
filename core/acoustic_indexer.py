"""
🔬 MELOTECA ACOUSTIC INDEXER — Extrae features de audio con Essentia para TODA la biblioteca.
Procesa una vez, consulta infinito. Guarda features normalizadas + matriz de similitud.
"""
import os, json, time, hashlib
import numpy as np
from pathlib import Path
from typing import Optional
from dataclasses import dataclass

from core.config import get_config
from core.library import normalize

FEATURES_DIR = os.path.expanduser("~/.local/share/meloteca/recommender")
FEATURES_FILE = os.path.join(FEATURES_DIR, "acoustic_features.npz")
SIMILARITY_FILE = os.path.join(FEATURES_DIR, "similarity_matrix.npz")
INDEX_MAP_FILE = os.path.join(FEATURES_DIR, "index_map.json")
PROGRESS_FILE = os.path.join(FEATURES_DIR, "indexer_progress.json")

# ── Feature vector structure ──────────────────────────────
# Por álbum: [bpm, danceability, key_strength, key_num, scale_num,
#              mfcc_0..mfcc_12, spectral_centroid, spectral_rolloff,
#              loudness, dynamic_complexity, onsets_rate]
FEATURE_DIM = 22

@dataclass
class AlbumFeatures:
    album_key: str  # "artist|album" normalized
    features: np.ndarray  # shape (FEATURE_DIM,)

class AcousticIndexer:
    def __init__(self, music_dir: str = ""):
        cfg = get_config()
        self.music_dir = music_dir or cfg.music_dir
        os.makedirs(FEATURES_DIR, exist_ok=True)
        self._features: dict[str, np.ndarray] = {}   # album_key → feature vector
        self._index_map: dict[str, str] = {}           # album_key → display name
        self._sim_matrix = None
        self._loaded = False
    
    # ── Carga/guardado ──────────────────────────────────
    
    def load(self) -> bool:
        """Carga features previamente indexadas."""
        if not os.path.exists(FEATURES_FILE):
            return False
        try:
            data = np.load(FEATURES_FILE, allow_pickle=True)
            self._features = data['features'].item()
            self._sim_matrix = data.get('sim_matrix', None)
            if self._sim_matrix is not None:
                self._sim_matrix = self._sim_matrix.item() if self._sim_matrix.dtype == object else self._sim_matrix
            
            if os.path.exists(INDEX_MAP_FILE):
                with open(INDEX_MAP_FILE) as f:
                    self._index_map = json.load(f)
            
            self._loaded = True
            return True
        except Exception as e:
            print(f"⚠️ Error cargando features: {e}")
            return False
    
    def save(self):
        """Guarda features a disco."""
        np.savez_compressed(FEATURES_FILE,
            features=self._features,
            sim_matrix=self._sim_matrix,
        )
        with open(INDEX_MAP_FILE, 'w') as f:
            json.dump(self._index_map, f, ensure_ascii=False)
        self._loaded = True
    
    # ── Extracción de features ──────────────────────────
    
    def extract_features_for_track(self, flac_path: str) -> Optional[np.ndarray]:
        """Extrae vector de features de un track FLAC. Carga solo 60s centrales."""
        try:
            import essentia.standard as es
            import soundfile as sf
            import scipy.signal
            
            # 1. Obtener metadata del archivo SIN cargar todo
            info = sf.info(flac_path)
            total_samples = info.frames
            sr = info.samplerate
            
            # 2. Calcular segmento de 60s desde el centro
            target_sr = 22050
            segment_secs = 60
            segment_samples = int(segment_secs * sr)
            
            if total_samples <= segment_samples:
                # Track corto: cargar completo
                audio, _ = sf.read(flac_path)
            else:
                # Cargar 60s desde el centro
                center = total_samples // 2
                start = max(0, center - segment_samples // 2)
                audio, _ = sf.read(flac_path, start=start, stop=start + segment_samples)
            
            # Convertir a mono
            if len(audio.shape) > 1:
                audio = audio.mean(axis=1)
            
            # Resamplear a 22050 si es necesario
            if sr != target_sr:
                num_samples = int(len(audio) * target_sr / sr)
                audio = scipy.signal.resample(audio.astype(np.float64), num_samples).astype(np.float32)
            else:
                audio = audio.astype(np.float32)
            
            if len(audio) < target_sr:  # menos de 1 segundo
                return None
            
            features = []
            
            # ── RITMO ──
            try:
                bpm, _, _, _, _ = es.RhythmExtractor2013()(audio)
                features.append(float(bpm or 0))
            except: features.append(0.0)
            
            # Danceability
            try:
                dance = es.Danceability()(audio)
                features.append(float(dance[0]))
            except: features.append(0.0)
            
            # ── TONALIDAD ──
            try:
                key, scale, strength = es.KeyExtractor()(audio)
                features.append(float(strength))
                features.append(float({'C':0,'C#':1,'D':2,'D#':3,'E':4,'F':5,
                    'F#':6,'G':7,'G#':8,'A':9,'A#':10,'B':11}.get(key, -1)))
                features.append(1.0 if scale == 'major' else 0.0)
            except: features.extend([0.0, -1.0, 0.0])
            
            # ── TIMBRE (MFCCs) ──
            try:
                w = es.Windowing(type='hann')
                spectrum = es.Spectrum()
                mfcc = es.MFCC()
                mfccs = []
                for frame in es.FrameGenerator(audio, frameSize=2048, hopSize=1024):
                    spec = spectrum(w(frame))
                    bands, coeffs = mfcc(spec)
                    mfccs.append(coeffs)
                if mfccs:
                    avg_mfcc = np.mean(mfccs, axis=0)  # 13 coefs
                    features.extend(avg_mfcc.tolist())
                else:
                    features.extend([0.0]*13)
            except: features.extend([0.0]*13)
            
            # ── ESPECTRAL ──
            try:
                centroid = es.Centroid()(audio)
                features.append(float(centroid))
            except: features.append(0.0)
            
            try:
                rolloff = es.RollOff()(audio)
                features.append(float(rolloff))
            except: features.append(0.0)
            
            # ── DINÁMICA ──
            try:
                loudness = es.Loudness()(audio)
                features.append(float(loudness))
            except: features.append(0.0)
            
            try:
                dyn = es.DynamicComplexity()(audio)
                features.append(float(dyn[0]))
            except: features.append(0.0)
            
            # ── ONSETS ──
            try:
                onsets = es.OnsetRate()(audio)
                features.append(float(onsets))
            except: features.append(0.0)
            
            vec = np.array(features, dtype=np.float32)
            # Reemplazar NaN/Inf
            vec = np.nan_to_num(vec, nan=0.0, posinf=0.0, neginf=0.0)
            return vec
            
        except Exception as e:
            return None
    
    def build(self, progress_cb=None) -> int:
        """Indexa TODA la biblioteca en lotes de 50 para no reventar RAM."""
        import gc
        from core.library import Library
        
        print("🔬 Construyendo índice acústico (lotes de 50)...")
        lib = Library(self.music_dir)
        albums = list(lib.albums.values())
        total = len(albums)
        
        # Cargar features existentes para no reprocesar
        self.load()
        if not self._features:
            self._features = {}
        
        album_features = self._features.copy()
        batch_size = 50
        processed = 0
        
        for i, alb in enumerate(albums):
            key = f"{normalize(alb.artist)}|{normalize(alb.album)}"
            
            # Saltar si ya está indexado
            if key in album_features:
                continue
            
            self._index_map[key] = f"{alb.artist} — {alb.album}"
            
            track_vectors = []
            if alb.path and os.path.isdir(alb.path):
                flacs = sorted([f for f in os.listdir(alb.path) if f.lower().endswith('.flac')])
                for flac_file in flacs[:3]:
                    fp = os.path.join(alb.path, flac_file)
                    vec = self.extract_features_for_track(fp)
                    if vec is not None:
                        track_vectors.append(vec)
            
            if track_vectors:
                album_features[key] = np.mean(track_vectors, axis=0)
                processed += 1
            
            # Guardar cada 50 álbumes y liberar memoria
            if (i + 1) % batch_size == 0:
                self._features = album_features
                self.save()
                gc.collect()
                print(f"  💾 {i+1}/{total} guardado ({processed} indexados)")
            
            if progress_cb:
                progress_cb(i + 1, total)
        
        # Guardado final
        self._features = album_features
        self._compute_similarity_matrix()
        self.save()
        gc.collect()
        
        print(f"✅ Índice acústico: {len(album_features)} álbumes, {FEATURE_DIM} dimensiones")
        return len(album_features)
    
    def index_album(self, album) -> bool:
        """Indexa un solo álbum (incremental). Útil tras descargar música nueva."""
        key = f"{normalize(album.artist)}|{normalize(album.album)}"
        
        # Si ya está indexado, skip
        if key in self._features:
            return True
        
        track_vectors = []
        if album.path and os.path.isdir(album.path):
            flacs = sorted([f for f in os.listdir(album.path) if f.lower().endswith('.flac')])
            for flac_file in flacs[:3]:
                fp = os.path.join(album.path, flac_file)
                vec = self.extract_features_for_track(fp)
                if vec is not None:
                    track_vectors.append(vec)
        
        if track_vectors:
            self._features[key] = np.mean(track_vectors, axis=0)
            self._index_map[key] = f"{album.artist} — {album.album}"
            self._loaded = True
            self.save()
            return True
        return False
    
    def ensure_indexed(self, album) -> bool:
        """Asegura que un álbum esté indexado (lo indexa si no)."""
        self.load()
        key = f"{normalize(album.artist)}|{normalize(album.album)}"
        if key in self._features:
            return True
        return self.index_album(album)
    
    def needs_reindex(self) -> bool:
        """¿Hay álbumes en la biblioteca sin features?"""
        from core.library import Library
        lib = Library(self.music_dir)
        self.load()
        for alb in lib.albums.values():
            key = f"{normalize(alb.artist)}|{normalize(alb.album)}"
            if key not in self._features:
                return True
        return False
    
    def _compute_similarity_matrix(self):
        """Calcula matriz de similitud coseno entre todos los álbumes."""
        if len(self._features) < 2:
            self._sim_matrix = {}
            return
        
        keys = list(self._features.keys())
        vectors = np.array([self._features[k] for k in keys])
        
        # Normalizar
        from sklearn.preprocessing import StandardScaler
        scaler = StandardScaler()
        vectors_scaled = scaler.fit_transform(vectors)
        
        # Similitud coseno
        from sklearn.metrics.pairwise import cosine_similarity
        sim = cosine_similarity(vectors_scaled)
        
        # Guardar como diccionario sparse (solo top-100 por álbum)
        self._sim_matrix = {}
        for i, key in enumerate(keys):
            # Top-100 más similares (excluyendo a sí mismo)
            scores = list(enumerate(sim[i]))
            scores.sort(key=lambda x: x[1], reverse=True)
            # Quedarse con top-100, excluir self
            top = [(keys[j], float(s)) for j, s in scores[1:101]]
            self._sim_matrix[key] = top
    
    # ── Consulta ────────────────────────────────────────
    
    def get_similar_albums(self, album_key: str, limit: int = 20) -> list[tuple[str, float]]:
        """Devuelve álbumes acústicamente similares con scores."""
        if not self._loaded:
            self.load()
        if self._sim_matrix and album_key in self._sim_matrix:
            return self._sim_matrix[album_key][:limit]
        return []
    
    def get_features(self, album_key: str) -> Optional[np.ndarray]:
        if not self._loaded:
            self.load()
        return self._features.get(album_key)
    
    @property
    def is_ready(self) -> bool:
        return os.path.exists(FEATURES_FILE)
    
    @property
    def album_count(self) -> int:
        if not self._loaded:
            self.load()
        return len(self._features)


# ── Singleton ──
_indexer: Optional[AcousticIndexer] = None

def get_indexer(music_dir: str = "") -> AcousticIndexer:
    global _indexer
    if _indexer is None:
        _indexer = AcousticIndexer(music_dir)
        _indexer.load()
    return _indexer
