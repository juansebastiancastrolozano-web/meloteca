"""
🔍 MELOTECA INTEGRITY — Detecta álbumes rotos, incompletos, corruptos.
"""
import os
from typing import List, Dict
from .library import Library, MUSIC_DIR, size_fmt, normalize

class IntegrityCheck:
    def __init__(self, library: Library = None):
        self.lib = library or Library()
    
    def scan(self) -> Dict:
        """Escanea la biblioteca y clasifica cada álbum."""
        issues = {
            'broken': [],     # Tiene .tmp huérfanos o archivos corruptos
            'incomplete': [], # Muy pocos tracks para ese artista/contexto
            'empty': [],      # Carpeta vacía o solo cover
            'suspicious': [], # 1 solo track (probablemente descarga fallida)
        }
        
        for root, dirs, files in os.walk(MUSIC_DIR):
            # Detectar carpeta de álbum
            flacs = [f for f in files if f.endswith('.flac')]
            tmps = [f for f in files if '.tmp' in f]
            covers = [f for f in files if f in ('cover.jpg', 'folder.jpg')]
            other = [f for f in files if f not in flacs + tmps + covers]
            
            if not flacs and not tmps:
                continue  # no es un álbum
            
            rel_path = root.replace(MUSIC_DIR, '').strip('/')
            parts = rel_path.split('/')
            if len(parts) < 2:
                continue
            
            artist_dir, album_dir = parts[0], parts[1]
            size = sum(os.path.getsize(os.path.join(root, f)) for f in flacs + tmps 
                      if os.path.exists(os.path.join(root, f)))
            
            entry = {
                'artist': artist_dir, 'album': album_dir, 'path': root,
                'flacs': len(flacs), 'tmps': len(tmps), 'size': size_fmt(size),
            }
            
            if tmps:
                issues['broken'].append({**entry, 'reason': f"Tiene {len(tmps)} archivos .tmp huérfanos"})
            elif not flacs:
                issues['empty'].append({**entry, 'reason': "Carpeta sin archivos FLAC"})
            elif len(flacs) == 1:
                issues['suspicious'].append({**entry, 'reason': "Solo 1 track (¿descarga fallida?)"})
            elif len(flacs) <= 2 and len(other) <= 2:
                # Podría ser un single/EP legítimo, o incompleto
                # Solo marcar si el artista tiene otros álbumes con más tracks
                artist_key = normalize(artist_dir)
                other_albums = [a for a in self.lib.albums.values() 
                               if normalize(a['artist']) == artist_key]
                avg_tracks = sum(a['track_count'] for a in other_albums) / len(other_albums) if other_albums else 0
                if avg_tracks > 6:
                    issues['incomplete'].append({**entry, 
                        'reason': f"Solo {len(flacs)} tracks (promedio del artista: {avg_tracks:.0f})"})
        
        return issues
    
    def report(self) -> str:
        issues = self.scan()
        lines = []
        total_issues = sum(len(v) for v in issues.values())
        
        if total_issues == 0:
            lines.append("✅ ¡Biblioteca impecable! Cero álbumes rotos.")
            return '\n'.join(lines)
        
        for category, title, icon in [
            ('broken', '🗑 ROTOS (.tmp huérfanos)', '🔴'),
            ('empty', '📭 VACÍOS', '🟡'),
            ('suspicious', '⚠️ SOSPECHOSOS (1 solo track)', '🟠'),
            ('incomplete', '📉 INCOMPLETOS (pocos tracks)', '🟣'),
        ]:
            items = issues[category]
            if not items: continue
            lines.append(f"\n{icon} {title}: {len(items)}")
            for item in items[:10]:
                lines.append(f"   {item['artist']} — {item['album']}")
                lines.append(f"      {item['reason']} | {item['size']}")
        
        lines.append(f"\n📊 Total: {total_issues} problemas encontrados.")
        return '\n'.join(lines)


if __name__ == "__main__":
    import sys
    check = IntegrityCheck()
    
    if '--fix' in sys.argv:
        issues = check.scan()
        for category in ['broken']:
            for item in issues[category]:
                import shutil
                print(f"🗑 Eliminando: {item['path']}")
                shutil.rmtree(item['path'])
        print("✅ Álbumes rotos eliminados. Reindexá con: python3 -m core.library build")
    else:
        print(check.report())
