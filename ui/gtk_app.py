#!/usr/bin/env python3
"""
🎛️ MELOTECA v5 — Spotify para amantes del álbum.
GTK4 + libmpv. Cola avanzada, menú contextual, atajos, historial.
"""
import os, sys, json, math, random, threading, time
from pathlib import Path
from datetime import datetime

import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Gdk', '4.0')
gi.require_version('GLib', '2.0')
from gi.repository import Gtk, Gdk, GLib, Pango

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.library import Library, size_fmt, fmt_duration
from core.player import get_player, PlayerState, QueueItem
from core.cover_art import get_cover_path, get_cover_full
from core.config import get_config
from core.userdata import get_userdata, album_key

CSS = """
window, .main-bg { background: #080808; }
.sidebar { background: #080808; border-right: 1px solid #111; }
.content { background: #0c0c0c; }
.queue-panel { background: #080808; border-left: 1px solid #111; }

.sidebar-logo { font-size: 15px; font-weight: 900; color: #a855f7; }
.sidebar-subtitle { font-size: 10px; color: #3a3a3a; margin-top: 1px; }

.sidebar-nav-btn {
    background: transparent; color: #5a5a5a; border: none;
    padding: 6px 16px; font-size: 12px; border-radius: 6px;
    transition: all 0.15s ease;
}
.sidebar-nav-btn:hover { background: #0d0d0d; color: #a5a5a5; }

.sidebar-section-label {
    font-size: 9px; font-weight: 700; color: #3a3a3a; 
    padding: 12px 16px 4px 16px; letter-spacing: 1.5px; text-transform: uppercase;
}
.sidebar-header { font-size: 10px; color: #3a3a3a; padding: 6px 12px; }

.sidebar-tabs {
    background: #0a0a0a; border-radius: 8px; margin: 8px 12px;
    padding: 3px;
}
.sidebar-tab {
    background: transparent; color: #555; border: none;
    padding: 5px 0; font-size: 11px; border-radius: 6px;
    transition: all 0.15s ease;
}
.sidebar-tab:hover { color: #999; }
.sidebar-tab.active { background: #1a1028; color: #a855f7; }

.genre-item, .artist-item { 
    background: transparent; color: #666; border: none; 
    padding: 5px 16px; font-size: 11px; border-radius: 0; 
    transition: all 0.1s ease;
}
.genre-item:hover, .artist-item:hover { background: #0a0a0a; color: #999; }
.genre-item .count, .artist-item .count { font-size: 10px; color: #2a2a2a; margin-left: 4px; }

.search-entry { background: #0d0d0d; border: 1px solid #1a1a1a; border-radius: 20px; padding: 8px 16px; font-size: 13px; color: #ccc; margin: 12px 16px 8px 16px; }
.search-entry:focus { border-color: #a855f7; }

.album-card { 
  background: #111; border-radius: 10px; padding: 0;
  transition: all 0.2s ease;
}
.album-card:hover { background: #1d1d1d; }
.album-card .cover { 
  border-radius: 10px 10px 0 0; 
  background: #151515; 
  min-width: 160px; min-height: 160px;
  border: none;
  transition: opacity 0.15s ease;
}
.album-card:hover .cover { opacity: 0.9; }
.album-card .title { font-size: 13px; font-weight: 700; color: #eee; }
.album-card .artist { font-size: 11px; color: #999; }
.album-card .info { font-size: 10px; color: #666; }
.album-card .year-badge { background: #a855f7; color: #000; font-size: 9px; font-weight: 700; padding: 1px 6px; border-radius: 8px; }

.detail-cover { border-radius: 8px; background: #151515; min-width: 250px; min-height: 250px; }
.detail-artist { font-size: 13px; color: #a855f7; font-weight: 600; }
.detail-album { font-size: 28px; font-weight: 900; color: #fff; margin-top: 4px; }
.detail-meta { font-size: 12px; color: #888; margin-top: 4px; }
.quality-badge { background: #1a1028; color: #a855f7; font-size: 10px; font-weight: 700; padding: 2px 8px; border-radius: 10px; }

.track-row { background: transparent; border-radius: 4px; padding: 6px 12px; margin: 1px 0; transition: background 0.1s; }
.track-row:hover { background: #141414; }
.track-row .track-num { font-size: 11px; color: #555; min-width: 24px; }
.track-row .track-title { font-size: 13px; color: #bbb; }
.track-row .track-dur { font-size: 11px; color: #555; }
.track-row.playing { background: #1a1028; }
.track-row.playing .track-title { color: #a855f7; }

listview, listbox, .tracklist, viewport { background: #0c0c0c; }
.tracklist row { background: transparent; }

/* ─── HOME ─── */
.home-view { background: #0c0c0c; }
.home-subtitle { font-size: 13px; color: #888; margin-bottom: 4px; }
.home-section-title { font-size: 20px; font-weight: 700; color: #ddd; margin-bottom: 6px; }

.home-card { 
  background: #111; border-radius: 10px; padding: 0;
  transition: all 0.2s ease;
}
.home-card:hover { background: #1d1d1d; }

.home-cover { 
  border-radius: 10px 10px 0 0; 
  background: #151515; 
  min-width: 160px; min-height: 160px;
  transition: opacity 0.15s ease;
}
.home-card:hover .home-cover { opacity: 0.85; }

.home-stat-icon { font-size: 16px; }

.home-card-info {
  padding: 8px 10px 10px 10px;
}

.home-card-title { 
  font-size: 13px; font-weight: 700; color: #eee; 
  margin-bottom: 2px;
}
.home-card-artist { font-size: 11px; color: #999; }

.home-card-year {
  font-size: 10px; color: #a855f7; font-weight: 600;
  margin-top: 2px;
}


.queue-row { background: transparent; border-radius: 4px; padding: 5px 6px; margin: 1px 4px; transition: background 0.1s; }
.queue-row:hover { background: #151515; }
.queue-row .q-index { font-size: 10px; color: #555; min-width: 16px; }
.queue-row .q-title { font-size: 11px; color: #bbb; }
.queue-row .q-artist { font-size: 10px; color: #666; }
.queue-row .q-remove { background: transparent; color: #555; border: none; font-size: 13px; padding: 2px 6px; border-radius: 4px; min-width: 22px; min-height: 20px; }
.queue-row .q-remove:hover { background: #331111; color: #f55; }
.queue-row .q-move { background: transparent; color: #444; border: none; font-size: 10px; padding: 2px 5px; border-radius: 4px; min-width: 20px; min-height: 16px; }
.queue-row .q-move:hover { background: #1a1a1a; color: #a855f7; }
.queue-row.current { background: #161b22; }
.queue-row.current .q-title { color: #a855f7; }
.queue-row.drop-target { border-top: 2px solid #a855f7; margin-top: 0; }

.player-bar { background: #0a0a0a; border-top: 1px solid #1a1a1a; padding: 10px 14px; }
.player-bar .now-title { font-size: 13px; font-weight: 700; color: #ddd; }
.player-bar .now-artist { font-size: 11px; color: #888; }
.player-bar .now-cover { border-radius: 4px; }
.player-bar .time-label { font-size: 10px; color: #666; font-family: monospace; }

.player-btn { background: transparent; color: #bbb; border: none; font-size: 17px; padding: 5px 9px; border-radius: 50%; transition: all 0.15s ease; min-width: 32px; min-height: 32px; }
.player-btn:hover { background: #1a1a1a; color: #fff; }
.play-btn-violet { background: transparent; color: #a855f7; border: none; font-size: 22px; padding: 4px 9px; border-radius: 50%; transition: all 0.15s ease; }
.play-btn-violet:hover { background: #1a1028; color: #c084fc; }
.icon-btn { background: transparent; color: #999; border: none; font-size: 15px; padding: 5px; border-radius: 50%; min-width: 30px; min-height: 30px; transition: all 0.15s; }
.icon-btn:hover { background: #1a1a1a; color: #fff; }

.play-btn-big { background: #a855f7; color: #000; border: none; font-size: 15px; font-weight: 700; padding: 10px 28px; border-radius: 24px; letter-spacing: 1px; transition: all 0.2s ease; }
.play-btn-big:hover { background: #c084fc; transform: scale(1.04); }
.play-btn-big:active { background: #9333ea; transform: scale(0.98); }

.progress-bar trough { background: #1a1a1a; border-radius: 2px; min-height: 4px; }
.progress-bar highlight { background: #a855f7; border-radius: 2px; min-height: 4px; }
.volume-bar trough { background: #1a1a1a; border-radius: 2px; min-height: 4px; }
.volume-bar highlight { background: #a855f7; border-radius: 2px; min-height: 4px; }
.volume-label { font-size: 10px; color: #a855f7; font-family: monospace; min-width: 28px; }
.volume-btn { background: transparent; color: #888; border: none; font-size: 14px; padding: 2px; }

.back-btn { background: transparent; color: #a855f7; border: 1px solid #333; padding: 4px 12px; border-radius: 16px; font-size: 11px; margin: 8px; }
.back-btn:hover { background: #1a1028; }

.menu-item { background: transparent; color: #ccc; border: none; padding: 6px 14px; font-size: 12px; border-radius: 4px; }
.menu-item:hover { background: #1a1a1a; color: #a855f7; }

.history-row { background: transparent; border-radius: 3px; padding: 3px 10px; margin: 1px 4px; }
.history-row:hover { background: #111; }

.download-item {
  background: #111; border-radius: 6px;
  padding: 8px 12px; margin: 2px 0;
}
.download-item .dl-title { font-size: 12px; color: #ccc; }
.download-item .dl-status { font-size: 11px; color: #888; }
.download-item progress { background: #1a1a1a; color: #a855f7; border-radius: 2px; min-height: 4px; }
.download-item progress trough { background: #1a1a1a; border-radius: 2px; min-height: 4px; }
.download-item progress highlight { background: #a855f7; border-radius: 2px; min-height: 4px; }

.chat-view { background: #0c0c0c; color: #ccc; font-size: 13px; }
.chat-view text { background: #0c0c0c; color: #ccc; }
.history-row .h-date { font-size: 10px; color: #555; min-width: 70px; }
.history-row .h-album { font-size: 11px; color: #bbb; }
.history-row .h-artist { font-size: 10px; color: #666; }

/* ─── ONBOARDING ─── */
.onboarding-bg { background: #0c0c0c; }
.onboarding-card { 
    background: #111; border: 1px solid #1a1a1a; border-radius: 16px; padding: 40px; 
}
.onboarding-title { font-size: 32px; font-weight: 900; color: #a855f7; }
.onboarding-subtitle { font-size: 14px; color: #888; margin-top: 6px; }
.onboarding-label { font-size: 12px; font-weight: 700; color: #999; margin-top: 24px; margin-bottom: 6px; letter-spacing: 1px; }
.onboarding-entry {
    background: #151515; border: 1px solid #222; border-radius: 10px;
    padding: 12px 16px; font-size: 15px; color: #ccc;
}
.onboarding-entry:focus { border-color: #a855f7; }
.onboarding-folder-btn {
    background: #151515; border: 1px solid #222; border-radius: 10px;
    padding: 12px 16px; font-size: 13px; color: #888;
}
.onboarding-folder-btn:hover { border-color: #a855f7; color: #ccc; }
.onboarding-folder-btn.active { border-color: #a855f7; color: #ccc; }
.onboarding-start-btn {
    background: #a855f7; color: #000; border: none;
    font-size: 16px; font-weight: 700; padding: 14px 40px; 
    border-radius: 28px; margin-top: 32px; letter-spacing: 1px;
}
.onboarding-start-btn:hover { background: #c084fc; }
.onboarding-start-btn:disabled { background: #333; color: #666; }
.onboarding-error { font-size: 11px; color: #f87171; margin-top: 8px; }
.onboarding-hint { font-size: 11px; color: #555; margin-top: 4px; }

/* ─── FAVORITOS & RATING ─── */
.fav-btn {
    background: rgba(0,0,0,0.5); color: #555; border: none;
    font-size: 18px; padding: 2px 6px; border-radius: 50%;
    min-width: 28px; min-height: 28px;
    transition: all 0.15s ease;
}
.fav-btn:hover { background: rgba(0,0,0,0.7); color: #a855f7; }
.fav-btn.active { color: #a855f7; }
.fav-btn.active:hover { color: #c084fc; }

.star-btn {
    background: transparent; color: #333; border: none;
    font-size: 16px; padding: 1px 2px;
    transition: all 0.1s ease;
}
.star-btn:hover { color: #a855f7; }
.star-btn.active { color: #a855f7; }
.star-btn.active:hover { color: #c084fc; }

.rating-box { margin-top: 8px; }

/* ─── FILTER CHIPS ─── */
.filter-chips { margin: 6px 16px 0 16px; }
.filter-chip {
    background: #111; color: #777; border: 1px solid #1a1a1a;
    border-radius: 14px; padding: 4px 12px; font-size: 11px;
    transition: all 0.15s ease;
}
.filter-chip:hover { background: #1a1a1a; color: #ccc; border-color: #333; }
.filter-chip.active { background: #1a1028; color: #a855f7; border-color: #a855f7; }

/* ─── PROGRESS BAR ─── */
.index-progress {
    background: #0d0d0d; border-bottom: 1px solid #1a1a1a;
    padding: 6px 16px;
}
.index-progress label { font-size: 11px; color: #888; margin-right: 10px; }
.index-progress-bar trough { background: #151515; border-radius: 2px; min-height: 3px; }
.index-progress-bar progress { background: #a855f7; border-radius: 2px; min-height: 3px; }

/* ─── REFRESH BUTTON ─── */
.refresh-btn {
    background: transparent; color: #888; border: 1px solid #222;
    border-radius: 50%; padding: 4px 8px; font-size: 14px;
    min-width: 28px; min-height: 28px;
    transition: all 0.2s ease;
}
.refresh-btn:hover { background: #1a1a1a; color: #a855f7; border-color: #a855f7; }
.refresh-btn.spinning { animation: none; color: #a855f7; }

/* ─── FULLSCREEN ─── */
.fullscreen-overlay { background: #050505; }
.fullscreen-cover-shadow {
    box-shadow: 0 4px 32px rgba(0,0,0,0.6);
    border-radius: 8px;
}
.fullscreen-title { color: #fff; font-size: 24px; font-weight: 700; }
.fullscreen-artist { color: #a855f7; font-size: 14px; font-weight: 500; }
.fullscreen-controls { 
    background: transparent; 
    padding: 12px 40px 10px 40px; 
}
.fs-btn { background: transparent; color: #999; border: none; font-size: 15px; padding: 8px 10px; border-radius: 50%; transition: all 0.15s; }
.fs-btn:hover { background: #1a1a1a; color: #fff; }
.fs-play { color: #fff; font-size: 19px; }
.fs-play:hover { color: #a855f7; }
.fs-exit { 
    color: #444; font-size: 18px; padding: 8px 12px; 
}
.fs-exit:hover { color: #fff; background: transparent; }

/* ─── TOAST ─── */
#toast-box {
    background: rgba(20, 16, 40, 0.92);
    border: 1px solid #a855f7;
    border-radius: 14px;
}
"""

