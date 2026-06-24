#!/usr/bin/env python3
"""
🌉 ERUDITO BRIDGE — Permite a opencode controlar Meloteca.
Uso: python3 erudito_bridge.py <comando> [args...]

Comandos:
  library              — Stats de la biblioteca
  artists              — Todos los artistas con conteo
  genres               — Todos los géneros
  playlog [N]          — Últimas N escuchas
  favorites            — Favoritos
  ratings              — Mejor puntuados
  now                  — Lo que está sonando
  search <query>       — Buscar álbumes
  queue <key1> <key2>  — Cargar cola (keys: "Artista|Álbum")
  discover             — Ejecutar descubrimiento inteligente
  info <key>           — Info detallada de un álbum
"""
import sys, os, json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def main():
    if len(sys.argv) < 2:
        print(json.dumps({"error": "Sin comando. Usá: library, artists, playlog, favorites, queue, discover"}))
        return
    
    cmd = sys.argv[1]
    args = sys.argv[2:]
    
    try:
        if cmd == 'library':
            from core.library import Library
            lib = Library()
            stats = lib.stats()
            print(json.dumps(stats, ensure_ascii=False, indent=2))
        
        elif cmd == 'artists':
            from core.library import Library
            lib = Library()
            artists = {a: c for a, c in lib.all_artists_sorted}
            print(json.dumps(artists, ensure_ascii=False))
        
        elif cmd == 'genres':
            from core.library import Library
            lib = Library()
            genres = {g: c for g, c in lib.all_genres}
            print(json.dumps(genres, ensure_ascii=False))
        
        elif cmd == 'playlog':
            from core.library import Library
            lib = Library()
            n = int(args[0]) if args else 20
            try:
                with open(lib.playlog_file) as f:
                    log = json.load(f)
                sorted_log = sorted(log.items(), key=lambda x: x[1], reverse=True)[:n]
                result = []
                for key, ts in sorted_log:
                    if '|' in key:
                        artist, album = key.split('|', 1)
                        result.append({'artist': artist, 'album': album, 'timestamp': ts})
                print(json.dumps(result, ensure_ascii=False, indent=2))
            except:
                print(json.dumps([]))
        
        elif cmd == 'favorites':
            from core.userdata import get_userdata
            ud = get_userdata()
            favs = ud.get_favorites()
            print(json.dumps(favs, ensure_ascii=False))
        
        elif cmd == 'ratings':
            from core.userdata import get_userdata
            ud = get_userdata()
            top = ud.get_top_rated(limit=20)
            result = [{'key': k, 'stars': s} for k, s in top]
            print(json.dumps(result, ensure_ascii=False, indent=2))
        
        elif cmd == 'now':
            from core.player import get_player
            p = get_player()
            s = p.state
            print(json.dumps({
                'playing': s.playing,
                'artist': s.current_artist,
                'album': s.current_album,
                'title': s.current_title,
                'position': s.position,
                'duration': s.duration,
            }, ensure_ascii=False))
        
        elif cmd == 'search':
            from core.library import Library, normalize
            lib = Library()
            query = ' '.join(args)
            qn = normalize(query)
            results = []
            for key, alb in lib.albums.items():
                if qn in normalize(alb.artist) or qn in normalize(alb.album):
                    results.append({
                        'key': key,
                        'artist': alb.artist,
                        'album': alb.album,
                        'genre': alb.genre or '',
                        'year': alb.year,
                        'tracks': alb.track_count,
                    })
            results.sort(key=lambda x: x['artist'].lower())
            print(json.dumps(results[:20], ensure_ascii=False, indent=2))
        
        elif cmd == 'queue':
            from core.library import Library
            from core.player import get_player
            lib = Library()
            player = get_player()
            
            keys = args
            first = None
            loaded = 0
            for key in keys:
                if '|' not in key: continue
                artist, album = key.split('|', 1)
                alb = lib.album_info(artist, album)
                if alb:
                    if first is None:
                        first = alb
                        player.stop()
                        player.play_album(alb)
                        lib.mark_played(alb.artist, alb.album)
                    else:
                        player.add_to_queue(alb)
                    loaded += 1
            
            print(json.dumps({'loaded': loaded, 'first': f'{first.artist} — {first.album}' if first else None}, ensure_ascii=False))
        
        elif cmd == 'discover':
            from core.library import Library
            from core.recommender import get_recommender
            lib = Library()
            rec = get_recommender(lib)
            results = rec.discover(limit=8)
            print(json.dumps(results, ensure_ascii=False, indent=2))
        
        elif cmd == 'info':
            from core.library import Library
            lib = Library()
            key = ' '.join(args)
            if '|' in key:
                artist, album = key.split('|', 1)
            else:
                artist, album = key, ''
            
            alb = lib.album_info(artist, album) if album else None
            if not alb:
                # Buscar por artista parcial
                for k, a in lib.albums.items():
                    if artist.lower() in k.lower():
                        alb = a
                        break
            
            if alb:
                print(json.dumps({
                    'artist': alb.artist,
                    'album': alb.album,
                    'path': alb.path,
                    'genre': alb.genre,
                    'year': alb.year,
                    'tracks': alb.track_count,
                    'duration': alb.duration,
                    'quality': alb.quality,
                }, ensure_ascii=False, indent=2))
            else:
                print(json.dumps({'error': 'No encontrado'}))
        
        elif cmd == 'all_albums':
            from core.library import Library
            lib = Library()
            albums = []
            for key, alb in lib.albums.items():
                albums.append({
                    'key': key,
                    'artist': alb.artist,
                    'album': alb.album,
                    'genre': alb.genre or '',
                    'year': alb.year,
                })
            albums.sort(key=lambda x: x['artist'].lower())
            print(json.dumps(albums, ensure_ascii=False))
        
        else:
            print(json.dumps({'error': f'Comando desconocido: {cmd}'}))
    
    except Exception as e:
        print(json.dumps({'error': str(e)}))

if __name__ == '__main__':
    main()
