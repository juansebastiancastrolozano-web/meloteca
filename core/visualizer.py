"""
🎛️ MELOTECA VISUALIZER v2 — Estela de onda continua.
Captura audio del monitor del sink PipeWire, FFT → curva suave.
"""

import threading
import time
import math
import numpy as np

# ─── Config ───
BANDS = 96          # puntos de la estela (más = más suave)
FFT_SIZE = 4096     # resolución de la FFT
RATE = 44100        # sample rate
SMOOTHING = 0.60    # suavizado exponencial (0-1)
DECAY_SPEED = 0.88  # velocidad de caída al silenciar

# ─── Estado global thread-safe ───
_state_lock = threading.Lock()
_bands = np.zeros(BANDS, dtype=np.float32)
_active = False
_running = False
_capture_thread = None


def _find_audio_device():
    """Busca el device de captura del monitor del sink PipeWire."""
    try:
        import sounddevice as sd
        devices = sd.query_devices()
        # Prioridad: "default" (monitor del sink) > "pipewire" > "pulse"
        for name_priority in ['default', 'pipewire', 'pulse']:
            for i, d in enumerate(devices):
                if d['name'] == name_priority and d['max_input_channels'] > 0:
                    return i
        # Fallback: cualquier device con entrada
        for i, d in enumerate(devices):
            if d['max_input_channels'] >= 2:
                return i
    except Exception:
        pass
    return None


def _audio_callback(indata, frames, time_info, status):
    """Callback de sounddevice: recibe audio del monitor, calcula FFT."""
    global _bands, _active

    if status:
        return

    # Convertir a mono
    if indata.ndim > 1 and indata.shape[1] > 1:
        mono = indata.mean(axis=1)
    else:
        mono = indata.flatten()

    # Verificar si hay señal real
    peak = np.abs(mono).max()
    if peak < 0.0005:
        with _state_lock:
            _active = False
        return

    with _state_lock:
        _active = True

    # Ventana Hanning + FFT
    windowed = mono * np.hanning(len(mono))
    fft = np.abs(np.fft.rfft(windowed, n=FFT_SIZE))
    freqs = np.fft.rfftfreq(FFT_SIZE, 1.0 / RATE)

    # Agrupar en bandas logarítmicas
    new_bands = np.zeros(BANDS, dtype=np.float32)
    min_freq = 25.0
    max_freq = min(RATE / 2, 18000.0)
    log_min = math.log10(min_freq)
    log_max = math.log10(max_freq)
    log_range = log_max - log_min

    for i in range(BANDS):
        f_low = 10 ** (log_min + log_range * i / BANDS)
        f_high = 10 ** (log_min + log_range * (i + 1) / BANDS)
        mask = (freqs >= f_low) & (freqs < f_high)
        if mask.any():
            new_bands[i] = fft[mask].mean()

    # Normalizar
    bmax = new_bands.max()
    if bmax > 0:
        new_bands = new_bands / bmax

    # Suavizado exponencial
    with _state_lock:
        _bands = SMOOTHING * _bands + (1.0 - SMOOTHING) * new_bands


def _capture_loop():
    """Thread de captura: abre stream del monitor, se reconecta si es necesario."""
    global _running, _active, _bands
    import sounddevice as sd

    while _running:
        dev_id = _find_audio_device()

        if dev_id is None:
            with _state_lock:
                _active = False
                _bands *= DECAY_SPEED
            time.sleep(0.5)
            continue

        try:
            with sd.InputStream(
                device=dev_id,
                channels=2,
                samplerate=RATE,
                blocksize=FFT_SIZE,
                callback=_audio_callback,
                latency='low',
            ):
                while _running:
                    time.sleep(0.1)
        except Exception:
            with _state_lock:
                _active = False
            time.sleep(0.5)


def start():
    """Inicia el hilo de captura de audio."""
    global _running, _capture_thread
    if _running:
        return
    _running = True
    _capture_thread = threading.Thread(target=_capture_loop, daemon=True)
    _capture_thread.start()


def stop():
    """Detiene el hilo de captura."""
    global _running, _capture_thread
    _running = False
    if _capture_thread:
        _capture_thread.join(timeout=1.0)
        _capture_thread = None


def get_bands() -> np.ndarray:
    """Devuelve las bandas actuales. Thread-safe."""
    global _bands, _active
    with _state_lock:
        if not _active:
            _bands *= DECAY_SPEED
        return _bands.copy()


def is_active() -> bool:
    """True si hay audio reproduciéndose."""
    with _state_lock:
        return _active