# ═══════════════ ALBUM CARD ═══════════════

class AlbumCard(Gtk.Box):
    """Tarjeta de album con overlay de favorito."""
    def __init__(self, album, on_click=None, library=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, css_classes=['album-card'])
        self.album = album
        self.on_click = on_click
        self.lib = library
        self.set_size_request(160, 220)
        self.set_halign(Gtk.Align.START)
        self._key = album_key(album.artist, album.album)
        self._ud = get_userdata()
        
        # Cover con overlay de corazón
        overlay = Gtk.Overlay()
        overlay.set_size_request(160, 160)
        
        self.cover = Gtk.Image()
        self.cover.set_size_request(160, 160)
        self.cover.set_pixel_size(160)
        self.cover.set_css_classes(['cover'])
        cp = get_cover_path(album.artist, album.album, album.path)
        if cp and os.path.exists(cp):
            self.cover.set_from_file(cp)
        else:
            self.cover.set_from_icon_name('audio-x-generic-symbolic')
        overlay.set_child(self.cover)
        
        # Botón de favorito (esquina superior derecha)
        self.fav_btn = Gtk.Button()
        self.fav_btn.set_css_classes(['fav-btn'])
        self.fav_btn.set_halign(Gtk.Align.END)
        self.fav_btn.set_valign(Gtk.Align.START)
        self.fav_btn.set_margin_top(4); self.fav_btn.set_margin_end(4)
        self._update_fav_icon()
        self.fav_btn.connect('clicked', self._on_fav_clicked)
        overlay.add_overlay(self.fav_btn)
        
        self.append(overlay)
        
        # Info
        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        info.set_margin_start(8); info.set_margin_end(8); info.set_margin_top(6); info.set_margin_bottom(8)
        
        title_box = Gtk.Box(spacing=4)
        t = Gtk.Label(label=album.album[:22], css_classes=['title'])
        t.set_ellipsize(Pango.EllipsizeMode.END); t.set_halign(Gtk.Align.START); t.set_hexpand(True)
        title_box.append(t)
        if album.year:
            yb = Gtk.Label(label=str(album.year), css_classes=['year-badge']); yb.set_valign(Gtk.Align.CENTER)
            title_box.append(yb)
        info.append(title_box)
        
        artist = Gtk.Label(label=album.artist[:22], css_classes=['artist'])
        artist.set_ellipsize(Pango.EllipsizeMode.END); artist.set_halign(Gtk.Align.START)
        info.append(artist)
        
        meta = Gtk.Label(label=f"{album.track_count} tracks", css_classes=['info'])
        meta.set_halign(Gtk.Align.START)
        info.append(meta)
        
        self.append(info)
        
        gesture = Gtk.GestureClick(button=0)
        gesture.connect('pressed', self._on_pressed)
        self.add_controller(gesture)
    
    def _update_fav_icon(self):
        if self._ud.is_favorite(key=self._key):
            self.fav_btn.set_label('♥')
            self.fav_btn.set_css_classes(['fav-btn', 'active'])
        else:
            self.fav_btn.set_label('♡')
            self.fav_btn.set_css_classes(['fav-btn'])
    
    def _on_fav_clicked(self, btn):
        self._ud.toggle_favorite(key=self._key)
        self._update_fav_icon()
    
    def _on_pressed(self, gesture, n_press, x, y):
        btn = gesture.get_current_button()
        if btn == 1 and self.on_click:
            self.on_click(self.album)
        elif btn == 3:
            self._show_menu()
    
    def _show_menu(self):
        player = get_player()
        ud = self._ud
        is_fav = ud.is_favorite(key=self._key)
        popover = Gtk.Popover(); popover.set_has_arrow(False)
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        vbox.set_margin_start(8); vbox.set_margin_end(8); vbox.set_margin_top(8); vbox.set_margin_bottom(8)
        
        # Acciones principales
        for label, action in [
            ('▶  Reproducir ahora', lambda: [player.stop(), player.play_album(self.album), self.lib.mark_played(self.album.artist, self.album.album) if self.lib else None]),
            ('📋  Agregar a cola', lambda: player.add_to_queue(self.album)),
            (f'{"♥" if is_fav else "♡"}  {"Quitar de favoritos" if is_fav else "Agregar a favoritos"}', 
             lambda: [ud.toggle_favorite(key=self._key), self._update_fav_icon()]),
        ]:
            btn = Gtk.Button(label=label, css_classes=['menu-item'])
            btn.connect('clicked', lambda b, a=action: [popover.popdown(), a()])
            vbox.append(btn)
        
        # Submenú: Agregar a lista
        if ud.list_names:
            sep = Gtk.Label(label='─  Agregar a lista  ─')
            sep.set_css_classes(['sidebar-header']); sep.set_margin_top(4); sep.set_margin_bottom(2)
            vbox.append(sep)
            for lname in ud.list_names:
                btn = Gtk.Button(label=f'  📋 {lname}', css_classes=['menu-item'])
                btn.connect('clicked', lambda b, ln=lname: [ud.add_to_list(ln, key=self._key), popover.popdown()])
                vbox.append(btn)
        
        # Nueva lista
        new_btn = Gtk.Button(label='  + Nueva lista...', css_classes=['menu-item'])
        new_btn.connect('clicked', lambda b: [popover.popdown(), self._show_new_list_dialog()])
        vbox.append(new_btn)
        
        popover.set_child(vbox); popover.set_parent(self); popover.popup()
    
    def _show_new_list_dialog(self):
        """Diálogo rápido para crear lista y agregar este álbum."""
        dialog = Gtk.Dialog(title='Nueva lista')
        dialog.set_modal(True)
        dialog.set_transient_for(self.get_root())
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        content.set_margin_start(16); content.set_margin_end(16); content.set_margin_top(16); content.set_margin_bottom(16)
        entry = Gtk.Entry()
        entry.set_placeholder_text('Nombre de la lista...')
        entry.set_css_classes(['onboarding-entry'])
        content.append(entry)
        btn_box = Gtk.Box(spacing=8); btn_box.set_halign(Gtk.Align.END)
        cancel_btn = Gtk.Button(label='Cancelar', css_classes=['back-btn'])
        cancel_btn.connect('clicked', lambda b: dialog.close())
        create_btn = Gtk.Button(label='Crear y agregar', css_classes=['play-btn-big'])
        create_btn.connect('clicked', lambda b: self._do_create_and_add(entry.get_text().strip(), dialog))
        btn_box.append(cancel_btn); btn_box.append(create_btn)
        content.append(btn_box)
        dialog.get_content_area().append(content)
        dialog.present()
    
    def _do_create_and_add(self, name, dialog):
        if name and name not in self._ud.list_names:
            self._ud.create_list(name)
            self._ud.add_to_list(name, key=self._key)
            # Refrescar sidebar de listas
            self._refresh_sidebar_lists()
        dialog.close()
    
    def _refresh_sidebar_lists(self):
        """Intenta refrescar la sección de listas del sidebar."""
        try:
            root = self.get_root()
            if hasattr(root, 'sidebar') and hasattr(root.sidebar, 'refresh_lists'):
                root.sidebar.refresh_lists()
        except:
            pass

# ═══════════════ ALBUM GRID ═══════════════

