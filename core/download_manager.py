"""
📥 DOWNLOAD MANAGER — Cola secuencial con estado persistente en JSON.
"""
import os, subprocess, threading, time, json

QOBUZ_DL = os.path.expanduser("~/.local/bin/qobuz-dl")
LOGDIR = os.path.expanduser("~/meloteca/data/logs")
STATE_FILE = os.path.expanduser("~/meloteca/data/dl_state.json")
LOCK_FILE = os.path.expanduser("~/meloteca/data/dl_worker.lock")

class DownloadManager:
    _instance = None
    
    def __init__(self):
        self.queue = []
        self.current = None
        self.history = []
        self._running = False
        os.makedirs(LOGDIR, exist_ok=True)
        self._load_state()
    
    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance
    
    def _load_state(self):
        try:
            if os.path.exists(STATE_FILE):
                with open(STATE_FILE) as f:
                    data = json.load(f)
                    self.queue = data.get('queue', [])
                    self.current = data.get('current', None)
                    self.history = data.get('history', [])
                # Si hay cola o descarga en progreso, arrancar worker
                if (self.queue or self.current) and not self._running:
                    self._start_worker()
        except: pass
    
    def _save_state(self):
        try:
            with open(STATE_FILE, 'w') as f:
                json.dump({
                    'queue': self.queue,
                    'current': self.current,
                    'history': self.history[-50:],
                }, f)
        except: pass
    
    def _acquire_lock(self):
        if os.path.exists(LOCK_FILE):
            try:
                with open(LOCK_FILE) as f:
                    old_pid = int(f.read().strip())
                os.kill(old_pid, 0)  # Verificar si sigue vivo
                return False  # Ya hay un worker corriendo
            except (OSError, ValueError):
                os.remove(LOCK_FILE)
        with open(LOCK_FILE, 'w') as f:
            f.write(str(os.getpid()))
        return True
    
    def _release_lock(self):
        try:
            if os.path.exists(LOCK_FILE):
                with open(LOCK_FILE) as f:
                    if int(f.read().strip()) == os.getpid():
                        os.remove(LOCK_FILE)
        except: pass
    
    def download(self, query: str):
        self.queue.append(query)
        self._save_state()
        self._start_worker()
    
    def _start_worker(self):
        if self._running: return
        if not self._acquire_lock(): return
        self._process_queue()
    
    def _process_queue(self):
        if self._running: return
        self._running = True
        
        def _worker():
            while self.queue:
                query = self.queue.pop(0)
                self.current = {'query': query, 'status': 'Descargando', 'progress': 0, 'detail': 'Iniciando...'}
                self._save_state()
                
                logfile = os.path.join(LOGDIR, f'{query.replace(" ", "_")}.log')
                
                try:
                    cmd = [QOBUZ_DL, 'lucky', query, '-q', '27', '--no-db']
                    with open(logfile, 'w') as f:
                        proc = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT,
                                               start_new_session=True,
                                               env={**os.environ, "PATH": os.path.expanduser("~/.local/bin") + ":" + os.environ.get("PATH", "")})
                    
                    last_size = 0
                    while proc.poll() is None:
                        time.sleep(0.3)
                        try:
                            if os.path.exists(logfile):
                                size = os.path.getsize(logfile)
                                if size > last_size:
                                    with open(logfile) as lf:
                                        content = lf.read()
                                        lines = content.strip().split('\n')
                                        if lines:
                                            last = lines[-1]
                                            # Extraer nombre de track si aparece
                                            track = ''
                                            if '.flac' in last or '.tmp' in last:
                                                # Intentar extraer nombre de archivo
                                                parts = last.split('/')
                                                for p in parts:
                                                    if '.flac' in p or '.tmp' in p:
                                                        track = p.strip()
                                                        break
                                            # Progreso
                                            pct = 0
                                            if '/' in last:
                                                try:
                                                    parts = last.split('/')
                                                    curr_str = parts[0].split()[-1].strip()
                                                    total_str = parts[1].split()[0].strip()
                                                    curr = float(curr_str.replace('M','').replace('K','').replace('G',''))
                                                    total = float(total_str.replace('M','').replace('K','').replace('G',''))
                                                    if 'M' in curr_str.upper(): curr *= 1024*1024
                                                    elif 'K' in curr_str.upper(): curr *= 1024
                                                    elif 'G' in curr_str.upper(): curr *= 1024*1024*1024
                                                    if 'M' in total_str.upper(): total *= 1024*1024
                                                    elif 'K' in total_str.upper(): total *= 1024
                                                    elif 'G' in total_str.upper(): total *= 1024*1024*1024
                                                    if total > 0:
                                                        pct = min(curr / total, 0.99)
                                                except: pass
                                            self.current['detail'] = track if track else last[-100:]
                                            if pct > 0:
                                                self.current['progress'] = pct
                                    last_size = size
                            self._save_state()
                        except: pass
                    
                    self.current['progress'] = 1.0
                    self.current['status'] = 'Completado' if proc.returncode == 0 else 'Error'
                    self.current['detail'] = ''
                    self.history.append(dict(self.current))
                    self.current = None
                    self._save_state()
                    
                except Exception as e:
                    if self.current:
                        self.current['status'] = 'Error'
                        self.current['detail'] = str(e)[:100]
                        self.history.append(dict(self.current))
                        self.current = None
                    self._save_state()
            
            self._running = False
            self._release_lock()
            self._save_state()
        
        threading.Thread(target=_worker, daemon=True).start()
    
    def _save_state(self):
        try:
            with open(STATE_FILE, 'w') as f:
                json.dump({
                    'queue': self.queue,
                    'current': self.current,
                    'history': self.history[-50:],
                }, f)
        except: pass
    
    def download(self, query: str):
        self.queue.append(query)
        self._save_state()
        if not self._running:
            self._process_queue()
    
    def _process_queue(self):
        if self._running: return
        self._running = True
        
        def _worker():
            while self.queue:
                query = self.queue.pop(0)
                self.current = {'query': query, 'status': 'Descargando', 'progress': 0, 'detail': 'Iniciando...'}
                self._save_state()
                
                logfile = os.path.join(LOGDIR, f'{query.replace(" ", "_")}.log')
                
                try:
                    cmd = [QOBUZ_DL, 'lucky', query, '-q', '27', '--no-db']
                    with open(logfile, 'w') as f:
                        proc = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT,
                                               start_new_session=True,
                                               env={**os.environ, "PATH": os.path.expanduser("~/.local/bin") + ":" + os.environ.get("PATH", "")})
                    
                    last_size = 0
                    while proc.poll() is None:
                        time.sleep(0.4)
                        try:
                            if os.path.exists(logfile):
                                size = os.path.getsize(logfile)
                                if size > last_size:
                                    with open(logfile) as lf:
                                        lines = lf.read().strip().split('\n')
                                        if lines:
                                            last = lines[-1]
                                            self.current['detail'] = last[-120:]
                                            if '/' in last:
                                                try:
                                                    parts = last.split('/')
                                                    curr_str = parts[0].split()[-1].strip()
                                                    total_str = parts[1].split()[0].strip()
                                                    curr = float(curr_str.replace('M','').replace('K','').replace('G',''))
                                                    total = float(total_str.replace('M','').replace('K','').replace('G',''))
                                                    # Ajustar unidades
                                                    if 'M' in curr_str.upper(): curr *= 1024*1024
                                                    elif 'K' in curr_str.upper(): curr *= 1024
                                                    elif 'G' in curr_str.upper(): curr *= 1024*1024*1024
                                                    if 'M' in total_str.upper(): total *= 1024*1024
                                                    elif 'K' in total_str.upper(): total *= 1024
                                                    elif 'G' in total_str.upper(): total *= 1024*1024*1024
                                                    if total > 0:
                                                        self.current['progress'] = min(curr / total, 0.99)
                                                except: pass
                                    last_size = size
                            self._save_state()
                        except: pass
                    
                    self.current['progress'] = 1.0
                    self.current['status'] = 'Completado' if proc.returncode == 0 else 'Error'
                    self.current['detail'] = ''
                    self.history.append(dict(self.current))
                    self.current = None
                    self._save_state()
                    
                except Exception as e:
                    if self.current:
                        self.current['status'] = 'Error'
                        self.current['detail'] = str(e)[:100]
                        self.history.append(dict(self.current))
                        self.current = None
                    self._save_state()
            
            self._running = False
            self._save_state()
        
        threading.Thread(target=_worker, daemon=True).start()
