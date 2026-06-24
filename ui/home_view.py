"""
🏠 MELOTECA HOME v2 — Página de inicio enriquecida.
Stats visuales, favoritos, mejor puntuados, sin escuchar, descubrimiento.
"""
import os, random
from datetime import datetime
import gi
gi.require_version('Gtk', '4.0')
from gi.repository import Gtk, Pango, GLib

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.library import Library, fmt_duration, size_fmt
from core.player import get_player
from core.cover_art import get_cover_path
from core.config import get_config
from core.userdata import get_userdata


class HomeView(Gtk.ScrolledWindow):
    def __init__(self, library: Library, on_album_click=None):
        super().__init__()
        self.lib = library
        self.on_album_click = on_album_click
        self.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.set_vexpand(True)

        self.main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.main_box.set_margin_start(24); self.main_box.set_margin_end(24); self.main_box.set_margin_top(20)
        self.main_box.set_css_classes(['home-view'])

        cfg = get_config()
        user_name = cfg.user_name or "Melómano"
        stats = self.lib.stats()
        ud = get_userdata()

        # ─── GREETING ───
        greeting = Gtk.Label()
        hour = datetime.now().hour
        if hour < 12: saludo = "Buenos días"
        elif hour < 18: saludo = "Buenas tardes"
        else: saludo = "Buenas noches"
        greeting.set_markup(f'<span size="xx-large" weight="bold" fgcolor="#fff">{saludo}, {user_name}</span>')
        greeting.set_halign(Gtk.Align.START); greeting.set_margin_bottom(2)
        self.main_box.append(greeting)

        # ─── STATS BAR ───
        stats_bar = Gtk.Box(spacing=20)
        stats_bar.set_margin_bottom(24)
        
        stat_items_data = [
            (str(stats['albums']), 'álbumes'),
            (str(stats['tracks']), 'tracks'),
            (str(stats['artists']), 'artistas'),
            (stats['size'], 'total'),
        ]
        for value, label in stat_items_data:
            item = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            item.set_valign(Gtk.Align.CENTER)
            
            val = Gtk.Label()
            val.set_markup(f'<span size="large" weight="bold" fgcolor="#a855f7">{value}</span>')
            val.set_halign(Gtk.Align.START)
            item.append(val)
            
            lbl = Gtk.Label(label=label)
            lbl.set_css_classes(['home-subtitle']); lbl.set_halign(Gtk.Align.START)
            item.append(lbl)
            
            stats_bar.append(item)
        self.main_box.append(stats_bar)

        # ─── FAVORITOS ───
        fav_albums = self._get_favorites(ud)
        if fav_albums:
            self._add_section('Tus favoritos', fav_albums[:12], f'{ud.favorite_count} álbumes')

        # ─── RECIENTES ───
        recent = self._get_recently_played()
        if recent:
            self._add_section('Recién escuchados', recent[:12], f'últimos {len(recent)}')

        # ─── MEJOR PUNTUADOS ───
        top_rated = self._get_top_rated(ud)
        if top_rated:
            self._add_section('Mejor puntuados', top_rated[:12], f'{ud.rated_count} calificados')

        # ─── SIN ESCUCHAR ───
        unplayed = self._get_unplayed()
        if unplayed:
            self._add_section('Hace tiempo no escuchás', random.sample(unplayed, min(12, len(unplayed))), f'{len(unplayed)} olvidados')

        # ─── POR GÉNERO ───
        genres = list(self.lib.all_genres)
        random.shuffle(genres)
        shown = 0
        for genre, count in genres:
            if count < 3: continue
            albums = self.lib.by_genre(genre)
            if albums:
                genre_clean = genre.encode('ascii', 'ignore').decode('ascii') or genre
                self._add_section(genre_clean, random.sample(albums, min(10, len(albums))), f'{count} álbumes')
                shown += 1
                if shown >= 3: break

        self.set_child(self.main_box)

    # ─── DATA HELPERS ──────────────────────────────────────

    def _get_recently_played(self):
        try:
            log = self.lib._load_playlog()
            if not log: return []
            sorted_log = sorted(log.items(), key=lambda x: x[1], reverse=True)[:12]
            return [self.lib.albums[k] for k, ts in sorted_log if k in self.lib.albums]
        except:
            return []

    def _get_favorites(self, ud):
        fav_keys = ud.get_favorites()
        return [self.lib.albums[k] for k in fav_keys if k in self.lib.albums]

    def _get_top_rated(self, ud):
        rated = ud.get_top_rated(limit=12)
        return [self.lib.albums[k] for k, stars in rated if k in self.lib.albums]

    def _get_unplayed(self):
        try:
            log = self.lib._load_playlog()
            if not log: return list(self.lib.albums.values())
            now = datetime.now().timestamp()
            threshold = now - (30 * 86400)  # 30 días
            unplayed = []
            for alb in self.lib.albums.values():
                key = f"{alb.artist}|{alb.album}"
                last = log.get(key, 0)
                if last < threshold:
                    unplayed.append(alb)
            return unplayed
        except:
            return []

    # ─── UI BUILDERS ───────────────────────────────────────

    def _add_section(self, title: str, albums: list, subtitle: str = ""):
        if not albums: return

        section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        section.set_margin_bottom(28)

        # Header
        hdr = Gtk.Box(spacing=8)
        title_lbl = Gtk.Label()
        # Violet accent bullet + title
        title_lbl.set_markup(f'<span fgcolor="#a855f7" weight="bold">●</span>  <span size="large" weight="bold" fgcolor="#ddd">{GLib.markup_escape_text(title)}</span>')
        title_lbl.set_halign(Gtk.Align.START)
        hdr.append(title_lbl)

        if subtitle:
            sub = Gtk.Label(label=subtitle)
            sub.set_css_classes(['home-subtitle']); sub.set_valign(Gtk.Align.CENTER)
            hdr.append(sub)
        section.append(hdr)

        # Carrusel horizontal
        carousel = Gtk.Box(spacing=12)
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        scroller.set_kinetic_scrolling(True)
        scroller.set_child(carousel)
        section.append(scroller)

        for alb in albums[:15]:
            carousel.append(self._make_card(alb))

        self.main_box.append(section)

    def _make_card(self, album):
        """Tarjeta para carrusel horizontal."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        box.set_size_request(160, 220)
        box.set_css_classes(['home-card'])

        # Cover
        cover = Gtk.Picture()
        cover.set_size_request(160, 160)
        cover.set_css_classes(['home-cover'])
        cover.set_content_fit(Gtk.ContentFit.COVER)
        cp = get_cover_path(album.artist, album.album, album.path)
        if cp and os.path.exists(cp):
            cover.set_filename(cp)
        else:
            cover.set_icon_name('audio-x-generic-symbolic')
            cover.set_content_fit(Gtk.ContentFit.CONTAIN)
        box.append(cover)

        # Info
        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        info.set_css_classes(['home-card-info'])

        title = Gtk.Label(label=album.album[:20])
        title.set_css_classes(['home-card-title'])
        title.set_ellipsize(Pango.EllipsizeMode.END)
        title.set_halign(Gtk.Align.START); title.set_max_width_chars(16)
        info.append(title)

        artist = Gtk.Label(label=album.artist[:20])
        artist.set_css_classes(['home-card-artist'])
        artist.set_ellipsize(Pango.EllipsizeMode.END)
        artist.set_halign(Gtk.Align.START)
        info.append(artist)

        if album.year:
            year = Gtk.Label(label=str(album.year))
            year.set_css_classes(['home-card-year']); year.set_halign(Gtk.Align.START)
            info.append(year)

        box.append(info)

        gesture = Gtk.GestureClick(button=0)
        gesture.connect('pressed', lambda g, n, x, y: self._on_card_click(g, album))
        box.add_controller(gesture)

        return box

    def _on_card_click(self, gesture, album):
        btn = gesture.get_current_button()
        if btn == 1 and self.on_album_click:
            self.on_album_click(album)
        elif btn == 3:
            get_player().add_to_queue(album)