class AlbumGrid(Gtk.ScrolledWindow):
    def __init__(self, on_album_click=None, library=None):
        super().__init__()
        self.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.set_vexpand(True); self.set_hexpand(True)
        self.flow = Gtk.FlowBox()
        self.flow.set_max_children_per_line(8)
        self.flow.set_min_children_per_line(2)
        self.flow.set_row_spacing(6); self.flow.set_column_spacing(6)
        self.flow.set_margin_start(16); self.flow.set_margin_end(16); self.flow.set_margin_top(12)
        self.flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self.flow.set_homogeneous(False)
        self.flow.set_valign(Gtk.Align.START)
        self.set_child(self.flow)
        self.on_album_click = on_album_click
        self._sgroup = Gtk.SizeGroup.new(Gtk.SizeGroupMode.HORIZONTAL)
        self._lib = library
    
    def populate(self, albums):
        self.flow.remove_all()
        for alb in albums:
            card = AlbumCard(alb, on_click=self.on_album_click, library=self._lib)
            self._sgroup.add_widget(card)
            self.flow.append(card)

# ═══════════════ TRACK ROW ═══════════════

class TrackRow(Gtk.Box):
    def __init__(self, track: dict, index: int, on_play=None, on_queue_track=None):
        super().__init__(spacing=8, css_classes=['track-row'])
        self.track = track; self.index = index
        self.on_play = on_play; self.on_queue_track = on_queue_track
        
        num = Gtk.Label(label=f"{index:02d}", css_classes=['track-num']); num.set_width_chars(3)
        title = Gtk.Label(label=track['title'][:50], css_classes=['track-title'])
        title.set_ellipsize(Pango.EllipsizeMode.END); title.set_hexpand(True); title.set_halign(Gtk.Align.START)
        dur = Gtk.Label(label=fmt_duration(track.get('duration', 0)), css_classes=['track-dur'])
        self.append(num); self.append(title); self.append(dur)
        
        gesture = Gtk.GestureClick(button=0)
        gesture.connect('pressed', self._on_click)
        self.add_controller(gesture)
    
    def _on_click(self, gesture, n_press, x, y):
        btn = gesture.get_current_button()
        if btn == 1 and self.on_play:
            self.on_play(self.track, self.index - 1)
        elif btn == 3:
            self._show_menu()
    
    def _show_menu(self):
        player = get_player()
        popover = Gtk.Popover(); popover.set_has_arrow(False)
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        vbox.set_margin_start(8); vbox.set_margin_end(8); vbox.set_margin_top(8); vbox.set_margin_bottom(8)
        
        play_btn = Gtk.Button(label='>  Reproducir este track', css_classes=['menu-item'])
        play_btn.connect('clicked', lambda b: [popover.popdown(), self.on_play and self.on_play(self.track, self.index - 1)])
        vbox.append(play_btn)
        
        queue_btn = Gtk.Button(label='+  Agregar a cola', css_classes=['menu-item'])
        queue_btn.connect('clicked', lambda b: [popover.popdown(), player.add_to_queue_single(self.track['path'])])
        vbox.append(queue_btn)
        
        popover.set_child(vbox); popover.set_parent(self); popover.popup()

# ═══════════════ DETAIL VIEW ═══════════════

