#!/usr/bin/env python3
"""🎛️ MELOTECA — Centro de Control Musical"""
import os, sys

# Importar config para obtener el lock file correcto
from core.config import get_config

def main():
    cfg = get_config()
    lock_file = cfg.lock_file
    
    # Single instance: si ya hay una corriendo, no abrir otra
    if os.path.exists(lock_file):
        try:
            with open(lock_file) as f:
                old_pid = int(f.read().strip())
            os.kill(old_pid, 0)  # Verificar si el proceso sigue vivo
            print("Meloteca ya está abierta. Cerrála primero.")
            sys.exit(0)
        except (OSError, ValueError):
            os.remove(lock_file)
    
    # Crear lock
    os.makedirs(os.path.dirname(lock_file), exist_ok=True)
    with open(lock_file, 'w') as f:
        f.write(str(os.getpid()))
    
    try:
        if '--tui' in sys.argv:
            from ui.tui import main as tui_main
            tui_main()
        else:
            from ui.gtk_app import main as gtk_main
            gtk_main()
    finally:
        try: os.remove(lock_file)
        except: pass

if __name__ == '__main__':
    main()
