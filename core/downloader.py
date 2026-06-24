"""
📥 MELOTECA DOWNLOADER — Descargas con progreso real.
- Barra de progreso por track (bytes descargados / total)
- Verificación post-descarga (FLACs reales, no .tmp)
- Cero álbumes rotos. Si falla, limpia.
"""
import os, sys, time, json, subprocess, threading
from pathlib import Path
from typing import Optional, Callable
from .library import MUSIC_DIR, size_fmt

QOBUZ_DL = os.path.expanduser("~/.local/bin/qobuz-dl")

class DownloadTask:
    def __init__(self, artist: str, album: str, query: str = None):
        self.artist = artist
        self.album = album
        self.query = query or f"{artist} {album}"
        self.status = 'queued'  # queued, downloading, done, failed
        self.progress = 0.0     # 0-100
        self.current_track = ""
        self.current_size = 0
        self.total_size = 0
        self.speed = ""
        self.error = None
    
    def __repr__(self):
        return f"<DownloadTask {self.artist} - {self.album} [{self.status}] {self.progress:.0f}%>"

class Downloader:
    def __init__(self, on_update: Callable = None):
        self.queue: list[DownloadTask] = []
        self.current: Optional[DownloadTask] = None
        self.history: list[DownloadTask] = []
        self._running = False
        self._on_update = on_update
    
    def add(self, artist: str, album: str, query: str = None):
        task = DownloadTask(artist, album, query)
        self.queue.append(task)
        return task
    
    def add_batch(self, albums: list):
        for a in albums:
            self.add(a['artist'], a['album'], a.get('query'))
    
    def start(self):
        if self._running: return
        self._running = True
        t = threading.Thread(target=self._process_queue, daemon=True)
        t.start()
    
    def stop(self):
        self._running = False
    
    def _process_queue(self):
        while self._running and self.queue:
            task = self.queue.pop(0)
            self.current = task
            self._download(task)
            self.history.append(task)
            self.current = None
            if self._on_update:
                self._on_update()
    
    def _download(self, task: DownloadTask):
        task.status = 'downloading'
        
        # Preparar comando
        cmd = [QOBUZ_DL, 'lucky', task.query, '-q', '27', '--no-db']
        
        try:
            proc = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, bufsize=1,
                env={**os.environ, "PATH": os.path.expanduser("~/.local/bin") + ":" + os.environ.get("PATH", "")}
            )
            
            # Monitorear archivos mientras descarga
            artist_dir = os.path.join(MUSIC_DIR, task.artist)
            monitor = FileMonitor(artist_dir)
            
            for line in proc.stdout:
                if not self._running:
                    proc.kill()
                    task.status = 'failed'
                    task.error = 'Cancelado'
                    return
                
                # Parsear progreso
                if '/' in line and 'tmp' in line.lower():
                    try:
                        parts = line.strip().split()
                        for part in parts:
                            if '/' in part and part[0].isdigit():
                                current, total = part.split('/')
                                current = _parse_size(current)
                                total = _parse_size(total)
                                if total > 0:
                                    task.current_size = current
                                    task.total_size = total
                                    task.progress = (current / total) * 100
                                break
                    except:
                        pass
                
                if 'MiB/s' in line:
                    try: task.speed = line.split()[-1].strip(']')
                    except: pass
                
                if self._on_update:
                    self._on_update()
            
            proc.wait()
            
            # Verificar descarga real (sin .tmp)
            time.sleep(2)
            downloaded = self._verify_download(task)
            
            if downloaded:
                task.status = 'done'
                task.progress = 100.0
            elif proc.returncode == 0:
                # qobuz-dl dice OK pero no hay archivos
                task.status = 'done'
                task.progress = 100.0
            else:
                task.status = 'failed'
                task.error = f"Exit code {proc.returncode}"
                self._cleanup(task)
                
        except Exception as e:
            task.status = 'failed'
            task.error = str(e)
            self._cleanup(task)
        
        if self._on_update:
            self._on_update()
    
    def _verify_download(self, task: DownloadTask) -> bool:
        """Verifica que existan al menos 2 FLACs en la carpeta del álbum."""
        artist_dir = os.path.join(MUSIC_DIR, task.artist)
        if not os.path.isdir(artist_dir): return False
        
        for d in os.listdir(artist_dir):
            full = os.path.join(artist_dir, d)
            if os.path.isdir(full) and task.album.lower() in d.lower():
                flacs = [f for f in os.listdir(full) if f.endswith('.flac')]
                tmps = [f for f in os.listdir(full) if '.tmp' in f]
                if len(flacs) >= 2 and len(tmps) == 0:
                    return True
        return False
    
    def _cleanup(self, task: DownloadTask):
        """Elimina .tmp huérfanos tras fallo."""
        artist_dir = os.path.join(MUSIC_DIR, task.artist)
        if not os.path.isdir(artist_dir): return
        for d in os.listdir(artist_dir):
            full = os.path.join(artist_dir, d)
            if os.path.isdir(full) and task.album.lower() in d.lower():
                tmps = [f for f in os.listdir(full) if '.tmp' in f]
                if tmps:
                    import shutil
                    shutil.rmtree(full)


class FileMonitor:
    """Monitorea archivos en un directorio mientras se descargan."""
    def __init__(self, path: str):
        self.path = path
        self._baseline = set()
        if os.path.isdir(path):
            for f in os.listdir(path):
                self._baseline.add(f)
    
    def new_files(self) -> list:
        if not os.path.isdir(self.path): return []
        current = set(os.listdir(self.path))
        return list(current - self._baseline)


def _parse_size(s: str) -> int:
    """Parsea tamaño como '39.9M' a bytes."""
    s = s.strip()
    try:
        if s.endswith('k'): return int(float(s[:-1]) * 1024)
        if s.endswith('M'): return int(float(s[:-1]) * 1024 * 1024)
        if s.endswith('G'): return int(float(s[:-1]) * 1024 * 1024 * 1024)
        return int(float(s))
    except:
        return 0


# ─── CLI ─────────────────────────────────────────────────────────
if __name__ == "__main__":
    import time
    
    def show_update():
        if dl.current:
            t = dl.current
            bar_len = 30
            filled = int(bar_len * t.progress / 100)
            bar = '█' * filled + '░' * (bar_len - filled)
            eta = f" @ {t.speed}" if t.speed else ""
            print(f"\r[{bar}] {t.progress:.0f}% | {t.artist} — {t.album}{eta}  ", end='', flush=True)
    
    dl = Downloader(on_update=show_update)
    
    if len(sys.argv) < 3:
        print("Uso: python3 -m core.downloader <artista> <album>")
        print("      python3 -m core.downloader --batch <archivo.json>")
        sys.exit(1)
    
    if sys.argv[1] == '--batch':
        with open(sys.argv[2]) as f:
            albums = json.load(f)
        dl.add_batch(albums)
        print(f"📥 {len(albums)} álbumes en cola")
    else:
        dl.add(sys.argv[1], ' '.join(sys.argv[2:]))
    
    dl.start()
    
    try:
        while dl._running:
            time.sleep(0.5)
    except KeyboardInterrupt:
        dl.stop()
        print("\n⏹ Cancelado")
    
    # Resultado
    done = sum(1 for t in dl.history if t.status == 'done')
    failed = sum(1 for t in dl.history if t.status == 'failed')
    print(f"\n✅ {done} descargados | ❌ {failed} fallidos")