class AlbumDetailView(Gtk.Box):
    def __init__(self, album, player, library=None, on_back=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.album = album; self.player = player; self.lib = library
        self._key = album_key(album.artist, album.album)
        self._ud = get_userdata()
        
        back_btn = Gtk.Button(label='← Volver', css_classes=['back-btn'])
        back_btn.connect('clicked', lambda b: on_back and on_back())
        back_btn.set_halign(Gtk.Align.START); back_btn.set_margin_start(16); back_btn.set_margin_top(12)
        self.append(back_btn)
        
        header = Gtk.Box(spacing=20)
        header.set_margin_start(24); header.set_margin_top(12); header.set_margin_end(24)
        
        cover = Gtk.Picture(); cover.set_size_request(250, 250); cover.set_css_classes(['detail-cover'])
        cf = get_cover_full(album.artist, album.album, album.path)
        if cf and os.path.exists(cf): cover.set_filename(cf)
        else:
            cp = get_cover_path(album.artist, album.album, album.path)
            if cp and os.path.exists(cp): cover.set_filename(cp)
        header.append(cover)
        
        info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        info_box.set_valign(Gtk.Align.END)
        al = Gtk.Label(label=album.artist, css_classes=['detail-artist']); al.set_halign(Gtk.Align.START)
        abl = Gtk.Label(label=album.album, css_classes=['detail-album']); abl.set_halign(Gtk.Align.START); abl.set_wrap(True); abl.set_max_width_chars(30)
        
        meta_text = f"{album.year or '?'} · {album.track_count} tracks · {album.size_fmt}"
        if album.genre: meta_text += f"\n{album.genre}"
        meta = Gtk.Label(label=meta_text, css_classes=['detail-meta']); meta.set_halign(Gtk.Align.START)
        
        badges = Gtk.Box(spacing=6)
        if album.quality:
            qb = Gtk.Label(label=album.quality, css_classes=['quality-badge']); badges.append(qb)
        
        # ─── Rating + Favorito ───
        fav_rating_box = Gtk.Box(spacing=10)
        fav_rating_box.set_margin_top(8)
        
        # Estrellas de rating
        rating_box = Gtk.Box(spacing=1, css_classes=['rating-box'])
        self._stars = []
        current_rating = self._ud.get_rating(key=self._key)
        for i in range(1, 6):
            star = Gtk.Button()
            star.set_css_classes(['star-btn'] + (['active'] if i <= current_rating else []))
            star.set_label('★' if i <= current_rating else '☆')
            star.connect('clicked', self._make_star_callback(i))
            self._stars.append(star)
            rating_box.append(star)
        fav_rating_box.append(rating_box)
        
        # Botón de favorito (grande en detail)
        is_fav = self._ud.is_favorite(key=self._key)
        self.detail_fav_btn = Gtk.Button()
        self.detail_fav_btn.set_label('♥' if is_fav else '♡')
        self.detail_fav_btn.set_css_classes(['fav-btn'] + (['active'] if is_fav else []))
        self.detail_fav_btn.connect('clicked', self._on_detail_fav)
        fav_rating_box.append(self.detail_fav_btn)
        
        play_btn = Gtk.Button(label='▶  REPRODUCIR ALBUM', css_classes=['play-btn-big'])
        play_btn.set_margin_top(8); play_btn.set_halign(Gtk.Align.START)
        play_btn.connect('clicked', lambda b: [player.stop(), player.play_album(album), self.lib.mark_played(album.artist, album.album) if self.lib else None])
        
        queue_btn = Gtk.Button(label='📋  Agregar a cola')
        queue_btn.set_css_classes(['back-btn']); queue_btn.set_halign(Gtk.Align.START); queue_btn.set_margin_top(4)
        queue_btn.connect('clicked', lambda b: player.add_to_queue(album))
        
        info_box.append(al); info_box.append(abl); info_box.append(meta)
        info_box.append(badges); info_box.append(fav_rating_box)
        info_box.append(play_btn); info_box.append(queue_btn)
        header.append(info_box)
        self.append(header)
        
        self.tracklist = Gtk.ListBox()
        self.tracklist.set_css_classes(['tracklist'])
        self.tracklist.set_margin_start(24); self.tracklist.set_margin_end(24); self.tracklist.set_margin_top(16)
        self.tracklist.set_selection_mode(Gtk.SelectionMode.NONE)
        for i, track in enumerate(album.tracks, 1):
            self.tracklist.append(TrackRow(track, i,
                on_play=lambda t, idx: self._play_track(t, idx),
                on_queue_track=lambda t: player.add_to_queue(album)))
        
        scroller = Gtk.ScrolledWindow(); scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_child(self.tracklist); scroller.set_vexpand(True)
        self.append(scroller)
    
    def _make_star_callback(self, stars):
        def cb(btn):
            self._ud.set_rating(key=self._key, stars=stars)
            self._update_stars(stars)
        return cb
    
    def _update_stars(self, rating):
        for i, star in enumerate(self._stars, 1):
            if i <= rating:
                star.set_label('★')
                star.set_css_classes(['star-btn', 'active'])
            else:
                star.set_label('☆')
                star.set_css_classes(['star-btn'])
    
    def _on_detail_fav(self, btn):
        is_fav = self._ud.toggle_favorite(key=self._key)
        btn.set_label('♥' if is_fav else '♡')
        btn.set_css_classes(['fav-btn'] + (['active'] if is_fav else []))
    
    def _play_track(self, track, index):
        if self.player.state.current_album != self.album.album:
            self.player.stop()
            self.player.play_album(self.album)
            if self.lib: self.lib.mark_played(self.album.artist, self.album.album)
            def j(): time.sleep(0.2); self.player.jump_to_track(index)
            threading.Thread(target=j, daemon=True).start()
        else:
            self.player.jump_to_track(index)

# ═══════════════ SIDEBAR ═══════════════

class Sidebar(Gtk.Box):
    def __init__(self, library, player, on_navigate=None, on_artist=None, on_home=None, on_reindex=None, on_favorites=None, on_list=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, css_classes=['sidebar'])
        self.set_size_request(180, -1)
        self.set_overflow(Gtk.Overflow.HIDDEN)
        self.lib = library; self.player = player
        self.on_navigate = on_navigate; self.on_artist = on_artist
        self.on_home = on_home; self.on_reindex = on_reindex
        self.on_favorites = on_favorites
        self.on_list = on_list
        self._mode = 'genres'
        self._tab_btns = {}
        self._ud = get_userdata()
        
        hdr = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        hdr.set_margin_start(16); hdr.set_margin_top(16); hdr.set_margin_bottom(8)
        t = Gtk.Label(label='Meloteca')
        t.set_css_classes(['sidebar-logo']); t.set_halign(Gtk.Align.START)
        hdr.append(t)
        s = Gtk.Label(label=f"{len(library.albums)} álbumes · {len(set(a.artist for a in library.albums.values()))} artistas")
        s.set_css_classes(['sidebar-subtitle']); s.set_halign(Gtk.Align.START)
        hdr.append(s)
        self.append(hdr)
        
        # Navegación principal
        home_btn = Gtk.Button(label='Inicio')
        home_btn.set_css_classes(['sidebar-nav-btn']); home_btn.set_halign(Gtk.Align.FILL)
        home_btn.connect('clicked', lambda b: on_home and on_home())
        self.append(home_btn)
        
        fav_btn = Gtk.Button(label='Favoritos')
        fav_btn.set_css_classes(['sidebar-nav-btn']); fav_btn.set_halign(Gtk.Align.FILL)
        fav_btn.connect('clicked', lambda b: on_favorites and on_favorites())
        self.append(fav_btn)
        
        # Tabs: Géneros / Artistas / Historial
        tabs = Gtk.Box(spacing=0, css_classes=['sidebar-tabs'])
        for label, mode in [('Géneros', 'genres'), ('Artistas', 'artists'), ('Historial', 'history')]:
            btn = Gtk.Button(label=label)
            btn.set_css_classes(['sidebar-tab'])
            btn.set_halign(Gtk.Align.FILL); btn.set_hexpand(True)
            btn.connect('clicked', lambda b, m=mode: self._switch_mode(m))
            tabs.append(btn)
            self._tab_btns[mode] = btn
        self.append(tabs)
        
        # Sección Listas
        list_lbl = Gtk.Label(label='Listas')
        list_lbl.set_css_classes(['sidebar-section-label']); list_lbl.set_halign(Gtk.Align.START)
        list_lbl.set_margin_start(4)
        self.append(list_lbl)
        
        self._lists_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self._lists_box.set_margin_start(4)
        self._populate_lists()
        self.append(self._lists_box)
        
        # Botón + para nueva lista
        add_btn = Gtk.Button(label='+ Nueva lista')
        add_btn.set_css_classes(['sidebar-nav-btn']); add_btn.set_halign(Gtk.Align.FILL)
        add_btn.connect('clicked', lambda b: self._create_list_dialog())
        self.append(add_btn)
        
        # Reindexar
        refresh_btn = Gtk.Button(label='Reindexar')
        refresh_btn.set_css_classes(['sidebar-nav-btn']); refresh_btn.set_halign(Gtk.Align.FILL)
        refresh_btn.connect('clicked', lambda b: on_reindex and on_reindex())
        self.append(refresh_btn)
        
        self._list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        scroller = Gtk.ScrolledWindow(); scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_vexpand(True); scroller.set_child(self._list_box)
        self.append(scroller)
        
        self._switch_mode('genres')
        self.append(scroller)
        
        self._populate_genres()
    
    def _switch_mode(self, mode):
        self._mode = mode
        for m, btn in self._tab_btns.items():
            if m == mode:
                btn.set_css_classes(['sidebar-tab', 'active'])
            else:
                btn.set_css_classes(['sidebar-tab'])
        
        while True:
            c = self._list_box.get_first_child()
            if c is None: break
            self._list_box.remove(c)
        
        if mode == 'genres': self._populate_genres()
        elif mode == 'artists': self._populate_artists()
        elif mode == 'history': self._populate_history()
    
    def _make_btn(self, label, count, callback):
        btn = Gtk.Button(css_classes=['genre-item']); btn.set_halign(Gtk.Align.FILL)
        box = Gtk.Box(spacing=4)
        lbl = Gtk.Label(label=label)
        lbl.set_ellipsize(Pango.EllipsizeMode.END); lbl.set_hexpand(True); lbl.set_halign(Gtk.Align.START)
        box.append(lbl); box.append(Gtk.Label(label=str(count), css_classes=['count']))
        btn.set_child(box)
        btn.connect('clicked', lambda b: callback())
        return btn
    
    def _populate_genres(self):
        all_btn = self._make_btn('Todos los albumes', len(self.lib.albums),
            lambda: self.on_navigate and self.on_navigate('all'))
        self._list_box.append(all_btn)
        
        for genre, count in self.lib.all_genres:
            self._list_box.append(self._make_btn(f'  {genre}', count,
                lambda g=genre: self.on_navigate and self.on_navigate('genre', g)))
    
    def _populate_lists(self):
        """Refresca la sección de listas en el sidebar."""
        while True:
            c = self._lists_box.get_first_child()
            if c is None: break
            self._lists_box.remove(c)
        
        ud = self._ud
        for name in ud.list_names:
            items = ud.get_list(name)
            btn = self._make_btn(f'  {name}', len(items),
                lambda n=name: self.on_list and self.on_list(n))
            self._lists_box.append(btn)
    
    def _create_list_dialog(self):
        """Diálogo para crear una nueva lista."""
        dialog = Gtk.Dialog(title='Nueva lista')
        dialog.set_modal(True)
        dialog.set_transient_for(self.get_root())
        
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        content.set_margin_start(16); content.set_margin_end(16); content.set_margin_top(16); content.set_margin_bottom(16)
        
        entry = Gtk.Entry()
        entry.set_placeholder_text('Nombre de la lista...')
        entry.set_css_classes(['onboarding-entry'])
        entry.set_size_request(250, -1)
        content.append(entry)
        
        btn_box = Gtk.Box(spacing=8)
        btn_box.set_halign(Gtk.Align.END)
        cancel_btn = Gtk.Button(label='Cancelar', css_classes=['back-btn'])
        cancel_btn.connect('clicked', lambda b: dialog.close())
        create_btn = Gtk.Button(label='Crear', css_classes=['play-btn-big'])
        create_btn.set_size_request(80, -1)
        create_btn.connect('clicked', lambda b: self._do_create_list(entry.get_text().strip(), dialog))
        btn_box.append(cancel_btn); btn_box.append(create_btn)
        content.append(btn_box)
        
        dialog.get_content_area().append(content)
        dialog.present()
    
    def _do_create_list(self, name, dialog):
        if name and name not in self._ud.list_names:
            self._ud.create_list(name)
            self._populate_lists()
        dialog.close()
    
    def refresh_lists(self):
        """Llamado desde afuera cuando se modifica una lista."""
        self._populate_lists()
    
    def _populate_artists(self):
        for artist, count in self.lib.all_artists_sorted:
            self._list_box.append(self._make_btn(f'  {artist}', count,
                lambda a=artist: self.on_artist and self.on_artist(a)))
    
    def _populate_history(self):
        """Historial con portadas reales y fechas relativas. Se refresca cada vez."""
        # Forzar recarga del playlog desde disco
        log = self.lib._load_playlog()
        
        if not log:
            self._list_box.append(Gtk.Label(label='  Sin historial aún', css_classes=['sidebar-header']))
            return
        
        now = datetime.now().timestamp()
        sorted_log = sorted(log.items(), key=lambda x: x[1], reverse=True)[:50]
        
        for key, ts in sorted_log:
            if '|' not in key:
                continue
            artist, album = key.split('|', 1)
            
            # Buscar el álbum usando album_info (normaliza internamente)
            alb = self.lib.album_info(artist, album)
            
            # Fecha relativa
            delta = now - ts
            if delta < 3600:
                date_str = 'Ahora'
            elif delta < 7200:
                date_str = 'Hace 1 hora'
            elif delta < 86400:
                date_str = f'Hace {int(delta/3600)} horas'
            elif delta < 172800:
                date_str = 'Ayer'
            elif delta < 604800:
                date_str = f'Hace {int(delta/86400)} días'
            elif delta < 2592000:
                weeks = int(delta/604800)
                date_str = f'Hace {weeks} semana{"s" if weeks > 1 else ""}'
            else:
                date_str = datetime.fromtimestamp(ts).strftime('%d/%m/%y')
            
            # Row con mini portada
            row = Gtk.Box(spacing=8, css_classes=['history-row'])
            
            # Mini portada
            cover = Gtk.Image()
            cover.set_size_request(28, 28)
            cover.set_pixel_size(28)
            cover.set_css_classes(['now-cover'])
            if alb:
                cp = get_cover_path(alb.artist, alb.album, alb.path)
                if cp and os.path.exists(cp):
                    cover.set_from_file(cp)
                else:
                    cover.set_from_icon_name('audio-x-generic-symbolic')
            else:
                cover.set_from_icon_name('audio-x-generic-symbolic')
            row.append(cover)
            
            # Info
            info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            info.set_hexpand(True)
            
            album_lbl = Gtk.Label(label=album[:30])
            album_lbl.set_css_classes(['h-album']); album_lbl.set_halign(Gtk.Align.START)
            album_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            info.append(album_lbl)
            
            bottom = Gtk.Box(spacing=4)
            artist_lbl = Gtk.Label(label=artist[:22])
            artist_lbl.set_css_classes(['h-artist']); artist_lbl.set_halign(Gtk.Align.START)
            artist_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            bottom.append(artist_lbl)
            
            date_lbl = Gtk.Label(label=date_str)
            date_lbl.set_css_classes(['h-date']); date_lbl.set_halign(Gtk.Align.END)
            date_lbl.set_hexpand(True)
            bottom.append(date_lbl)
            
            info.append(bottom)
            row.append(info)
            
            # Click para reproducir
            gesture = Gtk.GestureClick(button=1)
            gesture.connect('pressed', lambda g, n, x, y, a=artist, al=album: self._play_from_history(a, al))
            row.add_controller(gesture)
            
            self._list_box.append(row)
    
    def _play_from_history(self, artist, album):
        """Reproduce un álbum desde el historial."""
        alb = self.lib.album_info(artist, album)
        if alb:
            self.player.stop()
            self.player.play_album(alb)
            self.lib.mark_played(artist, album)

# ═══════════════ QUEUE PANEL ═══════════════

class QueuePanel(Gtk.Box):
    def __init__(self, player):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, css_classes=['queue-panel'])
        self.set_size_request(180, -1)
        self.set_overflow(Gtk.Overflow.HIDDEN)
        self.player = player
        self._rows = []
        self._popover_open = False
        
        hdr = Gtk.Box(spacing=8)
        hdr.set_margin_start(12); hdr.set_margin_top(10); hdr.set_margin_bottom(6)
        q_label = Gtk.Label(label='Cola')
        q_label.set_css_classes(['sidebar-header']); q_label.set_hexpand(True); q_label.set_halign(Gtk.Align.START)
        hdr.append(q_label)
        clear_btn = Gtk.Button(label='Limpiar', css_classes=['back-btn'])
        clear_btn.connect('clicked', lambda b: player.clear_queue())
        hdr.append(clear_btn)
        self.append(hdr)
        
        self._list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        self._list.set_margin_start(4); self._list.set_margin_end(4)
        
        scroller = Gtk.ScrolledWindow(); scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_vexpand(True); scroller.set_child(self._list)
        self.append(scroller)
        
        GLib.timeout_add(500, self._refresh)
    
    def _refresh(self):
        if not self.get_realized(): return False
        
        q = self.player.state.queue
        idx = self.player.state.queue_index
        
        # Recrear siempre
        while True:
            c = self._list.get_first_child()
            if c is None: break
            self._list.remove(c)
        self._rows = []
        
        if not q:
            self._list.append(Gtk.Label(label='  Cola vacía', css_classes=['sidebar-header']))
            return True
        
        for i, item in enumerate(q):
            is_current = (i == idx)
            row = Gtk.Box(spacing=3, css_classes=['queue-row'] + (['current'] if is_current else []))
            
            num = Gtk.Label(label='▶' if is_current else str(i+1), css_classes=['q-index'])
            num.set_valign(Gtk.Align.CENTER); num.set_margin_end(2)
            row.append(num)
            
            info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            info.set_hexpand(True)
            title = Gtk.Label(label=item.title[:35] if hasattr(item, 'title') else os.path.basename(item.path)[:35], css_classes=['q-title'])
            title.set_halign(Gtk.Align.START); title.set_ellipsize(Pango.EllipsizeMode.END)
            artist = Gtk.Label(label=item.artist[:25] if hasattr(item, 'artist') and item.artist else '', css_classes=['q-artist'])
            artist.set_halign(Gtk.Align.START)
            info.append(title); info.append(artist)
            row.append(info)
            
            rm_btn = Gtk.Button(label='×', css_classes=['q-remove'])
            rm_btn.connect('clicked', lambda b, j=i: self.player.remove_from_queue(j))
            row.append(rm_btn)
            
            click = Gtk.GestureClick(button=1)
            click.connect('pressed', lambda g, n, x, y, j=i: self.player.jump_to_track(j))
            row.add_controller(click)
            
            right_click = Gtk.GestureClick(button=3)
            right_click.connect('pressed', lambda g, n, x, y, j=i: self._show_queue_menu(j, int(x), int(y)))
            row.add_controller(right_click)
            
            self._rows.append(row)
            self._list.append(row)
        
        return True
    
    def _show_queue_menu(self, idx, x, y):
        """Menú contextual en un track de la cola."""
        self._popover_open = True
        q = self.player.state.queue
        
        row = self._rows[idx] if idx < len(self._rows) else self
        
        popover = Gtk.Popover()
        popover.set_has_arrow(False)
        popover.set_autohide(True)
        # Coordenadas relativas al row
        rect = Gdk.Rectangle()
        rect.x, rect.y = int(x), int(y)
        rect.width, rect.height = 1, 1
        popover.set_pointing_to(rect)
        
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        vbox.set_margin_start(8); vbox.set_margin_end(8); vbox.set_margin_top(8); vbox.set_margin_bottom(8)
        
        play_btn = Gtk.Button(label='▶  Reproducir', css_classes=['menu-item'])
        play_btn.connect('clicked', lambda b: [popover.popdown(), self.player.jump_to_track(idx)])
        vbox.append(play_btn)
        
        if idx > 0:
            up_btn = Gtk.Button(label='▲  Mover arriba', css_classes=['menu-item'])
            up_btn.connect('clicked', lambda b: [popover.popdown(), self.player.move_queue_item(idx, idx-1)])
            vbox.append(up_btn)
        
        if idx < len(q) - 1:
            down_btn = Gtk.Button(label='▼  Mover abajo', css_classes=['menu-item'])
            down_btn.connect('clicked', lambda b: [popover.popdown(), self.player.move_queue_item(idx, idx+1)])
            vbox.append(down_btn)
        
        rm_btn = Gtk.Button(label='×  Quitar de cola', css_classes=['menu-item'])
        rm_btn.connect('clicked', lambda b: [popover.popdown(), self.player.remove_from_queue(idx)])
        vbox.append(rm_btn)
        
        popover.set_child(vbox)
        popover.set_parent(row)
        popover.connect('closed', lambda p: setattr(self, '_popover_open', False))
        popover.popup()

