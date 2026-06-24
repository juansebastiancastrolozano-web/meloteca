"""
🎵 MELOTECA PLAYER v5 — Cola persistente, operaciones avanzadas.
"""
import os, json, time, threading
from typing import Optional
from dataclasses import dataclass, field

try:
    import mpv as _mpv_lib
    HAS_MPV = True
except ImportError:
    HAS_MPV = False

VOLUME_FILE = os.path.expanduser("~/meloteca/data/volume.json")

@dataclass
class QueueItem:
    path: str
    title: str = ""
    artist: str = ""
    album: str = ""
    duration: int = 0

@dataclass
class PlayerState:
    playing: bool = False
    paused: bool = False
    current_title: str = ""
    current_artist: str = ""
    current_album: str = ""
    position: float = 0.0
    duration: float = 0.0
    volume: int = 80
    quality: str = ""
    queue: list = field(default_factory=list)      # list[QueueItem]
    queue_index: int = -1

class Player:
    _instance = None

    def __init__(self):
        self.state = PlayerState()
        self._mpv = None
        self._load_volume()
        if Player._instance is None and HAS_MPV:
            self._create_mpv()
        elif Player._instance is not None:
            self._mpv = Player._instance
            self._setup_events()
    
    def _create_mpv(self):
        try:
            self._mpv = _mpv_lib.MPV(
                video=False, terminal=False, quiet=True,
                volume=self.state.volume, volume_max=100,
            )
            Player._instance = self._mpv
            self._setup_events()
        except Exception as e:
            print(f"❌ mpv: {e}")
    
    def _setup_events(self):
        if not self._mpv: return
        try:
            @self._mpv.event_callback('end-file')
            def _on_end(event):
                # En python-mpv, event.data es un objeto con .reason (int)
                # reason=0 = eof (end of file), reason=1 = abort, etc.
                reason = getattr(event.data, 'reason', None) if hasattr(event, 'data') else None
                # También puede venir como dict en algunas versiones
                if reason is None and hasattr(event, 'data') and isinstance(event.data, dict):
                    reason = event.data.get('reason', '')
                if reason == 0 or reason == 'eof':
                    self._next_track()
            
            @self._mpv.event_callback('start-file')
            def _on_start(event):
                self.state.playing = True
                self.state.paused = False
            
            @self._mpv.property_observer('metadata')
            def _on_meta(_name, value):
                if value and isinstance(value, dict):
                    t = value.get('title') or value.get('TITLE', '')
                    if t: self.state.current_title = t
        except Exception as e:
            print(f"⚠️ events: {e}")
    
    def poll(self):
        if not self._mpv: return
        try:
            pos = self._mpv.time_pos
            dur = self._mpv.duration
            vol = self._mpv.volume
            title = self._mpv.media_title
            paused = self._mpv.pause
            if pos is not None: self.state.position = pos
            if dur is not None: self.state.duration = dur
            if vol is not None: self.state.volume = int(vol)
            if title: self.state.current_title = title
            if paused is not None:
                self.state.paused = paused
                self.state.playing = not paused
        except: pass
    
    # ─── COLA ─────────────────────────────────────────────
    
    def _items_from_album(self, album) -> list[QueueItem]:
        """Convierte un Album en lista de QueueItems."""
        items = []
        if album and album.path and os.path.isdir(album.path):
            flacs = sorted([os.path.join(album.path, f) for f in os.listdir(album.path) 
                          if f.lower().endswith('.flac')])
            for f in flacs:
                name = os.path.basename(f).replace('.flac','').replace('.mp3','')
                parts = name.split(' - ', 1)
                title = parts[1] if len(parts) == 2 else name
                items.append(QueueItem(
                    path=f, title=title,
                    artist=album.artist, album=album.album,
                    duration=0
                ))
        return items
    
    def play_album(self, album) -> bool:
        """Reproduce álbum (reemplaza cola)."""
        if not album or not album.path or not self._mpv: return False
        items = self._items_from_album(album)
        if not items: return False
        
        self.state.queue = items
        self.state.queue_index = 0
        self.state.current_album = album.album
        self.state.current_artist = album.artist
        if album.quality:
            self.state.quality = album.quality
        
        try:
            self._mpv.command('stop')
            time.sleep(0.03)
            self._mpv.command('playlist_clear')
            time.sleep(0.01)
            self._mpv.command('loadfile', items[0].path, 'replace')
            for item in items[1:]:
                self._mpv.command('loadfile', item.path, 'append')
            self.state.playing = True
            self.state.paused = False
        except Exception as e:
            print(f"❌ play_album: {e}")
            return False
        return True
    
    def add_to_queue(self, album) -> bool:
        """Agrega álbum al final de la cola sin interrumpir."""
        if not album or not self._mpv: return False
        items = self._items_from_album(album)
        if not items: return False
        for item in items:
            self._append_item(item)
        if not self.state.playing and len(self.state.queue) > 0:
            self.state.queue_index = 0
            self._sync_album_from_queue()
            try: self._mpv.command('playlist_play_index', '0'); self.state.playing = True
            except: pass
        return True
    
    def add_to_queue_single(self, filepath: str) -> bool:
        """Agrega un solo track a la cola."""
        if not filepath or not os.path.exists(filepath) or not self._mpv: return False
        name = os.path.basename(filepath).replace('.flac','').replace('.mp3','')
        parts = name.split(' - ', 1)
        title = parts[1] if len(parts) == 2 else name
        item = QueueItem(path=filepath, title=title)
        self._append_item(item)
        if not self.state.playing and len(self.state.queue) > 0:
            self.state.queue_index = 0
            self._sync_album_from_queue()
            try: self._mpv.command('playlist_play_index', '0'); self.state.playing = True
            except: pass
        return True
    
    def _append_item(self, item: QueueItem):
        self.state.queue.append(item)
        try: self._mpv.command('loadfile', item.path, 'append')
        except: pass
    
    def remove_from_queue(self, index: int):
        """Quita un track de la cola."""
        if 0 <= index < len(self.state.queue):
            self.state.queue.pop(index)
            if index < self.state.queue_index:
                self.state.queue_index -= 1
            elif index == self.state.queue_index:
                # Estamos quitando el track actual
                if self._mpv:
                    try: self._mpv.command('playlist_remove', str(index))
                    except: pass
                if self.state.queue_index >= len(self.state.queue):
                    self.state.playing = False
    
    def move_queue_item(self, from_idx: int, to_idx: int):
        """Reordena la cola."""
        q = self.state.queue
        if 0 <= from_idx < len(q) and 0 <= to_idx < len(q):
            item = q.pop(from_idx)
            q.insert(to_idx, item)
            # Ajustar índice actual
            if from_idx == self.state.queue_index:
                self.state.queue_index = to_idx
            elif from_idx < self.state.queue_index <= to_idx:
                self.state.queue_index -= 1
            elif to_idx <= self.state.queue_index < from_idx:
                self.state.queue_index += 1
    
    def clear_queue(self):
        self.stop()
    
    # ─── PLAYBACK ─────────────────────────────────────────
    
    def toggle_pause(self):
        if not self._mpv: return
        try:
            self._mpv.command('cycle', 'pause')
            self.state.paused = not self.state.paused
            self.state.playing = not self.state.paused
        except: pass
    
    def stop(self):
        if self._mpv:
            try: self._mpv.command('stop')
            except: pass
        self.state.playing = False
        self.state.paused = False
        self.state.queue = []
        self.state.queue_index = -1
        self.state.current_title = ""
        self.state.position = 0.0
        self.state.duration = 0.0
    
    def next(self):
        if not self._mpv: return
        try: self._mpv.command('playlist_next')
        except: pass
        if self.state.queue_index + 1 < len(self.state.queue):
            self.state.queue_index += 1
            self._sync_album_from_queue()
    
    def prev(self):
        if not self._mpv: return
        try: self._mpv.command('playlist_prev')
        except: pass
        if self.state.queue_index > 0:
            self.state.queue_index -= 1
            self._sync_album_from_queue()
    
    def seek(self, seconds: float):
        if not self._mpv: return
        try: self._mpv.command('seek', str(seconds), 'relative')
        except: pass
    
    def seek_absolute(self, position: float):
        if not self._mpv: return
        try: self._mpv.command('seek', str(position), 'absolute')
        except: pass
    
    def set_volume(self, vol: int):
        self.state.volume = max(0, min(100, vol))
        if self._mpv: self._mpv.volume = self.state.volume
        self._save_volume()
    
    def volume_up(self, d=5): self.set_volume(self.state.volume + d)
    def volume_down(self, d=5): self.set_volume(self.state.volume - d)
    
    def jump_to_track(self, idx: int):
        if not self._mpv or idx < 0 or idx >= len(self.state.queue): return
        try:
            self._mpv.command('playlist_play_index', str(idx))
            self.state.queue_index = idx
            self.state.playing = True
            self.state.paused = False
            self._sync_album_from_queue()
        except: pass
    
    def _next_track(self):
        if self.state.queue_index + 1 < len(self.state.queue):
            self.state.queue_index += 1
            self._sync_album_from_queue()
        else:
            self.state.playing = False
    
    def _sync_album_from_queue(self):
        """Actualiza current_album/artist/quality desde el QueueItem actual."""
        idx = self.state.queue_index
        q = self.state.queue
        if 0 <= idx < len(q):
            item = q[idx]
            if item.album:
                self.state.current_album = item.album
            if item.artist:
                self.state.current_artist = item.artist
    
    def _load_volume(self):
        try:
            if os.path.exists(VOLUME_FILE):
                with open(VOLUME_FILE) as f:
                    self.state.volume = json.load(f).get('volume', 80)
        except: pass
    
    def _save_volume(self):
        os.makedirs(os.path.dirname(VOLUME_FILE), exist_ok=True)
        with open(VOLUME_FILE, 'w') as f:
            json.dump({'volume': self.state.volume}, f)
    
    @property
    def progress(self) -> float:
        if self.state.duration > 0:
            return self.state.position / self.state.duration
        return 0.0
    
    def destroy(self):
        try:
            if self._mpv:
                self._mpv.command('stop')
                self._mpv.terminate()
        except: pass
        self._mpv = None
        Player._instance = None

_player: Optional[Player] = None

def get_player() -> Player:
    global _player
    if _player is None:
        _player = Player()
    return _player
