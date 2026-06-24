"""
🎵 MELOTECA MERT INDEXER — Embeddings semánticos profundos con MERT-v1-95M.
Modelo transformer pre-entrenado en 160K horas de música.
Genera vectores de 1024-dim que capturan la "esencia musical".
Solo se ejecuta UNA vez. Los embeddings se cachean en disco.
"""
import os, json, time
import numpy as np
from typing import Optional
from pathlib import Path

from core.config import get_config
from core.library import normalize, Library

FEATURES_DIR = os.path.expanduser("~/.local/share/meloteca/recommender")
MERT_FILE = os.path.join(FEATURES_DIR, "mert_embeddings.npz")

# MERT model settings
MODEL_NAME = "m-a-p/MERT-v1-95M"  # 95M params (más liviano que 330M)
SAMPLE_RATE = 24000
EMBEDDING_DIM = 768  # 12 capas × 768 dims para 95M

class MertIndexer:
    def __init__(self, music_dir: str = ""):
        cfg = get_config()
        self.music_dir = music_dir or cfg.music_dir
        os.makedirs(FEATURES_DIR, exist_ok=True)
        self._embeddings: dict[str, np.ndarray] = {}  # album_key → embedding
        self._model = None
        self._processor = None
        self._loaded = False
    
    @property
    def is_ready(self) -> bool:
        return os.path.exists(MERT_FILE)
    
    def load(self) -> bool:
        if not self.is_ready:
            return False
        try:
            data = np.load(MERT_FILE, allow_pickle=True)
            self._embeddings = data['embeddings'].item()
            self._loaded = True
            return True
        except Exception as e:
            print(f"⚠️ Error cargando MERT: {e}")
            return False
    
    def save(self):
        np.savez_compressed(MERT_FILE, embeddings=self._embeddings)
        self._loaded = True
    
    def _init_model(self):
        """Carga el modelo MERT (solo la primera vez)."""
        if self._model is not None:
            return
        
        print("📥 Cargando MERT-v1-95M desde HuggingFace...")
        try:
            from transformers import AutoModel, Wav2Vec2FeatureExtractor
            import torch
            
            self._processor = Wav2Vec2FeatureExtractor.from_pretrained(
                MODEL_NAME, trust_remote_code=True
            )
            self._model = AutoModel.from_pretrained(
                MODEL_NAME, trust_remote_code=True
            )
            
            # Usar CPU (más lento pero no necesita GPU)
            self._device = torch.device('cpu')
            self._model = self._model.to(self._device)
            self._model.eval()
            
            print(f"✅ MERT cargado ({sum(p.numel() for p in self._model.parameters())/1e6:.0f}M params)")
        except ImportError as e:
            print(f"❌ Faltan dependencias: {e}")
            print("   pip install transformers torch soundfile")
            raise
        except Exception as e:
            print(f"❌ Error cargando MERT: {e}")
            raise
    
    def extract_embedding(self, flac_path: str) -> Optional[np.ndarray]:
        """Extrae embedding MERT de un archivo FLAC."""
        try:
            import soundfile as sf
            import torch
            
            self._init_model()
            
            # Cargar audio
            audio, sr = sf.read(flac_path)
            
            # Convertir a mono si es stereo
            if len(audio.shape) > 1:
                audio = audio.mean(axis=1)
            
            # Resamplear si es necesario
            if sr != SAMPLE_RATE:
                import scipy.signal
                num_samples = int(len(audio) * SAMPLE_RATE / sr)
                audio = scipy.signal.resample(audio, num_samples)
            
            # Tomar un segmento de 30 segundos (o menos)
            max_samples = SAMPLE_RATE * 30
            if len(audio) > max_samples:
                # Tomar segmento del medio (suele ser más representativo)
                start = (len(audio) - max_samples) // 2
                audio = audio[start:start + max_samples]
            
            # Asegurar float32
            audio = audio.astype(np.float32)
            
            # Procesar con MERT
            inputs = self._processor(
                audio, 
                sampling_rate=SAMPLE_RATE, 
                return_tensors="pt"
            )
            inputs = {k: v.to(self._device) for k, v in inputs.items()}
            
            with torch.no_grad():
                outputs = self._model(**inputs, output_hidden_states=True)
            
            # Pooling: promedio sobre capas y tiempo
            # outputs.hidden_states: lista de [batch, time, dim] para cada capa
            hidden = torch.stack(outputs.hidden_states)  # [num_layers, batch, time, dim]
            # Promedio sobre capas
            layer_mean = hidden.mean(dim=0)  # [batch, time, dim]
            # Promedio sobre tiempo
            embedding = layer_mean.mean(dim=1)  # [batch, dim]
            
            vec = embedding.squeeze().cpu().numpy()
            vec = np.nan_to_num(vec, nan=0.0, posinf=0.0, neginf=0.0)
            return vec.astype(np.float32)
            
        except Exception as e:
            return None
    
    def build(self, progress_cb=None) -> int:
        """Indexa TODA la biblioteca con embeddings MERT."""
        lib = Library(self.music_dir)
        albums = list(lib.albums.values())
        total = len(albums)
        
        print(f"🔬 Construyendo embeddings MERT para {total} álbumes...")
        print(f"   Esto puede tomar 20-60 minutos en CPU.")
        
        embeddings = {}
        processed = 0
        
        for i, alb in enumerate(albums):
            key = f"{normalize(alb.artist)}|{normalize(alb.album)}"
            
            # Extraer embedding del primer track del álbum
            if alb.path and os.path.isdir(alb.path):
                flacs = sorted([f for f in os.listdir(alb.path) if f.lower().endswith('.flac')])
                if flacs:
                    fp = os.path.join(alb.path, flacs[0])
                    emb = self.extract_embedding(fp)
                    if emb is not None:
                        embeddings[key] = emb
                        processed += 1
            
            if progress_cb:
                progress_cb(i + 1, total)
            elif (i + 1) % 25 == 0:
                print(f"  {i+1}/{total} álbumes... ({processed} exitosos)")
        
        self._embeddings = embeddings
        self.save()
        
        print(f"✅ MERT embeddings: {processed}/{total} álbumes indexados")
        return processed
    
    def get_embedding(self, album_key: str) -> Optional[np.ndarray]:
        if not self._loaded:
            self.load()
        return self._embeddings.get(album_key)
    
    @property
    def album_count(self) -> int:
        if not self._loaded:
            self.load()
        return len(self._embeddings)


# Singleton
_mert_indexer: Optional[MertIndexer] = None

def get_mert_indexer(music_dir: str = "") -> MertIndexer:
    global _mert_indexer
    if _mert_indexer is None:
        _mert_indexer = MertIndexer(music_dir)
        _mert_indexer.load()
    return _mert_indexer