# ═══════════════ PLAYER BAR ═══════════════

class PlayerBar(Gtk.Box):
    def __init__(self, player, library=None, user_name="Melómano"):
        super().__init__(css_classes=['player-bar'])
        self.player = player
        self.lib = library
        self.user_name = user_name
        self._last_cover_path = None   # ruta del cover actualmente mostrado
        self._last_cover_album = None  # key del álbum cuyo cover estamos mostrando
        self._last_played_key = None   # evitar registrar el mismo álbum dos veces
        
        # Una sola línea: [cover+info] [⏮▶⏭ | ===progreso=== | tiempos] [calidad | vol]
        hbox = Gtk.Box(spacing=10)
        
        # Cover + info
        self.now_cover = Gtk.Image()
        self.now_cover.set_size_request(52, 52)
        self.now_cover.set_pixel_size(52)
        self.now_cover.set_css_classes(['now-cover'])
        hbox.append(self.now_cover)
        
        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        info.set_size_request(170, -1)
        self.now_title = Gtk.Label(label='Meloteca lista', css_classes=['now-title'])
        self.now_title.set_ellipsize(Pango.EllipsizeMode.END); self.now_title.set_halign(Gtk.Align.START)
        self.now_artist = Gtk.Label(label=f'by {self.user_name}', css_classes=['now-artist'])
        self.now_artist.set_ellipsize(Pango.EllipsizeMode.END); self.now_artist.set_halign(Gtk.Align.START)
        info.append(self.now_title); info.append(self.now_artist)
        hbox.append(info)
        
        # Controles + progreso
        mid = Gtk.Box(spacing=6)
        mid.set_hexpand(True); mid.set_halign(Gtk.Align.FILL)
        
        prev_btn = Gtk.Button(label='⏮', css_classes=['player-btn']); prev_btn.connect('clicked', lambda b: player.prev())
        mid.append(prev_btn)
        self.play_btn = Gtk.Button(label='▶', css_classes=['play-btn-violet']); self.play_btn.connect('clicked', lambda b: player.toggle_pause())
        mid.append(self.play_btn)
        next_btn = Gtk.Button(label='⏭', css_classes=['player-btn']); next_btn.connect('clicked', lambda b: player.next())
        mid.append(next_btn)
        
        self.time_start = Gtk.Label(label='0:00', css_classes=['time-label']); mid.append(self.time_start)
        self.progress = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 1000, 10)
        self.progress.set_hexpand(True); self.progress.set_draw_value(False)
        self.progress.set_css_classes(['progress-bar']); self.progress.connect('change-value', self._on_user_seek)
        mid.append(self.progress)
        self.time_end = Gtk.Label(label='0:00', css_classes=['time-label']); mid.append(self.time_end)
        hbox.append(mid)
        
        # Calidad + volumen
        right = Gtk.Box(spacing=6); right.set_halign(Gtk.Align.END)
        self.quality_badge = Gtk.Label(label='', css_classes=['quality-badge']); right.append(self.quality_badge)
        vol_btn = Gtk.Button(label='🔊', css_classes=['volume-btn']); vol_btn.connect('clicked', lambda b: player.set_volume(0 if player.state.volume > 0 else 80))
        right.append(vol_btn)
        self.volume = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 5)
        self.volume.set_size_request(70, -1); self.volume.set_value(player.state.volume)
        self.volume.set_draw_value(False); self.volume.set_css_classes(['volume-bar'])
        self.volume.connect('value-changed', lambda s: player.set_volume(int(s.get_value())))
        right.append(self.volume)
        self.volume_label = Gtk.Label(label=f"{player.state.volume}%", css_classes=['volume-label']); right.append(self.volume_label)
        hbox.append(right)
        
        self.append(hbox)
        GLib.timeout_add(500, self._tick)
    
    def _tick(self):
        if not self.get_realized(): return False
        try:
            self.player.poll(); s = self.player.state
            if s.playing and not s.paused:
                self.now_title.set_label(s.current_title or 'Reproduciendo...')
                self.now_artist.set_label(f"{s.current_artist} — {s.current_album}")
                self.play_btn.set_label('⏸')
                
                # ─── Registrar en historial automáticamente ───
                if s.current_album and s.position > 1.0:  # al menos 1 segundo
                    album_key = f"{s.current_artist}|{s.current_album}"
                    if album_key != self._last_played_key and self.lib:
                        self._last_played_key = album_key
                        try:
                            self.lib.mark_played(s.current_artist, s.current_album)
                        except:
                            pass
            elif s.paused:
                self.now_title.set_label('⏸ En pausa'); self.play_btn.set_label('▶')
            else:
                self.now_title.set_label('Meloteca lista'); self.now_artist.set_label(f'by {self.user_name}')
                self.play_btn.set_label('▶')
                self._last_played_key = None  # reset al parar
            if s.duration > 0:
                self.progress.set_value(min((s.position / s.duration) * 1000, 1000))
                self.time_start.set_label(fmt_duration(int(s.position)))
                self.time_end.set_label(fmt_duration(int(s.duration)))
            self.volume.set_value(s.volume); self.volume_label.set_label(f"{s.volume}%")
            self.quality_badge.set_label(s.quality or '')
            # ── ACTUALIZAR PORTADA (tracking por ruta, reintenta si falló) ──
            if s.current_album and self.lib:
                album_key = f"{s.current_artist}|{s.current_album}"
                # Solo buscar cover si cambió el álbum O si el cover anterior falló
                if album_key != self._last_cover_album or self._last_cover_path is None:
                    alb = self.lib.album_info(s.current_artist, s.current_album)
                    if alb:
                        cp = get_cover_path(alb.artist, alb.album, alb.path)
                        if cp and os.path.exists(cp) and cp != self._last_cover_path:
                            self.now_cover.set_from_file(cp)
                            self.now_cover.queue_draw()
                            self._last_cover_path = cp
                            self._last_cover_album = album_key
            elif not s.playing:
                # Reset al detenerse para forzar recarga al próximo play
                self._last_cover_path = None
                self._last_cover_album = None
        except: pass
        return True
    
    def _on_user_seek(self, scale, scroll_type, value):
        if self.player.state.duration > 0:
            self.player.seek_absolute((value / 1000.0) * self.player.state.duration)
        return True

# ═══════════════ MAIN WINDOW ═══════════════

class MelotecaWindow(Gtk.ApplicationWindow):
    def __init__(self, app, lib, player):
        super().__init__(application=app)
        self.lib = lib; self.player = player
        self.set_title("Meloteca"); self.set_default_size(1200, 700)
        self._sidebar_visible = True
        self._queue_visible = True
        self._fullscreen = False
        self._last_fs_album_key = None   # tracking para no recargar cover fullscreen sin necesidad
        self._fs_cover_loaded = False    # ¿el cover actual se cargó exitosamente?
        
        # Stack principal: page 0 = UI normal, page 1 = fullscreen
        self._root_stack = Gtk.Stack()
        self._root_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        
        key_ctrl = Gtk.EventControllerKey()
        key_ctrl.connect('key-pressed', self._on_key)
        self.add_controller(key_ctrl)
        
        main = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        
        # Toolbar con toggles (oculta durante onboarding)
        self.toolbar = Gtk.Box(spacing=0)
        self.toolbar.set_margin_start(6); self.toolbar.set_margin_top(4); self.toolbar.set_margin_bottom(2)
        self.toolbar.set_size_request(-1, 28)
        
        self.toggle_sidebar_btn = Gtk.Button(label='◀', css_classes=['icon-btn'])
        self.toggle_sidebar_btn.connect('clicked', lambda b: self._toggle_sidebar())
        self.toolbar.append(self.toggle_sidebar_btn)
        
        spacer = Gtk.Label(label='')
        spacer.set_hexpand(True)
        self.toolbar.append(spacer)
        
        self.toggle_queue_btn = Gtk.Button(label='▶', css_classes=['icon-btn'])
        self.toggle_queue_btn.connect('clicked', lambda b: self._toggle_queue())
        self.toolbar.append(self.toggle_queue_btn)
        
        self.fs_btn = Gtk.Button(label='⛶', css_classes=['icon-btn'])
        self.fs_btn.set_tooltip_text('Modo fullscreen (F)')
        self.fs_btn.connect('clicked', lambda b: self._toggle_fullscreen())
        self.toolbar.append(self.fs_btn)
        
        main.append(self.toolbar)
        
        # Content stack (solo se agrega a main en onboarding; en _build_normal_ui va dentro de inner_paned)
        self.content_stack = Gtk.Stack()
        self.content_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.content_stack.set_hexpand(True); self.content_stack.set_vexpand(True)
        
        # ─── Verificar si necesita onboarding ───
        cfg = get_config()
        if not cfg.is_configured:
            # Mostrar onboarding primero
            from ui.onboarding_view import OnboardingView
            self._onboarding = OnboardingView(on_complete=self._on_onboarding_complete)
            self.content_stack.add_named(self._onboarding, 'onboarding')
            self.content_stack.set_visible_child_name('onboarding')
            main.append(self.content_stack)  # solo en onboarding va directo a main
            self.player_bar = None  # se crea después del onboarding
            self._root_stack.add_named(main, 'normal')
            self._root_stack.set_visible_child_name('normal')
            self.set_child(self._root_stack)
            self.connect('close-request', self._on_close)
            return  # el resto se construye en _on_onboarding_complete
        
        # ─── Ya configurado: construir UI normal ───
        self._build_normal_ui(main)
        self._root_stack.add_named(main, 'normal')
        self._root_stack.set_visible_child_name('normal')
        self.set_child(self._root_stack)
        self.connect('close-request', self._on_close)
    
    def _on_onboarding_complete(self, name, music_dir):
        """Callback cuando el usuario completa el onboarding."""
        cfg = get_config()
        cfg.set_onboarding(name, music_dir)
        
        # Actualizar la biblioteca con el nuevo directorio
        self.lib.music_dir = music_dir
        self.lib.index_file = cfg.index_file
        self.lib.playlog_file = cfg.playlog_file
        
        # Si el índice ya existe para este directorio, cargarlo sin reindexar
        if os.path.exists(cfg.index_file):
            self.lib._load()
            self.lib._rebuild_indices()
        else:
            self.lib.build()
        
        # Reconstruir la UI completa
        main = self.get_child()
        # Limpiar todo menos el content_stack (que ya tiene onboarding)
        while True:
            c = main.get_first_child()
            if c is None: break
            main.remove(c)
        
        self.content_stack.remove(self._onboarding)
        self._onboarding = None
        self._build_normal_ui(main)
    
    def _build_normal_ui(self, main):
        """Construye la UI completa: sidebar + contenido + cola + playerbar."""
        cfg = get_config()
        user_name = cfg.user_name or "Melómano"
        
        # Re-agregar toolbar (puede haber sido removida por _on_onboarding_complete)
        if self.toolbar.get_parent() is None:
            main.append(self.toolbar)
        self.toolbar.set_visible(True)
        
        # ─── Barra de progreso de indexación ───
        self._index_revealer = Gtk.Revealer()
        self._index_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        self._index_revealer.set_transition_duration(250)
        self._index_revealer.set_reveal_child(False)
        
        index_box = Gtk.Box(spacing=10, css_classes=['index-progress'])
        self._index_label = Gtk.Label(label='Indexando...')
        self._index_label.set_halign(Gtk.Align.START)
        index_box.append(self._index_label)
        
        self._index_bar = Gtk.ProgressBar()
        self._index_bar.set_css_classes(['index-progress-bar'])
        self._index_bar.set_hexpand(True)
        self._index_bar.set_show_text(False)
        index_box.append(self._index_bar)
        
        self._index_revealer.set_child(index_box)
        main.append(self._index_revealer)
        
        # ─── Body: Paned → Paned ───
        outer_paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        outer_paned.set_vexpand(True); outer_paned.set_wide_handle(False)
        outer_paned.set_shrink_start_child(True)   # sidebar puede encogerse
        outer_paned.set_shrink_end_child(True)     # contenido puede encogerse
        outer_paned.set_resize_start_child(False)  # sidebar no se expande con la ventana
        outer_paned.set_resize_end_child(True)     # contenido se expande
        
        self.sidebar = Sidebar(self.lib, self.player, on_navigate=self._navigate, on_artist=self._show_artist, on_home=self._go_home, on_reindex=self._reindex, on_favorites=self._show_favorites, on_list=self._show_list)
        self.sidebar.set_size_request(180, -1)
        outer_paned.set_start_child(self.sidebar)
        outer_paned.set_position(200)
        
        # Inner: contenido | cola
        inner_paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        inner_paned.set_wide_handle(False)
        inner_paned.set_shrink_start_child(True)   # contenido puede encogerse
        inner_paned.set_shrink_end_child(True)     # cola puede encogerse
        inner_paned.set_resize_start_child(True)   # contenido se expande
        inner_paned.set_resize_end_child(False)    # cola no se expande
        
        # Página grid (búsqueda)
        content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=['content'])
        content_box.set_hexpand(True); content_box.set_vexpand(True)
        
        banner = Gtk.Box(); banner.set_margin_start(16); banner.set_margin_top(12)
        bl = Gtk.Label(); bl.set_markup('<span size="x-large" fgcolor="#a855f7" weight="bold">MELOTECA</span>  <span fgcolor="#666">— Explorador de álbumes</span>')
        bl.set_halign(Gtk.Align.START); banner.append(bl)
        content_box.append(banner)
        
        # Barra de búsqueda
        search_box = Gtk.Box(spacing=8)
        search_box.set_margin_start(16); search_box.set_margin_end(16); search_box.set_margin_top(8)
        search_icon = Gtk.Label(label='🔍')
        search_icon.set_css_classes(['time-label'])
        search_box.append(search_icon)
        self.search = Gtk.SearchEntry(); self.search.set_css_classes(['search-entry'])
        self.search.set_placeholder_text('Buscar artista, álbum, género...')
        self.search.connect('search-changed', self._on_search)
        self.search.set_hexpand(True)
        search_box.append(self.search)
        content_box.append(search_box)
        
        # Chips de filtro rápido (FlowBox para que wrappee)
        self._filter_chips_flow = Gtk.FlowBox()
        self._filter_chips_flow.set_css_classes(['filter-chips'])
        self._filter_chips_flow.set_max_children_per_line(20)
        self._filter_chips_flow.set_min_children_per_line(2)
        self._filter_chips_flow.set_row_spacing(4)
        self._filter_chips_flow.set_column_spacing(4)
        self._filter_chips_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self._filter_chips_flow.set_margin_start(16)
        self._filter_chips_flow.set_margin_end(16)
        self._filter_chips_flow.set_margin_top(6)
        self._active_filter = None
        self._active_filter_value = None
        self._filter_chips = {}
        
        # Chip "Todo"
        self._add_filter_chip('all', 'Todo', None, active=True)
        
        # Top géneros
        top_genres = [g for g, c in self.lib.all_genres[:5] if c >= 2]
        for genre in top_genres:
            self._add_filter_chip('genre', genre, genre)
        
        # Décadas principales
        decade_counts = self.lib.stats().get('decades', {})
        top_decades = sorted(decade_counts.items(), key=lambda x: x[1], reverse=True)[:4]
        for decade, count in top_decades:
            self._add_filter_chip('decade', decade, decade)
        
        # Favoritos
        self._add_filter_chip('favorites', '♥ Favoritos', None)
        
        content_box.append(self._filter_chips_flow)
        
        self.grid = AlbumGrid(on_album_click=self._on_album_click, library=self.lib)
        self.grid.populate(sorted(self.lib.albums.values(), key=lambda a: a.artist.lower()))
        content_box.append(self.grid)
        self.content_stack.add_named(content_box, 'grid')
        
        self.detail_container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.content_stack.add_named(self.detail_container, 'detail')
        
        # Página home
        from ui.home_view import HomeView
        self.home_view = HomeView(self.lib, on_album_click=self._on_album_click)
        self.content_stack.add_named(self.home_view, 'home')
        
        inner_paned.set_start_child(self.content_stack)
        inner_paned.set_position(800)
        
        self.queue_panel = QueuePanel(self.player)
        inner_paned.set_end_child(self.queue_panel)
        
        outer_paned.set_end_child(inner_paned)
        
        # Agregar paned al main (después del toolbar)
        main.append(outer_paned)
        
        # ─── Toast de notificaciones ───
        self._toast_revealer = Gtk.Revealer()
        self._toast_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_UP)
        self._toast_revealer.set_transition_duration(300)
        self._toast_revealer.set_reveal_child(False)
        self._toast_revealer.set_halign(Gtk.Align.CENTER)
        self._toast_revealer.set_valign(Gtk.Align.END)
        
        toast_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        toast_box.set_halign(Gtk.Align.CENTER)
        toast_box.set_margin_bottom(8)
        
        # Fondo del toast
        toast_inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        toast_inner.set_css_classes(['quality-badge'])
        toast_inner.set_margin_start(20); toast_inner.set_margin_end(20)
        toast_inner.set_margin_top(8); toast_inner.set_margin_bottom(8)
        toast_inner.set_halign(Gtk.Align.CENTER)
        # Custom styling via CSS
        toast_inner.set_name('toast-box')
        
        self._toast_msg = Gtk.Label(label='')
        self._toast_msg.set_css_classes(['detail-artist'])
        self._toast_msg.set_halign(Gtk.Align.CENTER)
        toast_inner.append(self._toast_msg)
        
        self._toast_sub = Gtk.Label(label='')
        self._toast_sub.set_css_classes(['home-subtitle'])
        self._toast_sub.set_halign(Gtk.Align.CENTER)
        toast_inner.append(self._toast_sub)
        
        toast_box.append(toast_inner)
        self._toast_revealer.set_child(toast_box)
        main.append(self._toast_revealer)
        self._toast_timer = None
        
        # ─── Player bar ───
        self.player_bar = PlayerBar(self.player, self.lib, user_name)
        main.append(self.player_bar)
        
        # ─── Fullscreen page (Stack page 1) ───
        self._build_fullscreen_page()
        
        self.content_stack.set_visible_child_name('home')
        self.toolbar.set_visible(True)
        self._sidebar_visible = True
        self._queue_visible = True
        
        # ─── Responsive: ajustar paneles al tamaño de ventana ───
        self._outer_paned = outer_paned
        self._inner_paned = inner_paned
        self._last_width = 0
        # Monitorear cambios de tamaño en el poll loop de la UI
        GLib.timeout_add(300, self._check_resize)
        
        # ─── Sin autoplay — el usuario decide qué escuchar ───
        
        # ─── Auto-queue: si hay un archivo de cola pendiente, cargarlo ───
        GLib.timeout_add(800, self._check_auto_queue)
        
        # ─── Command watcher: comandos en vivo desde El Erudito ───
        GLib.timeout_add(1000, self._check_commands)
    
    def _check_auto_queue(self):
        """Al iniciar, busca /tmp/meloteca-autoplay.json y carga la cola."""
        import json as _json
        auto_file = "/tmp/meloteca-autoplay.json"
        if os.path.exists(auto_file):
            try:
                with open(auto_file) as f:
                    data = _json.load(f)
                os.remove(auto_file)
                
                keys = data.get('queue', [])
                if keys:
                    loaded = 0
                    first = None
                    for key in keys:
                        if key.endswith('.flac') and os.path.exists(key):
                            if first is None:
                                self.player.stop()
                                self.player.add_to_queue_single(key)
                                first = key
                            else:
                                self.player.add_to_queue_single(key)
                            loaded += 1
                        elif '|' in key:
                            artist, album = key.split('|', 1)
                            alb = self.lib.album_info(artist, album)
                            if alb:
                                if first is None:
                                    first = alb
                                    self.player.stop()
                                    self.player.play_album(alb)
                                    self.lib.mark_played(alb.artist, alb.album)
                                else:
                                    self.player.add_to_queue(alb)
                                loaded += 1
                    
                    if loaded:
                        msg = data.get('message', f'{loaded} álbumes en cola')
                        self._show_toast(f'🧠 {msg}', 'El Erudito')
            except Exception as e:
                print(f'[auto-queue] Error: {e}')
        return False
    
    def _check_commands(self):
        """Vigila /tmp/meloteca-cmd.json para comandos en vivo."""
        import json as _json
        cmd_file = "/tmp/meloteca-cmd.json"
        if not os.path.exists(cmd_file):
            return True
        
        try:
            with open(cmd_file) as f:
                cmd = _json.load(f)
            os.remove(cmd_file)
            
            action = cmd.get('action', '')
            
            if action == 'add':
                for key in cmd.get('keys', []):
                    if '|' in key:
                        artist, album = key.split('|', 1)
                        alb = self.lib.album_info(artist, album)
                        if alb:
                            self.player.add_to_queue(alb)
                self._show_toast(f"+ {len(cmd.get('keys',[]))} álbumes", 'El Erudito')
            
            elif action == 'add_tracks':
                for path in cmd.get('paths', []):
                    if os.path.exists(path):
                        self.player.add_to_queue_single(path)
                self._show_toast(f"+ {len(cmd.get('paths',[]))} tracks", 'El Erudito')
            
            elif action == 'play_now':
                keys = cmd.get('keys', [])
                if keys:
                    self.player.stop()
                    first = True
                    for key in keys:
                        if '|' in key:
                            artist, album = key.split('|', 1)
                            alb = self.lib.album_info(artist, album)
                            if alb:
                                if first:
                                    self.player.play_album(alb)
                                    self.lib.mark_played(alb.artist, alb.album)
                                    first = False
                                else:
                                    self.player.add_to_queue(alb)
                    self._show_toast(f'▶ {len(keys)} álbumes', 'El Erudito')
            
            elif action == 'skip':
                self.player.next()
                self._show_toast('⏭', 'El Erudito')
            
            elif action == 'clear':
                self.player.clear_queue()
                self._show_toast('🗑 Cola limpia', 'El Erudito')
            
            elif action == 'pause':
                self.player.toggle_pause()
            
            elif action == 'volume':
                self.player.set_volume(int(cmd.get('value', 80)))
                
        except Exception as e:
            print(f'[cmd] Error: {e}')
        
        return True
        """Al iniciar, busca /tmp/meloteca-autoplay.json y carga la cola."""
        import json as _json
        auto_file = "/tmp/meloteca-autoplay.json"
        if os.path.exists(auto_file):
            try:
                with open(auto_file) as f:
                    data = _json.load(f)
                os.remove(auto_file)
                
                keys = data.get('queue', [])
                if keys:
                    loaded = 0
                    first = None
                    for key in keys:
                        # ¿Es un track individual? (ruta a .flac)
                        if key.endswith('.flac') and os.path.exists(key):
                            if first is None:
                                self.player.stop()
                                # Para el primer track, crear un mini-álbum temporal
                                self.player.add_to_queue_single(key)
                                # Intentar extraer metadata para el toast
                                import subprocess
                                try:
                                    import json as _j
                                    meta_raw = subprocess.run(
                                        ['ffprobe', '-v', 'quiet', '-print_format', 'json', '-show_format', key],
                                        capture_output=True, text=True, timeout=5
                                    ).stdout
                                    meta = _j.loads(meta_raw).get('format', {}).get('tags', {})
                                    artist = meta.get('artist', '?')
                                    title = meta.get('title', os.path.basename(key).replace('.flac',''))
                                except:
                                    artist, title = '?', os.path.basename(key).replace('.flac','')
                                self.player.state.current_artist = artist
                                self.player.state.current_title = title
                                self.player.state.playing = True
                                first = key
                            else:
                                self.player.add_to_queue_single(key)
                            loaded += 1
                        # ¿Es un álbum? (formato "Artista|Álbum")
                        elif '|' in key:
                            artist, album = key.split('|', 1)
                            alb = self.lib.album_info(artist, album)
                            if alb:
                                if first is None:
                                    first = alb
                                    self.player.stop()
                                    self.player.play_album(alb)
                                    self.lib.mark_played(alb.artist, alb.album)
                                else:
                                    self.player.add_to_queue(alb)
                                loaded += 1
                    
                    if loaded:
                        msg = data.get('message', f'{loaded} álbumes en cola')
                        self._show_toast(f'🧠 {msg}', 'El Erudito')
            except Exception as e:
                print(f'[auto-queue] Error: {e}')
        return False
    
    def _on_close(self, window):
        self.player.stop()
        self.player.destroy()
        cfg = get_config()
        try: os.remove(cfg.lock_file)
        except: pass
        self.get_application().quit()
        return False
    
    def _show_toast(self, message: str, subtitle: str = ""):
        """Muestra una notificación toast temporal en la parte inferior."""
        if not hasattr(self, '_toast_revealer') or not self._toast_revealer:
            return
        
        if hasattr(self, '_toast_timer') and self._toast_timer:
            GLib.source_remove(self._toast_timer)
        
        self._toast_msg.set_label(message)
        self._toast_sub.set_label(subtitle)
        self._toast_revealer.set_reveal_child(True)
        
        self._toast_timer = GLib.timeout_add(3000, self._hide_toast)
    
    def _hide_toast(self):
        if hasattr(self, '_toast_revealer') and self._toast_revealer:
            self._toast_revealer.set_reveal_child(False)
        self._toast_timer = None
        return False
    
    def _build_fullscreen_page(self):
        """Construye la página fullscreen y la agrega al root_stack."""
        # Si ya existe, no reconstruir
        if hasattr(self, '_fs_cover') and self._fs_cover:
            return
        # Overlay simple: fondo negro + cover + metadata + controles
        fs_overlay = Gtk.Overlay()
        fs_overlay.set_css_classes(['fullscreen-overlay'])
        fs_overlay.set_vexpand(True); fs_overlay.set_hexpand(True)
        
        # ─── Fondo negro puro ───
        bg_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        bg_box.set_vexpand(True); bg_box.set_hexpand(True)
        bg_box.set_css_classes(['fullscreen-overlay'])
        fs_overlay.set_child(bg_box)
        
        # ─── Capa superior: cover nítido + metadata + controles ───
        fs_content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        fs_content.set_valign(Gtk.Align.CENTER); fs_content.set_halign(Gtk.Align.CENTER)
        fs_content.set_vexpand(True); fs_content.set_hexpand(True)
        
        # Cover nítido (se ajusta al alto de la ventana)
        self._fs_cover = Gtk.Picture()
        self._fs_cover.set_valign(Gtk.Align.CENTER); self._fs_cover.set_halign(Gtk.Align.CENTER)
        self._fs_cover.set_css_classes(['fullscreen-cover-shadow'])
        self._fs_cover.set_size_request(280, 280)
        fs_content.append(self._fs_cover)
        
        # Metadata
        fs_meta = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        fs_meta.set_margin_top(16)
        fs_meta.set_valign(Gtk.Align.CENTER); fs_meta.set_halign(Gtk.Align.CENTER)
        self._fs_title = Gtk.Label(label='', css_classes=['fullscreen-title'])
        self._fs_title.set_halign(Gtk.Align.CENTER); self._fs_title.set_justify(Gtk.Justification.CENTER)
        self._fs_title.set_ellipsize(Pango.EllipsizeMode.END); self._fs_title.set_max_width_chars(50)
        self._fs_artist = Gtk.Label(label='', css_classes=['fullscreen-artist'])
        self._fs_artist.set_halign(Gtk.Align.CENTER)
        fs_meta.append(self._fs_title); fs_meta.append(self._fs_artist)
        fs_content.append(fs_meta)
        
        # Spacer que empuja los controles abajo
        spacer_fs = Gtk.Label(label='')
        spacer_fs.set_vexpand(True)
        fs_content.append(spacer_fs)
        
        # Controles abajo
        self._fs_controls = self._build_fullscreen_controls()
        self._fs_controls.set_halign(Gtk.Align.CENTER); self._fs_controls.set_valign(Gtk.Align.END)
        self._fs_controls.set_margin_bottom(10)
        fs_content.append(self._fs_controls)
        
        fs_overlay.add_overlay(fs_content)
        
        # Botón cerrar (esquina superior derecha)
        exit_btn = Gtk.Button(label='✕')
        exit_btn.set_css_classes(['fs-exit'])
        exit_btn.set_halign(Gtk.Align.END); exit_btn.set_valign(Gtk.Align.START)
        exit_btn.set_margin_top(10); exit_btn.set_margin_end(10)
        exit_btn.connect('clicked', lambda b: self._toggle_fullscreen())
        fs_overlay.add_overlay(exit_btn)
        
        # Agregar al stack
        self._root_stack.add_named(fs_overlay, 'fullscreen')
    
    
    def _build_fullscreen_controls(self):
        """Barra de controles minimalista para fullscreen."""
        ctrl = Gtk.Box(spacing=16, css_classes=['fullscreen-controls'])
        
        # ⏮
        prev_btn = Gtk.Button(label='⏮', css_classes=['fs-btn'])
        prev_btn.connect('clicked', lambda b: self.player.prev())
        ctrl.append(prev_btn)
        
        # ▶ / ⏸
        self._fs_play = Gtk.Button(label='▶', css_classes=['fs-btn', 'fs-play'])
        self._fs_play.connect('clicked', lambda b: self.player.toggle_pause())
        ctrl.append(self._fs_play)
        
        # ⏭
        next_btn = Gtk.Button(label='⏭', css_classes=['fs-btn'])
        next_btn.connect('clicked', lambda b: self.player.next())
        ctrl.append(next_btn)
        
        # Barra de progreso
        self._fs_time_l = Gtk.Label(label='0:00', css_classes=['time-label'])
        ctrl.append(self._fs_time_l)
        
        self._fs_progress = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 1000, 10)
        self._fs_progress.set_size_request(300, -1)
        self._fs_progress.set_hexpand(True); self._fs_progress.set_draw_value(False)
        self._fs_progress.set_css_classes(['progress-bar'])
        self._fs_progress.connect('change-value', lambda s, t, v: self._on_fs_seek(v))
        ctrl.append(self._fs_progress)
        
        self._fs_time_r = Gtk.Label(label='0:00', css_classes=['time-label'])
        ctrl.append(self._fs_time_r)
        
        self._fs_tick_src = GLib.timeout_add(500, self._fs_tick)
        return ctrl
    
    def _fs_tick(self):
        """Actualiza metadata y progreso en fullscreen."""
        if not self._fullscreen or not self.get_realized():
            return True
        try:
            self.player.poll(); s = self.player.state
            if s.playing and not s.paused:
                self._fs_play.set_label('⏸')
                self._fs_title.set_label(s.current_album or '')
                self._fs_artist.set_label(s.current_artist or '')
            elif s.paused:
                self._fs_play.set_label('▶')
            else:
                self._fs_play.set_label('▶')
                # Player detenido: resetear tracking para forzar recarga al próximo play
                self._last_fs_album_key = None
                self._fs_cover_loaded = False
            if s.duration > 0:
                self._fs_progress.set_value(min((s.position / s.duration) * 1000, 1000))
                self._fs_time_l.set_label(fmt_duration(int(s.position)))
                self._fs_time_r.set_label(fmt_duration(int(s.duration)))
            self._update_fs_cover()
        except:
            pass
        return True
    
    def _update_fs_cover(self):
        """Sincroniza el cover central del fullscreen con el track actual.
        Solo recarga si cambió el álbum O si el cover anterior no se cargó bien.
        Así evitamos I/O innecesario cada 500ms y reintentamos hasta lograrlo."""
        s = self.player.state
        if not s.current_album or not self.lib:
            return
        
        album_key = f"{s.current_artist}|{s.current_album}"
        # Si es el mismo álbum Y ya cargamos el cover → no hacer nada
        if album_key == self._last_fs_album_key and self._fs_cover_loaded:
            return
        
        # Si cambió el álbum → resetear flag de carga
        if album_key != self._last_fs_album_key:
            self._last_fs_album_key = album_key
            self._fs_cover_loaded = False
        
        alb = self.lib.album_info(s.current_artist, s.current_album)
        if alb:
            cf = get_cover_full(alb.artist, alb.album, alb.path)
            if cf and os.path.exists(cf):
                self._fs_cover.set_filename(cf)
                self._fs_cover.queue_draw()
                self._fs_cover_loaded = True
            else:
                cp = get_cover_path(alb.artist, alb.album, alb.path)
                if cp and os.path.exists(cp):
                    self._fs_cover.set_filename(cp)
                    self._fs_cover.queue_draw()
                    self._fs_cover_loaded = True
        
        # Ajustar tamaño del cover al 55% del alto de la ventana
        if self.get_realized():
            wh = self.get_height()
            if wh > 100:
                size = max(260, int(wh * 0.55))
                self._fs_cover.set_size_request(size, size)
    
    def _on_fs_seek(self, value):
        if self.player.state.duration > 0:
            self.player.seek_absolute((value / 1000.0) * self.player.state.duration)
        return True
    
    def _toggle_fullscreen(self):
        """Activa/desactiva el modo fullscreen inmersivo usando Stack."""
        if not hasattr(self, '_root_stack'):
            return
        self._fullscreen = not self._fullscreen
        
        if self._fullscreen:
            self._root_stack.set_visible_child_name('fullscreen')
            self._update_fs_cover()
            self.fullscreen()
        else:
            self._root_stack.set_visible_child_name('normal')
            self.unfullscreen()
    
    def _toggle_sidebar(self):
        self._sidebar_visible = not self._sidebar_visible
        self.sidebar.set_visible(self._sidebar_visible)
        self.toggle_sidebar_btn.set_label('◀' if self._sidebar_visible else '▶')
    
    def _toggle_queue(self):
        self._queue_visible = not self._queue_visible
        self.queue_panel.set_visible(self._queue_visible)
        self.toggle_queue_btn.set_label('▶' if self._queue_visible else '◀')
    
    def _on_key(self, controller, keyval, keycode, state):
        ctrl = state & Gdk.ModifierType.CONTROL_MASK
        if keyval == 32:  # space
            self.player.toggle_pause(); return True
        elif keyval == 65363:  # right
            self.player.seek(5); return True
        elif keyval == 65361:  # left
            self.player.seek(-5); return True
        elif keyval == 65364 and ctrl:  # Ctrl+down
            self.player.next(); return True
        elif keyval == 65362 and ctrl:  # Ctrl+up
            self.player.prev(); return True
        elif keyval == 98 and ctrl:  # Ctrl+B
            self._toggle_sidebar(); return True
        elif keyval == 113 and ctrl:  # Ctrl+Q
            self._toggle_queue(); return True
        elif keyval == 102 and ctrl:  # Ctrl+F
            self.search.grab_focus(); return True
        elif keyval == 102 and not ctrl:  # F = fullscreen
            if hasattr(self, '_fullscreen_overlay') and self._fullscreen_overlay:
                self._toggle_fullscreen()
            return True
        elif keyval == 65307:  # Escape
            if self._fullscreen:
                self._toggle_fullscreen(); return True
            self.search.set_text('')
            self._go_home(); return True
        return False
    
    def _go_home(self):
        self.search.set_text('')
        # Recargar indice del JSON (ligero, ~0.1s)
        self.lib._load()
        self.lib._rebuild_indices()
        # Reconstruir home con datos frescos
        self.content_stack.remove(self.home_view)
        from ui.home_view import HomeView
        self.home_view = HomeView(self.lib, on_album_click=self._on_album_click)
        self.content_stack.add_named(self.home_view, 'home')
        self.content_stack.set_visible_child_name('home')
    
    def _reindex(self):
        """Reindexa la biblioteca con barra de progreso."""
        if not hasattr(self, '_indexing') or not self._indexing:
            self._indexing = True
            self._index_revealer.set_reveal_child(True)
            self._index_label.set_label('Indexando álbumes...')
            self._index_bar.set_fraction(0)
            
            import threading
            
            def progress_cb(current, total):
                fraction = current / max(total, 1)
                GLib.idle_add(lambda: self._index_bar.set_fraction(fraction))
                GLib.idle_add(lambda: self._index_label.set_label(
                    f'Indexando... {current}/{total} álbumes'))
            
            def do_build():
                # Contar álbumes durante el build para la barra
                albums, tracks = self.lib.build(progress_cb=None)
                GLib.idle_add(lambda: self._on_index_done(albums, tracks))
            
            threading.Thread(target=do_build, daemon=True).start()
    
    def _on_index_done(self, albums, tracks):
        self._index_label.set_label(f'{albums} álbumes · {tracks} tracks indexados')
        self._index_bar.set_fraction(1.0)
        # Ocultar después de 2 segundos
        GLib.timeout_add(2000, self._hide_index_bar)
        self._indexing = False
        # Refrescar sidebar
        if hasattr(self, 'sidebar'):
            self.sidebar._switch_mode(self.sidebar._mode)
        # Refrescar home
        self._go_home()
        # ── Reindexar recomendaciones acústicas en background ──
        import threading
        def reindex_acoustic():
            try:
                from core.acoustic_indexer import get_indexer
                idx = get_indexer()
                # Solo indexar álbumes nuevos (incremental)
                from core.library import Library, normalize
                lib = Library()
                new_count = 0
                for alb in lib.albums.values():
                    if idx.ensure_indexed(alb):
                        new_count += 1
                if new_count:
                    print(f'🔬 {new_count} álbumes nuevos indexados acústicamente')
            except Exception:
                pass
        threading.Thread(target=reindex_acoustic, daemon=True).start()
    
    def _hide_index_bar(self):
        self._index_revealer.set_reveal_child(False)
        return False  # no repetir
    
    def _navigate(self, mode, genre=None):
        self.search.set_text('')
        if mode == 'all':
            self.grid.populate(sorted(self.lib.albums.values(), key=lambda a: a.artist.lower()))
            self.content_stack.set_visible_child_name('grid')
        elif mode == 'genre' and genre:
            self.grid.populate(self.lib.by_genre(genre))
            self.content_stack.set_visible_child_name('grid')
    
    def _show_artist(self, artist):
        self.search.set_text('')
        self.grid.populate(self.lib.by_artist(artist))
        self.content_stack.set_visible_child_name('grid')
    
    def _show_favorites(self):
        """Navega a la vista de favoritos."""
        self.search.set_text('')
        ud = get_userdata()
        fav_keys = ud.get_favorites()
        fav_albums = [self.lib.albums[k] for k in fav_keys if k in self.lib.albums]
        self.grid.populate(sorted(fav_albums, key=lambda a: a.artist.lower()))
        self.content_stack.set_visible_child_name('grid')
    
    def _show_list(self, list_name):
        """Navega a una lista personalizada."""
        self.search.set_text('')
        ud = get_userdata()
        list_keys = ud.get_list(list_name)
        list_albums = [self.lib.albums[k] for k in list_keys if k in self.lib.albums]
        self.grid.populate(sorted(list_albums, key=lambda a: a.artist.lower()))
        self.content_stack.set_visible_child_name('grid')
    
    def _add_filter_chip(self, filter_type, label, value, active=False):
        """Agrega un chip de filtro clickeable."""
        chip = Gtk.Button(label=label)
        chip.set_css_classes(['filter-chip'] + (['active'] if active else []))
        chip.connect('clicked', lambda b: self._on_filter_clicked(filter_type, value, b))
        self._filter_chips_flow.append(chip)
        self._filter_chips[(filter_type, str(value or ''))] = chip
    
    def _on_filter_clicked(self, filter_type, value, btn):
        """Maneja clic en chip de filtro."""
        # Desactivar todos
        for chip in self._filter_chips.values():
            chip.set_css_classes(['filter-chip'])
        
        # Activar el clickeado
        btn.set_css_classes(['filter-chip', 'active'])
        self._active_filter = filter_type
        self._active_filter_value = value
        
        # Aplicar filtro combinado con búsqueda actual
        self._apply_combined_filter()
    
    def _apply_combined_filter(self):
        """Combina búsqueda textual + filtro activo."""
        query = self.search.get_text().strip()
        ud = get_userdata()
        
        # Obtener álbumes base según filtro
        if self._active_filter == 'genre' and self._active_filter_value:
            albums = self.lib.by_genre(self._active_filter_value)
        elif self._active_filter == 'decade' and self._active_filter_value:
            albums = self.lib.by_decade(self._active_filter_value)
        elif self._active_filter == 'favorites':
            fav_keys = ud.get_favorites()
            albums = [self.lib.albums[k] for k in fav_keys if k in self.lib.albums]
        else:
            # all o sin filtro
            albums = list(self.lib.albums.values())
        
        # Aplicar búsqueda textual sobre los álbumes filtrados
        if query:
            q = query.lower()
            # Usar normalize para consistencia
            from core.library import normalize
            qn = normalize(q)
            albums = [a for a in albums if (
                qn in normalize(a.artist) or 
                qn in normalize(a.album) or
                qn in (normalize(a.genre) or '') or
                any(qn in normalize(g) for g in a.genres)
            )]
        
        albums = sorted(albums, key=lambda a: a.artist.lower())
        self.grid.populate(albums)
        # Si no está en grid, mostrar grid
        if self.content_stack.get_visible_child_name() != 'grid':
            self.content_stack.set_visible_child_name('grid')
    
    def _check_resize(self):
        """Cada 300ms verifica si la ventana cambió de tamaño y ajusta paneles."""
        if not self.get_realized():
            return True
        w = self.get_width()
        if w != self._last_width and w > 300:
            self._last_width = w
            self._adjust_panels()
        return True  # seguir llamando
    
    def _adjust_panels(self):
        """Ajusta sidebar y queue proporcionalmente al ancho de la ventana."""
        width = self.get_width()
        if width < 300:
            return
        
        # Sidebar: ~18% del ancho, entre 170-300px
        sidebar_w = min(300, max(170, int(width * 0.18)))
        self._outer_paned.set_position(sidebar_w)
        
        # Queue: ~18% del ancho, entre 170-280px
        inner_width = width - sidebar_w
        queue_w = min(280, max(170, int(width * 0.18)))
        self._inner_paned.set_position(max(200, inner_width - queue_w))
    
    def _on_search(self, entry):
        """Callback de la barra de búsqueda."""
        self._apply_combined_filter()
    
    def _on_album_click(self, album):
        while True:
            c = self.detail_container.get_first_child()
            if c is None: break
            self.detail_container.remove(c)
        self.detail_container.append(AlbumDetailView(album, self.player, library=self.lib, on_back=lambda: self.content_stack.set_visible_child_name('home')))
        self.content_stack.set_visible_child_name('detail')

# ═══════════════ APP ═══════════════

class MelotecaApp(Gtk.Application):
    def __init__(self, lib, player):
        super().__init__(application_id='com.sebastian.meloteca')
        self.lib = lib; self.player = player
    def do_activate(self):
        MelotecaWindow(self, self.lib, self.player).present()

def main():
    css_provider = Gtk.CssProvider(); css_provider.load_from_data(CSS.encode())
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css_provider, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    lib = Library()
    MelotecaApp(lib, get_player()).run()

if __name__ == '__main__':
    main()
